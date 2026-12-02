# Tính chỉ số từ dòng thời gian và đánh giá giới hạn dữ liệu

## Mục tiêu học tập

Sau bài thực hành, người học có thể:

- Dựng timeline incident từ nhiều nguồn và phân biệt event time, observation time, ingestion time và decision time.
- Xác định impact start, first signal, actionable alert, page delivery, acknowledgement, incident declaration, mitigation start/completion, service restoration, verified recovery và closure.
- Tính các chỉ số thời gian như time to detect, time to notify, time to acknowledge, time to declare, time to mitigate, time to restore, time to verified recovery và incident lifecycle duration.
- Phân biệt chỉ số của một incident với các chỉ số trung bình trên nhiều incident như MTTD, MTTA và MTTR.
- Tính SLI, error ratio, error budget consumption và burn rate từ dữ liệu event-based.
- Đối chiếu incident timeline với SLI timeline mà không gán toàn bộ lỗi trong cửa sổ đo cho một incident khi chưa có evidence.
- Đánh giá clock skew, timezone, event-time/ingestion-time delay, sampling, missing data, duplicate events và denominator.
- Biểu diễn uncertainty của mốc thời gian và tránh đưa ra độ chính xác giả.
- Chọn median, percentile, mean hoặc phân phối phù hợp với câu hỏi vận hành.
- Phân tách service impact duration, response duration, mitigation duration, recovery verification và administrative closure.
- Phân tích cohort, severity, workload, seasonality và overlapping incidents để tránh so sánh sai.
- Viết báo cáo chỉ số có định nghĩa, công thức, nguồn dữ liệu, giới hạn và mức độ tin cậy.
- Đề xuất cải tiến telemetry và timeline capture để lần điều tra sau có dữ liệu đáng tin cậy hơn.

Bài thuộc chương **Bài thực hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục**; đồng thời rèn **truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Bài thực hành sử dụng một bộ dữ liệu incident giả định xuyên suốt để tính các chỉ số và kiểm tra xem kết luận nào có thể hoặc chưa thể rút ra từ dữ liệu.

> **Nguyên tắc:** Mọi chỉ số thời gian phải có điểm bắt đầu, điểm kết thúc, nguồn, timezone và quy tắc xử lý dữ liệu thiếu. Mọi tỷ lệ phải có tử số, mẫu số và scope. Một con số chính xác về mặt số học vẫn có thể sai về mặt vận hành nếu timestamp, denominator hoặc attribution không đáng tin cậy.

## 1. Vì sao cần tính chỉ số từ timeline?

Timeline giúp nhóm trả lời những câu hỏi mà một status update đơn lẻ không thể hiện:

- Người dùng bắt đầu bị ảnh hưởng lúc nào?
- Tín hiệu đầu tiên xuất hiện khi nào?
- Alert được tạo, gửi và ACK ở những thời điểm nào?
- Incident Commander được chỉ định khi nào?
- Quyết định mitigation được đưa ra và thao tác bắt đầu khi nào?
- Khi nào symptom giảm, khi nào critical journey hoạt động lại?
- Khi nào dữ liệu được đối soát và recovery được xác nhận?
- Incident được đóng sau recovery bao lâu?
- Dữ liệu nào chỉ được phát hiện sau sự cố?

Các chỉ số thời gian giúp tìm điểm nghẽn trong detection, paging, coordination, decision-making, mitigation và recovery. Tuy nhiên, chỉ số không tự giải thích nguyên nhân. Ví dụ, time to acknowledge dài có thể do paging route lỗi, ca trực quá tải, alert thiếu thông tin hoặc người trực đang xử lý incident khác. Cần đối chiếu số liệu với evidence và bối cảnh.

## 2. Phân biệt event timeline và incident lifecycle

Event timeline ghi những sự kiện quan sát được theo thời gian. Incident lifecycle mô tả các trạng thái quản lý và điều phối. Hai thứ liên quan nhưng không đồng nhất.

Một service có thể bắt đầu suy giảm trước khi incident được khai báo. SLI có thể trở lại baseline trước khi data reconciliation hoàn tất. Incident có thể tiếp tục mở sau khi user impact đã kết thúc để theo dõi stability hoặc xử lý handover.

Nên giữ các mốc riêng:

- Impact begins.
- First symptom observed.
- First actionable signal.
- Alert fired.
- Page delivered.
- Responder acknowledged.
- Incident declared.
- Mitigation decided.
- Mitigation started/completed.
- User-facing service restored.
- Recovery verified.
- Incident closed.

Không dùng timestamp incident declaration làm impact start nếu evidence cho thấy user đã bị ảnh hưởng trước đó.

## 3. Từ điển các mốc thời gian

| Mốc | Định nghĩa | Nguồn thường gặp |
| --- | --- | --- |
| Impact start | Thời điểm user/service bắt đầu không đáp ứng tiêu chí | Synthetic, request logs, customer telemetry |
| First symptom | Dấu hiệu đầu tiên có thể quan sát | Probe, metric, log, trace |
| First actionable signal | Tín hiệu đủ rõ để yêu cầu điều tra/ứng phó | Alert rule hoặc monitor |
| Alert fired | Thời điểm rule phát sinh alert | Alert manager |
| Page delivered | Thời điểm thông báo tới responder | Paging provider |
| Acknowledged | Responder xác nhận đã nhận trách nhiệm | Paging ACK |
| Incident declared | Incident được khai báo theo process | Incident system/bridge |
| Mitigation decided | Quyết định phương án giảm impact | Decision log |
| Mitigation started | Thao tác mitigation bắt đầu | Change/command/feature flag |
| Mitigation completed | Thao tác kết thúc và trạng thái được xác nhận | Deployment/controller/audit |
| Service restored | User-facing SLI trở lại tiêu chí đã định | SLI/synthetic/business probe |
| Recovery verified | Các tiêu chí recovery, data và stability được xác nhận | IC/service/data authority |
| Incident closed | Incident lifecycle được đóng | Incident management system |

Một mốc có thể có nhiều nguồn. Ghi source-of-truth hoặc quy tắc ưu tiên trước khi tính.

## 4. Các chỉ số thời gian cần phân biệt

| Chỉ số | Công thức | Ý nghĩa |
| --- | --- | --- |
| Time to first signal | First symptom/signal − impact start | Thời gian tới dấu hiệu đầu tiên |
| Time to actionable alert | Alert fired − impact start | Thời gian tới alert có thể hành động |
| Alert delivery latency | Page delivered − alert fired | Thời gian hệ thống paging chuyển alert |
| Time to acknowledge | ACK − page delivered | Thời gian responder ACK |
| Impact-to-ACK | ACK − impact start | Tổng thời gian từ impact tới responder ACK |
| Time to declare | Incident declared − impact start | Thời gian tới khi incident được khai báo |
| Decision latency | Mitigation decision − decision question raised | Thời gian ra quyết định |
| Time to mitigation start | Mitigation started − impact start | Thời gian tới khi bắt đầu giảm impact |
| Time to mitigation complete | Mitigation completed − impact start | Thời gian tới khi mitigation hoàn tất |
| Time to service restoration | Service restored − impact start | Thời gian tới khi user-facing service đạt lại tiêu chí |
| Time to verified recovery | Recovery verified − impact start | Thời gian tới khi recovery được xác minh |
| Incident lifecycle duration | Incident closed − incident declared | Thời gian incident được quản lý tới khi đóng |
| Impact duration | Impact end − impact start | Khoảng thời gian user bị ảnh hưởng theo định nghĩa |

Tên chỉ số có thể khác giữa tổ chức. Điều quan trọng là định nghĩa không mơ hồ và được áp dụng nhất quán.

## 5. MTTD, MTTA và MTTR không có một định nghĩa phổ quát duy nhất

Các chữ viết tắt thường được dùng khác nhau:

- **MTTD:** Mean Time to Detect; có tổ chức đo từ impact start tới alert, có tổ chức đo tới khi con người nhận biết.
- **MTTA:** Mean Time to Acknowledge; có nơi tính từ alert fired, có nơi tính từ page delivered.
- **MTTR:** có thể là Mean Time to Repair, Restore, Recover hoặc Resolve.
- **MTTM:** đôi khi dùng cho Mean Time to Mitigate.

Trong báo cáo, đừng chỉ ghi MTTR. Hãy viết rõ:
- Mean time to mitigation completion.
- Mean time to service restoration.
- Mean time to verified recovery.
- Mean time to incident closure.

Với một incident duy nhất, nên gọi là duration/latency của incident đó, ví dụ TTD = 3 phút. Chỉ gọi là mean khi đã tính trên một tập incident được định nghĩa.

## 6. Cách tính khoảng thời gian

Đưa timestamp về cùng timezone và cùng quy tắc chuẩn hóa trước khi trừ.

\[
Duration = End\ timestamp - Start\ timestamp
\]

Quy ước:

- Lưu timestamp chuẩn UTC.
- Hiển thị local time chỉ để dễ đọc và ghi rõ timezone.
- Tính duration bằng timestamp chuẩn hoặc monotonic clock khi có.
- Không tính bằng chuỗi giờ hiển thị đã bị làm tròn.
- Nếu mốc là estimate, giữ uncertainty.
- Nếu mốc thiếu, ghi unknown/censored thay vì tự điền.
- Nếu end time chưa xảy ra, ghi ongoing và thời gian quan sát tới hiện tại.

Không dùng thời điểm tạo ticket thay cho impact start nếu ticket được tạo sau đó. Không dùng lúc đóng bridge thay cho recovery verified.

## 7. Bộ dữ liệu thực hành: incident giả định

Một API checkout có SLO availability 99,9% trong cửa sổ rolling 30 ngày. Sau một deployment, Region A bị tăng lỗi checkout. Region B không có dấu hiệu impact. Nhóm thực hiện rollback ứng dụng; sau đó Data team đối soát giao dịch trước khi xác nhận recovery.

Bộ dữ liệu giả định sau dùng thống nhất trong các phần tính toán:

| ID | Thời điểm UTC | Sự kiện | Nguồn |
| --- | --- | --- | --- |
| E01 | 08:52:00 | Deployment bắt đầu | CI/CD |
| E02 | 08:57:00 | Deployment hoàn tất | Deployment controller |
| E03 | 09:00:00 | Impact start ước tính | Tổng hợp user-facing evidence |
| E04 | 09:00:12 | External synthetic thất bại lần đầu | Synthetic monitor |
| E05 | 09:03:00 | Alert rule vượt threshold và fired | Alert manager |
| E06 | 09:06:00 | Page được gửi tới primary on-call | Paging provider |
| E07 | 09:08:00 | Primary on-call ACK | Paging provider |
| E08 | 09:12:00 | Incident được khai báo, IC nhận vai trò | Incident system |
| E09 | 09:15:00 | Deployment được ghi nhận là một hypothesis cần kiểm tra | Incident timeline |
| E10 | 09:20:00 | Quyết định rollback được phê duyệt | Decision/change log |
| E11 | 09:23:00 | Rollback bắt đầu | Deployment controller |
| E12 | 09:31:00 | Rollback hoàn tất | Deployment controller |
| E13 | 09:35:00 | Aggregate SLI trở lại baseline | SLI pipeline |
| E14 | 09:42:00 | Business synthetic bắt đầu pass liên tục | Business probe |
| E15 | 10:05:00 | Data reconciliation hoàn tất | Data validation record |
| E16 | 10:10:00 | Recovery được xác minh | IC/service/data authority |
| E17 | 10:20:00 | Incident được đóng | Incident system |

E03 là mốc ước tính từ dữ liệu user-facing, không phải một timestamp tuyệt đối. E04 là dấu hiệu đầu tiên được synthetic monitor ghi nhận. E09 chỉ ghi nhận một giả thuyết liên quan deployment; nó không chứng minh deployment là root cause.

## 8. Tính time to first signal và time to actionable alert

Theo bộ dữ liệu:

- Impact start ước tính: 09:00:00.
- Synthetic thất bại lần đầu: 09:00:12.
- Alert fired: 09:03:00.

Tính:

- Impact tới first synthetic signal: 12 giây.
- Impact tới actionable alert: 3 phút.
- First signal tới actionable alert: 2 phút 48 giây.

Cần nêu rõ định nghĩa. Nếu tổ chức dùng alert fired làm điểm detect, TTD là 3 phút. Nếu dùng first externally observed symptom, khoảng này là 12 giây. Hai số đều có thể đúng cho hai câu hỏi khác nhau.

## 9. Tính alert delivery và acknowledgement latency

Từ timeline:

- Alert fired: 09:03.
- Page delivered: 09:06.
- ACK: 09:08.

Kết quả:

- Alert delivery latency = 3 phút.
- Time to acknowledge tính từ page delivered = 2 phút.
- Impact-to-ACK = 8 phút.

Không tính ACK từ alert fired mà không nói rõ, vì cách đó sẽ là 5 phút. Báo cáo nên ghi cả hai điểm nếu muốn phân tách lỗi paging với thời gian responder phản hồi.

## 10. Tính thời gian khai báo incident

- ACK: 09:08.
- Incident declared: 09:12.
- Impact start: 09:00.

Kết quả:

- ACK tới incident declaration = 4 phút.
- Impact tới incident declaration = 12 phút.

Bốn phút này có thể gồm xác minh impact, tìm đúng service owner, phân cấp severity, gọi IC và mở bridge. Không kết luận đây là chậm trễ nếu chưa biết quy trình, mức độ thông tin và điều kiện tại thời điểm đó.

## 11. Tính decision latency

Trong bộ dữ liệu:

- Incident declared: 09:12.
- Mitigation decision được ghi nhận: 09:20.
- Rollback bắt đầu: 09:23.

Nếu câu hỏi quyết định được đặt lúc 09:12, decision latency là 8 phút. Tuy nhiên, timestamp “incident declared” không chắc là lúc câu hỏi rollback được nêu. Để tính decision latency chính xác, cần thêm event “decision question raised”.

Với dữ liệu hiện tại, có thể báo cáo khoảng từ declaration tới decision = 8 phút, nhưng không nên khẳng định đây là thời gian ra quyết định thuần túy nếu chưa có mốc câu hỏi.

## 12. Tính thời gian tới mitigation

- Impact start: 09:00.
- Rollback bắt đầu: 09:23.
- Rollback hoàn tất: 09:31.

Kết quả:

- Time to mitigation start = 23 phút.
- Rollback execution duration = 8 phút.
- Time to mitigation completion = 31 phút.

Mitigation start và completion là hai mốc khác nhau. Một thao tác có thể bắt đầu sớm nhưng chưa làm giảm impact; hoặc có thể giảm impact dần trong quá trình rollout. Nếu mitigation diễn ra theo từng cohort, ghi từng bước thay vì chỉ một timestamp cuối.

## 13. Tính thời gian service restoration

Aggregate SLI trở lại baseline lúc 09:35.

Từ impact start 09:00 tới SLI baseline là 35 phút. Nhưng đây chỉ là restoration theo aggregate SLI. Business synthetic bắt đầu pass liên tục từ 09:42, muộn hơn 7 phút.

Nếu user journey cụ thể quan trọng hơn aggregate metric, không nên dùng 09:35 làm recovery time cuối cùng. Cần nêu hai mốc và định nghĩa của chúng.

## 14. Tính time to verified recovery

Recovery được xác minh lúc 10:10.

- Impact start tới recovery verified = 70 phút.
- Rollback hoàn tất tới recovery verified = 39 phút.
- SLI baseline tới recovery verified = 35 phút.
- Business synthetic bắt đầu pass tới recovery verified = 28 phút.

Trong 28 phút này, nhóm theo dõi business synthetic ổn định; Data reconciliation hoàn tất lúc 10:05; authority xác nhận recovery lúc 10:10. Nếu stability window được yêu cầu dài hơn, thời điểm verified recovery phải thay đổi theo tiêu chí đó.

## 15. Tính impact duration và incident lifecycle duration

Nếu impact end được định nghĩa là recovery verified lúc 10:10:

- Impact duration = 70 phút.
- Incident lifecycle duration = 10:20 − 09:12 = 68 phút.
- Impact start tới incident closure = 80 phút.
- Recovery verified tới incident closure = 10 phút.

Incident lifecycle duration ngắn hơn impact-to-close trong ví dụ vì incident được khai báo sau khi impact bắt đầu. Không dùng incident lifecycle duration thay cho user impact duration.

## 16. Bảng kết quả thời gian

| Chỉ số | Kết quả | Ghi chú |
| --- | ---: | --- |
| Impact → first synthetic signal | 12 giây | First observable symptom |
| Impact → actionable alert | 3 phút | Dùng alert fired làm detection point |
| Alert fired → page delivered | 3 phút | Paging delivery |
| Page delivered → ACK | 2 phút | Responder acknowledgement |
| Impact → ACK | 8 phút | Tổng tới responder ACK |
| ACK → incident declared | 4 phút | Không đồng nghĩa decision latency |
| Impact → incident declared | 12 phút | Lifecycle declaration |
| Impact → rollback start | 23 phút | Mitigation bắt đầu |
| Rollback execution | 8 phút | 09:23–09:31 |
| Impact → mitigation complete | 31 phút | Rollback hoàn tất |
| Impact → aggregate SLI baseline | 35 phút | Aggregate restoration |
| Impact → recovery verified | 70 phút | Có business/data validation |
| Incident declared → closed | 68 phút | Lifecycle duration |
| Impact → incident closed | 80 phút | Bao gồm 12 phút trước declaration |

Các con số trên là duration của một incident giả định. Không gọi chúng là MTTD/MTTA/MTTR của toàn service.

## 17. SLI theo từng time bucket

Trong cùng cửa sổ 70 phút từ 09:00 đến 10:10, hệ thống có dữ liệu request-based như sau:

| Cửa sổ UTC | Eligible requests | Bad events | Error ratio |
| --- | ---: | ---: | ---: |
| 09:00–09:10 | 10.000 | 1.000 | 10,0% |
| 09:10–09:20 | 10.000 | 900 | 9,0% |
| 09:20–09:30 | 10.000 | 800 | 8,0% |
| 09:30–09:40 | 10.000 | 300 | 3,0% |
| 09:40–09:50 | 10.000 | 10 | 0,1% |
| 09:50–10:00 | 10.000 | 10 | 0,1% |
| 10:00–10:10 | 10.000 | 10 | 0,1% |
| **Tổng** | **70.000** | **3.030** | **4,3286%** |

Bucket 09:30–09:40 bao gồm thời gian rollback hoàn tất lúc 09:31 và SLI trở lại baseline lúc 09:35. Vì vậy error ratio của cả bucket vẫn cao hơn baseline, dù cuối bucket đã phục hồi.

## 18. Tính SLI và error ratio của toàn cửa sổ

Tổng eligible requests = 70.000.

Tổng bad events = 3.030.

Good events = 70.000 − 3.030 = 66.970.

\[
SLI = \frac{66.970}{70.000} \approx 0,956714
\]

SLI xấp xỉ 95,6714%.

\[
Error\ ratio = \frac{3.030}{70.000} \approx 0,043286
\]

Error ratio xấp xỉ 4,3286%.

Không lấy trung bình cộng bảy error ratio của các bucket nếu mẫu số từng bucket khác nhau. Trong ví dụ này mỗi bucket có cùng 10.000 eligible requests nên trung bình cộng tình cờ bằng tỷ lệ gộp; với denominator khác nhau, phải tính tổng bad chia tổng eligible.

## 19. Tính error budget từ SLO

SLO availability = 99,9%.

\[
Allowed\ error\ ratio = 1 - 0,999 = 0,001
\]

Allowed error ratio là 0,1%.

Giả sử 30 ngày có 43.200.000 eligible requests:

\[
Error\ budget = 43.200.000 \times 0,001 = 43.200
\]

Error budget của cửa sổ là 43.200 bad events.

Trong incident window có 3.030 bad events. Nếu tính tất cả bad events thực tế:

\[
Budget\ consumed = \frac{3.030}{43.200} \times 100 \approx 7,0139\%
\]

Incident window tương ứng khoảng 7,01% tổng error budget của cửa sổ 30 ngày, theo dữ liệu giả định.

## 20. Tính burn rate

Error ratio trong incident window = 4,3286%.

Allowed error ratio = 0,1%.

\[
Burn\ rate = \frac{0,043286}{0,001} \approx 43,29
\]

Burn rate gộp của cửa sổ 70 phút xấp xỉ 43,29x. Điều này có nghĩa error ratio trong cửa sổ đang đo cao khoảng 43,29 lần mức lỗi cho phép.

Không có nghĩa service đã tiêu 43 lần toàn bộ ngân sách. Tỷ lệ budget consumed được tính riêng từ số bad events và budget tổng.

## 21. Đối chiếu burn rate với thời gian quan sát

30 ngày có 43.200 phút. Incident window dài 70 phút.

Với giả định lưu lượng trung bình 1.000 request/phút trong toàn bộ cửa sổ SLO, phần budget tiêu hao có thể đối chiếu:

\[
43,29 \times \frac{70}{43.200} \approx 0,0701
\]

Tức khoảng 7,01% budget, phù hợp với phép tính 3.030/43.200.

Phép đối chiếu này chỉ nhất quán vì ví dụ giả định 43,2 triệu eligible requests trong 30 ngày, tương ứng trung bình 1.000 request/phút. Nếu traffic trong incident window cao hơn hoặc thấp hơn đáng kể so với mức trung bình, burn rate nhân tỷ lệ thời gian có thể không khớp với số event budget thực tế. Khi đó dùng count thực tế và denominator của SLO.

## 22. Baseline và attribution

Giả sử baseline error ratio trước incident là 0,1%. Với 70.000 eligible requests, số bad events kỳ vọng theo baseline là:

\[
70.000 \times 0,001 = 70
\]

Số bad events vượt baseline theo ước tính đơn giản:

\[
3.030 - 70 = 2.960
\]

Có thể báo cáo:

- Actual bad events trong cửa sổ: 3.030.
- Expected baseline bad events: khoảng 70.
- Excess bad events ước tính: khoảng 2.960.
- Actual budget consumption: khoảng 7,01%.
- Excess budget consumption ước tính: khoảng 6,85%.

Không tự động coi 2.960 event là incident-attributable. Cần xác minh baseline có đại diện, error distribution theo cohort, incident causality, lỗi nền và các thay đổi chồng lấn. Official SLO vẫn tính bad events theo định nghĩa đã công bố; baseline subtraction chỉ là một phân tích attribution bổ sung.

## 23. Vì sao không thể suy nguyên nhân chỉ từ timeline?

Deployment hoàn tất lúc 08:57, impact bắt đầu khoảng 09:00 và lỗi giảm sau rollback. Đây là một chuỗi thời gian đáng chú ý nhưng chưa đủ chứng minh deployment là nguyên nhân.

Cần kiểm tra:

- Có thay đổi dependency hoặc traffic cùng thời điểm không?
- Rollback có thay đổi config/feature flag đi kèm không?
- Có region khác chạy cùng revision nhưng không bị ảnh hưởng?
- Có bằng chứng trace/log liên kết lỗi với code path mới?
- Có thể tái hiện lỗi bằng artifact/config tương ứng không?
- Có side effect hoặc delayed recovery không?

Timeline tạo hypothesis và xác định decision point; causal finding cần thêm evidence.

## 24. Event time, observation time và ingestion time

Một sự kiện có thể có nhiều timestamp:

- **Event time:** khi sự kiện xảy ra theo đồng hồ nguồn.
- **Observation time:** khi monitor/responder quan sát được.
- **Ingestion time:** khi dữ liệu tới pipeline lưu trữ.
- **Processing time:** khi hệ thống xử lý hoặc đánh giá event.
- **Decision time:** khi người có thẩm quyền đưa ra quyết định.
- **Recording time:** khi event được ghi vào ticket/timeline.

Ví dụ synthetic fail có event time 09:00:12, collector nhận 09:00:18 và dashboard hiển thị 09:00:25. Nếu dùng ingestion time thay event time, detection latency có thể bị tính dài hơn. Hãy giữ các trường riêng khi nguồn cung cấp.

## 25. Clock skew và timezone

Các hệ thống có thể lệch đồng hồ. Trong ví dụ mở rộng:

- Application node được đo nhanh hơn UTC khoảng 40 giây.
- Database host chậm hơn UTC khoảng 25 giây.
- Paging provider đồng bộ UTC.
- Incident scribe nhập timestamp theo local time nhưng không ghi timezone.

Khi so sánh các event gần nhau, sai lệch này có thể đảo thứ tự hoặc tạo duration âm. Cần:

- Ghi timezone và nguồn.
- Theo dõi NTP/clock offset.
- Giữ timestamp gốc và timestamp đã chuẩn hóa.
- Ghi offset/uncertainty khi hiệu chỉnh.
- Dùng monotonic clock cho duration nội bộ nếu có.
- Không chỉnh tay lịch sử mà không lưu audit trail.

## 26. Đánh giá uncertainty của impact start và recovery end

Giả sử:

- Impact start ước tính 09:00:00 ± 30 giây.
- Recovery verified ước tính 10:10:00 ± 15 giây.

Thời lượng trung tâm là 70 phút.

Giới hạn nhỏ nhất:

- End sớm nhất: 10:09:45.
- Start muộn nhất: 09:00:30.
- Duration minimum = 69 phút 15 giây.

Giới hạn lớn nhất:

- End muộn nhất: 10:10:15.
- Start sớm nhất: 08:59:30.
- Duration maximum = 70 phút 45 giây.

Vì vậy báo cáo nên ghi khoảng 69m15s–70m45s, ước tính trung tâm 70 phút. Không ghi 70m00s chính xác tuyệt đối khi hai đầu mốc đều có uncertainty.

## 27. Missing timestamp và censored observation

Một số event có thể thiếu timestamp:

- Không biết chính xác impact start.
- Alert được gửi nhưng provider không lưu delivery time.
- Responder ACK bằng voice, không có system event.
- Recovery chưa được xác nhận khi báo cáo được xuất.
- Incident chưa đóng.

Không tự nội suy thành một con số chính xác. Có thể ghi:

- Unknown: không có đủ evidence.
- Estimated: ước tính từ nguồn khác, kèm range.
- Right-censored: sự kiện kết thúc chưa xảy ra tại thời điểm đo.
- Left-censored: sự kiện đã bắt đầu trước khi hệ thống quan sát.
- Partial: chỉ biết một phần khoảng thời gian.

Nếu incident vẫn ongoing, time-to-recovery chưa phải một số hoàn chỉnh; đó là ít nhất khoảng thời gian đã trôi qua.

## 28. Late-arriving data và duplicate events

Pipeline observability có thể ingest trễ. Alert có thể được tạo theo event time nhưng tới dashboard sau. Retry hoặc replay có thể tạo duplicate record.

Kiểm tra:

- Event ID có unique không?
- Có ingestion delay không?
- Có event bị replay?
- Aggregation window có đóng trước khi dữ liệu tới đủ?
- Có late correction/backfill?
- Dashboard có cập nhật lại lịch sử?
- Báo cáo đã chốt dùng snapshot nào?

Deduplicate theo event ID hoặc khóa phù hợp, không chỉ xóa hai event có timestamp giống nhau. Nếu không có unique ID, ghi quy tắc và uncertainty.

## 29. Sampling và giới hạn quan sát

Logs/traces có thể được sample. Metrics có thể được downsample. Synthetic probe chỉ kiểm tra một đường đi.

Sampling ảnh hưởng:

- Khả năng phát hiện lỗi hiếm.
- Tỷ lệ lỗi theo cohort nhỏ.
- Tail latency.
- Correlation giữa các service.
- Ước lượng số event thực tế.

Ghi sampling rate, adaptive sampling rule và missing span. Không suy ra toàn bộ population từ sample không đại diện. Với critical transaction, dùng authoritative counters hoặc business ledger khi phù hợp.

## 30. Denominator và eligible event có thể thay đổi

Tỷ lệ chỉ có ý nghĩa khi mẫu số đúng. Denominator có thể sai vì:

- Request bị drop trước điểm đo.
- Retry được tính thành nhiều event.
- Health probe bị tính vào traffic người dùng.
- Một region không gửi metric.
- Label cardinality làm mất series.
- Filter/exclusion được thay đổi.
- Traffic bị chuyển vùng trong incident.
- Queue ACK bị tính là workflow success.

Ghi rõ eligible event definition, numerator/denominator source và version. Không dùng tỷ lệ nếu denominator không đáng tin; hiển thị count và trạng thái data quality.

## 31. Aggregation window có thể che diễn biến

Bucket 10 phút giúp giảm noise nhưng có thể làm mờ thời điểm mitigation. Trong ví dụ, bucket 09:30–09:40 có 3% error ratio, dù SLI trở lại baseline lúc 09:35. Một dashboard chỉ có bucket 10 phút sẽ không cho biết lỗi giảm lúc 09:31 hay 09:39.

Cách cải thiện:

- Giữ raw/short-window data phù hợp với policy.
- Dùng nhiều resolution.
- Gắn annotation rollback start/completion.
- Hiển thị event time và aggregation boundaries.
- Không so sánh metric 1 phút với metric 10 phút mà không giải thích.
- Dùng business probe để xác nhận user journey.

## 32. Cohort, region và severity mix

Aggregate toàn service có thể che một cohort quan trọng. Một incident tác động 100% tenant nhỏ có thể biến mất trong tổng traffic lớn. Ngược lại, một cohort rất nhỏ có thể tạo tỷ lệ lỗi cực cao với ít event.

Luôn kiểm tra:

- Region/AZ.
- Tenant/cohort theo policy.
- Critical user journey.
- Service version.
- Request class.
- Severity/impact category.
- Traffic volume.
- Dependency path.

Khi so sánh MTTR giữa các tháng, phải cân nhắc severity mix. Tháng có nhiều incident nhỏ có thể có average thấp hơn tháng có một outage diện rộng dù năng lực response không đổi.

## 33. Overlapping incidents và shared causes

Hai incident có thể chồng thời gian hoặc cùng xuất phát từ một failure mode. Không cộng duration đơn giản nếu mục tiêu là đo thời gian user bị ảnh hưởng tổng thể.

Ví dụ:

- Incident A: 09:00–10:00, Region A.
- Incident B: 09:30–10:30, Region B.
- User journey toàn service có impact liên tục 09:00–10:30.

Tổng duration từng incident là 120 phút, nhưng khoảng thời gian wall-clock có ít nhất một impact chỉ là 90 phút. Cần chọn metric theo câu hỏi: per-incident workload, total user impact, service-wide degraded time hay responder effort.

## 34. Mean, median và percentile

Mean dễ bị kéo bởi outlier. Median mô tả incident ở giữa phân phối. P90/P95 cho thấy tail response/recovery time.

Ví dụ durations của 5 incident: 10, 12, 15, 18 và 120 phút.

- Mean = 35 phút.
- Median = 15 phút.
- P90 phụ thuộc phương pháp percentile; với nearest-rank trên 5 mẫu, P90 là 120 phút.

Một incident 120 phút có thể quan trọng dù median chỉ 15 phút. Báo cáo nên trình bày count, median và percentile phù hợp, không chọn một số duy nhất để che tail.

## 35. Tránh metric gaming và so sánh không công bằng

Chỉ số có thể bị tối ưu sai nếu biến thành mục tiêu đơn lẻ:

- Khai báo incident muộn để giảm lifecycle duration.
- Ghi recovery trước khi data validation hoàn tất.
- Đóng incident sớm rồi mở follow-up riêng.
- Gộp hoặc tách incident để thay đổi count.
- Bỏ cohort lỗi khỏi denominator.
- Hạ severity để cải thiện KPI.
- Chỉ đo page ACK mà bỏ customer impact.
- Ưu tiên incident dễ khôi phục để làm đẹp MTTR.

Dùng nhiều chỉ số cân bằng, giữ định nghĩa ổn định và audit timestamp quan trọng. Metrics nên hỗ trợ học hỏi, không tạo động cơ che giấu impact.

## 36. Nguồn dữ liệu và provenance

Nguồn thường dùng:

- Synthetic monitor và real-user monitoring.
- Metrics/time-series backend.
- Alert manager và paging provider.
- Incident management system.
- Chat/bridge transcript theo policy.
- Deployment/change controller.
- Application logs/traces.
- Database audit/replication metadata.
- Business ledger/reconciliation.
- Customer support timestamps.

Với mỗi mốc, lưu source ID, timestamp gốc, ingestion time, timezone, collector/version và confidence. Nếu hai nguồn khác nhau, ghi discrepancy và quy tắc chọn thay vì âm thầm lấy một timestamp.

## 37. Bảng tính timeline và công thức

Một spreadsheet có thể có các cột:

| Cột | Nội dung | Công thức/ghi chú |
| --- | --- | --- |
| A | Event ID | Khóa duy nhất |
| B | Event name | Mốc chuẩn hóa |
| C | Event time UTC | Timestamp gốc đã chuẩn hóa |
| D | Ingestion time UTC | Nếu có |
| E | Source | Nguồn evidence |
| F | Confidence | Confirmed/estimated/unknown |
| G | Offset | Clock correction nếu có |
| H | Notes | Giới hạn, context |

Ví dụ duration trong spreadsheet:

- Impact → alert: AlertTime − ImpactStart.
- Alert → page: PageTime − AlertTime.
- Page → ACK: AckTime − PageTime.
- Impact → mitigation complete: MitigationComplete − ImpactStart.
- Impact → verified recovery: RecoveryVerified − ImpactStart.

Không tính nếu một đầu mốc trống. Để trống hoặc trả UNKNOWN; không coi blank là zero.

## 38. Pseudocode tính các chỉ số từ timeline

~~~python
# Pseudocode minh họa; timestamp đã được chuẩn hóa UTC.
def duration_minutes(events, start_key, end_key):
    start = events.get(start_key)
    end = events.get(end_key)

    if start is None or end is None:
        return None  # UNKNOWN / NOT YET OBSERVED

    if end < start:
        raise ValueError("timestamp_order_or_clock_quality_error")

    return (end - start).total_seconds() / 60.0


metrics = {
    "impact_to_alert_min": duration_minutes(
        events, "impact_start", "alert_fired"
    ),
    "alert_to_page_min": duration_minutes(
        events, "alert_fired", "page_delivered"
    ),
    "page_to_ack_min": duration_minutes(
        events, "page_delivered", "acknowledged"
    ),
    "impact_to_mitigation_min": duration_minutes(
        events, "impact_start", "mitigation_completed"
    ),
    "impact_to_verified_recovery_min": duration_minutes(
        events, "impact_start", "recovery_verified"
    ),
}
~~~

Trong triển khai thực tế cần hỗ trợ uncertainty range, timezone parsing, duplicate events, clock correction, partial incidents và audit. Không tự động thay thế timestamp gốc bằng giá trị đã hiệu chỉnh.

## 39. Mẫu báo cáo chỉ số incident

~~~markdown
# Incident metrics review — <incident-id>

## Scope
- Service / region / cohort:
- Incident severity:
- Measurement window:
- SLO/SLI definition and version:
- Timezone:
- Data sources:

## Timeline anchors
- Impact start (confidence/range):
- First signal:
- Alert fired:
- Page delivered:
- ACK:
- Incident declared:
- Mitigation started/completed:
- Service restored:
- Recovery verified:
- Incident closed:

## Time metrics
| Metric | Definition | Result | Source/confidence |
| --- | --- | --- | --- |
| Time to actionable alert | | | |
| Page delivery latency | | | |
| Time to acknowledge | | | |
| Time to mitigation | | | |
| Time to verified recovery | | | |

## SLI and budget
- Eligible events:
- Good/bad events:
- Error ratio:
- SLO target/window:
- Error budget:
- Budget consumed:
- Burn rate/window:
- Attribution confidence:

## Data quality and limitations
- Clock skew:
- Ingestion delay:
- Sampling:
- Missing/late/duplicate events:
- Denominator limitations:
- Overlapping incidents:
- Uncertainty range:

## Findings and actions
- What the data supports:
- What remains unknown:
- Action / owner / due date:
- Retest evidence:
~~~

## 40. Bài thực hành A: tính thời gian từ incident timeline

Dùng dataset ở mục 7. Tính các duration sau:

1. Impact tới first synthetic signal.
2. Impact tới actionable alert.
3. Alert fired tới page delivered.
4. Page delivered tới ACK.
5. Impact tới ACK.
6. ACK tới incident declaration.
7. Impact tới mitigation start.
8. Rollback execution duration.
9. Impact tới mitigation completion.
10. Impact tới aggregate SLI baseline.
11. Impact tới recovery verified.
12. Incident declared tới closure.

Viết rõ điểm bắt đầu/kết thúc và không dùng một định nghĩa MTTD/MTTR chung cho mọi chỉ số.

## 41. Bài thực hành B: tính SLI, error budget và burn rate

Dùng bảng time bucket ở mục 17 và giả định:

- SLO = 99,9%.
- SLO window = rolling 30 ngày.
- Tổng eligible requests trong 30 ngày = 43.200.000.
- Error budget tính theo request-based SLI.
- Baseline error ratio = 0,1%.

Tính:

1. Tổng eligible requests và bad events trong incident window.
2. Good events.
3. SLI và error ratio.
4. Allowed error ratio.
5. Total error budget.
6. Actual budget consumed.
7. Burn rate của cửa sổ 70 phút.
8. Baseline expected bad events trong 70.000 requests.
9. Excess bad events ước tính.
10. Vì sao excess events không tự động đồng nghĩa với incident-attributable events?

## 42. Bài thực hành C: đánh giá chất lượng dữ liệu

Giả sử sau khi tính xong, nhóm phát hiện:

- Application node clock nhanh hơn UTC 40 giây.
- Database audit clock chậm hơn UTC 25 giây.
- SLI pipeline ingest trễ từ 20–90 giây.
- Trace sampling là 10% trong giai đoạn incident.
- Một shard thiếu metric trong 3 phút.
- Hai alert record có cùng event ID do retry.
- Impact start chỉ có thể xác định trong khoảng 08:59:30–09:00:30.
- Recovery verification timestamp có uncertainty ±15 giây.

Trả lời:

1. Timestamp nào cần giữ cả raw và normalized?
2. Có thể dùng trace sample để tính tổng request failure không?
3. Cần xử lý duplicate alert ra sao?
4. Missing shard ảnh hưởng denominator và SLI thế nào?
5. Có nên ghi impact duration là đúng 70 phút?
6. Những chỉ số nào phải ghi confidence thấp hoặc unknown?
7. Cần bổ sung evidence nào để tăng confidence?

## 43. Đáp án và cách diễn giải

### 43.1. Đáp án bài A

| Câu | Kết quả |
| --- | ---: |
| 1 | 12 giây |
| 2 | 3 phút |
| 3 | 3 phút |
| 4 | 2 phút |
| 5 | 8 phút |
| 6 | 4 phút |
| 7 | 23 phút |
| 8 | 8 phút |
| 9 | 31 phút |
| 10 | 35 phút |
| 11 | 70 phút |
| 12 | 68 phút |

Các kết quả là duration trung tâm theo timestamp giả định. Impact start là estimate; nếu dùng uncertainty range, các duration bắt đầu từ impact cũng phải mang theo khoảng sai số.

### 43.2. Đáp án bài B

- Eligible requests = 70.000.
- Bad events = 3.030.
- Good events = 66.970.
- SLI = 66.970 / 70.000 = 95,6714%.
- Error ratio = 3.030 / 70.000 = 4,3286%.
- Allowed error ratio = 1 − 0,999 = 0,1%.
- Error budget = 43.200.000 × 0,001 = 43.200 bad events.
- Actual budget consumed = 3.030 / 43.200 = 7,0139%.
- Burn rate = 4,3286% / 0,1% = 43,2857x.
- Baseline expected bad events = 70.000 × 0,001 = 70.
- Excess estimate = 3.030 − 70 = 2.960 events.

Official budget consumption tính tất cả bad events theo SLI. Excess estimate là cách phân tích so với baseline, không thay thế cách tính SLO chính thức. Cần xác minh baseline, scope, cohort và các lỗi chồng lấn trước khi gọi 2.960 events là do incident gây ra.

### 43.3. Đáp án bài C

1. Giữ timestamp gốc từ application/database cùng offset đã đo, timestamp chuẩn hóa và phương pháp hiệu chỉnh. Không ghi đè raw evidence.
2. Không dùng trace sample 10% làm denominator tổng nếu sampling không được thiết kế đại diện và có trọng số phù hợp. Dùng authoritative request counters/SLI source.
3. Deduplicate theo event ID, giữ audit về duplicate/retry và không xóa record gốc.
4. Shard thiếu metric có thể làm denominator thấp và error ratio sai. Đánh dấu data quality degraded/unknown, đối chiếu nguồn khác và không coi missing events là good.
5. Không. Duration trung tâm là 70 phút nhưng range theo uncertainty là 69m15s–70m45s.
6. TTD, impact duration, SLI/burn của shard thiếu dữ liệu và các duration dựa trên clock chưa hiệu chỉnh cần confidence thấp hoặc unknown.
7. External synthetic, authoritative request counters, paging provider logs, deployment/controller audit, database replication metadata và business reconciliation record.

### 43.4. Tiêu chí đạt

Người học đạt khi:

- Tính đúng duration và chỉ rõ định nghĩa.
- Tính đúng SLI, error ratio, budget và burn rate.
- Phân biệt official budget với baseline attribution.
- Không dùng trace sample làm tổng population khi không phù hợp.
- Phát hiện clock skew, ingestion delay, missing shard và duplicate.
- Biểu diễn uncertainty thay vì tạo precision giả.
- Viết được kết luận có giới hạn dữ liệu và evidence còn thiếu.

## 44. Ma trận diễn tập tính chỉ số và kiểm tra giới hạn dữ liệu

Các scenario dưới đây dùng cho tabletop, replay dữ liệu đã được phép hoặc dataset tổng hợp. Không thay đổi timestamp production để làm đẹp KPI. Mỗi scenario cần objective, data source, metric definition, expected calculation, observer và evidence.

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **TL01** | Impact bắt đầu trước khi incident được khai báo | Tách impact duration và incident lifecycle |
| **TL02** | Synthetic phát hiện trước alert rule | Báo riêng first signal và actionable alert |
| **TL03** | Alert fired nhưng page delivery chậm | Tính riêng alert delivery latency |
| **TL04** | Page gửi đúng nhưng ACK chậm | Tách paging delay và acknowledgement |
| **TL05** | ACK nhanh nhưng IC declaration muộn | Tính declaration interval riêng |
| **TL06** | Mitigation bắt đầu sớm nhưng hoàn tất muộn | Tách time to start và completion |
| **TL07** | SLI aggregate hồi phục trước data reconciliation | Không tuyên bố verified recovery quá sớm |
| **TL08** | Incident đóng sau recovery một khoảng dài | Tách recovery time và closure time |
| **TL09** | Deployment hoàn tất trước impact vài phút | Ghi correlation, không tự kết luận causality |
| **TL10** | Event time và ingestion time khác nhau | Chọn timestamp theo câu hỏi và giữ cả hai |
| **TL11** | Application clock nhanh hơn UTC | Chuẩn hóa với offset và lưu raw timestamp |
| **TL12** | Database clock chậm hơn UTC | Ghi uncertainty và tránh đảo thứ tự event |
| **TL13** | Timestamp nhập từ local timezone không rõ | Không dùng cho duration chính xác tới khi xác minh |
| **TL14** | Impact start chỉ ước tính trong một range | Tính duration interval |
| **TL15** | Recovery chưa xảy ra khi báo cáo được tạo | Ghi ongoing/right-censored |
| **TL16** | Alert record bị duplicate do retry | Deduplicate theo event identity và audit |
| **TL17** | SLI pipeline ingest trễ | Phân biệt event window và dashboard freshness |
| **TL18** | Một shard mất metrics | Đánh dấu denominator incomplete/unknown |
| **TL19** | Trace sampling thay đổi giữa incident | Không so sánh sample như population đầy đủ |
| **TL20** | Denominator giảm đột ngột | Kiểm tra missing traffic và eligibility |
| **TL21** | Health probes bị tính vào eligible events | Áp dụng definition đã phê duyệt |
| **TL22** | Retry được tính thành nhiều request | Đánh giá event semantics và business operation |
| **TL23** | Một region lỗi nhưng aggregate service đạt | Drill-down cohort/region |
| **TL24** | Tenant nhỏ có error ratio cao | Báo cả absolute count và criticality |
| **TL25** | Hai incident chồng lấn thời gian | Phân biệt per-incident duration và union impact |
| **TL26** | Một shared dependency gây nhiều incident | Tránh double-counting user impact |
| **TL27** | Mean bị kéo bởi một incident rất dài | Báo median và tail percentile |
| **TL28** | Severity mix thay đổi theo tháng | Không so sánh MTTR thô thiếu phân tầng |
| **TL29** | Một incident ongoing chưa có recovery time | Không đưa vào mean như completed duration |
| **TL30** | Ticket tạo sau khi customer impact bắt đầu | Không dùng ticket creation làm impact start |
| **TL31** | Bridge mở trước khi IC declaration | Phân biệt operational coordination và formal declaration |
| **TL32** | Mitigation làm giảm lỗi nhưng tạo correctness issue | Theo dõi nhiều SLI và data outcome |
| **TL33** | Burn rate cao trong low-volume window | Kiểm tra denominator và synthetic evidence |
| **TL34** | Error count tăng nhưng error ratio giảm | Báo cả absolute volume và tỷ lệ |
| **TL35** | Baseline thay đổi theo seasonality | Chọn baseline tương đương và nêu giới hạn |
| **TL36** | SLO query version thay đổi giữa kỳ | Version metric và reconcile baseline |
| **TL37** | Exclusion được đề xuất sau incident | Không thay đổi SLO hồi tố ngoài policy |
| **TL38** | Customer support report tới muộn | Phân biệt symptom time và report time |
| **TL39** | Paging provider timestamp thiếu timezone | Xác minh source semantics trước khi tính |
| **TL40** | Alert fired timestamp được làm tròn theo phút | Không báo độ chính xác giây giả |
| **TL41** | Data reconciliation hoàn tất sau service restore | Tách service restoration và verified recovery |
| **TL42** | Recovery verified nhưng incident chưa đóng | Tách recovery duration và lifecycle duration |
| **TL43** | Metric không có source provenance | Hạ confidence và yêu cầu evidence nguồn |
| **TL44** | KPI bị tối ưu bằng cách khai báo incident muộn | Audit impact start và giữ định nghĩa công bằng |
| **TL45** | Review toàn bộ timeline và SLI dataset | Báo metric, công thức, uncertainty, attribution và data limitations đầy đủ |

### 44.1. Evidence cần lưu

- Incident ID và dataset/version.
- Timeline anchors, source ID và timestamp gốc.
- Event/observation/ingestion/decision time.
- Timezone, clock offset và uncertainty.
- Metric definition, numerator, denominator và window.
- Công thức và kết quả tính.
- Sampling, missing, late và duplicate handling.
- Attribution confidence và overlapping incidents.
- Observer notes, finding và action.
- Retest evidence sau khi cải thiện telemetry.

## 45. Checklist trước khi công bố chỉ số incident

### Timeline và định nghĩa

- [ ] Impact start/end được định nghĩa và có nguồn.
- [ ] First signal, actionable alert, page, ACK và declaration tách riêng.
- [ ] Mitigation start/completion, service restored và recovery verified tách riêng.
- [ ] Incident closure không bị dùng thay recovery.
- [ ] Mọi duration có start/end rõ và cùng timezone.
- [ ] MTTD/MTTA/MTTR có định nghĩa cụ thể; một incident không bị gọi là mean.

### Chất lượng dữ liệu

- [ ] Event time và ingestion time được phân biệt.
- [ ] Clock skew/timezone được kiểm tra.
- [ ] Missing/late/duplicate events được xử lý và ghi lại.
- [ ] Sampling và aggregation window được công bố.
- [ ] Numerator/denominator và eligible event definition rõ.
- [ ] Cohort/region coverage và data freshness được kiểm tra.
- [ ] Timestamp estimate có uncertainty range.

### Phân tích và diễn giải

- [ ] SLI, error ratio, error budget và burn rate được tính đúng.
- [ ] Official budget consumption tách khỏi baseline attribution.
- [ ] Correlation không bị diễn giải thành root cause.
- [ ] Overlapping incidents và severity mix được xem xét.
- [ ] Mean được bổ sung median/percentile khi phù hợp.
- [ ] Không có động cơ hoặc cách trình bày làm đẹp KPI.
- [ ] Kết luận nêu rõ điều dữ liệu hỗ trợ và điều chưa biết.

### Cải tiến

- [ ] Timeline source-of-truth và schema được chuẩn hóa.
- [ ] Alert/page/ACK timestamps được thu tự động.
- [ ] Impact start và recovery criteria có cách đo.
- [ ] SLI pipeline có data-quality/freshness monitoring.
- [ ] Action có owner, deadline và retest evidence.
- [ ] Metric definitions được review sau thay đổi hệ thống.

## Tổng kết

Tính chỉ số từ timeline không chỉ là phép trừ timestamp. Người phân tích phải định nghĩa chính xác mốc bắt đầu/kết thúc, giữ riêng event time và ingestion time, xác minh clock, hiểu denominator và biểu diễn uncertainty. Các chỉ số như time to detect, acknowledge, mitigate, restore và verified recovery đo những giai đoạn khác nhau; MTTD/MTTA/MTTR chỉ có ý nghĩa khi định nghĩa và population được công bố.

Trong bộ dữ liệu thực hành, impact tới actionable alert là 3 phút, impact tới ACK là 8 phút, mitigation hoàn tất sau 31 phút và recovery được xác minh sau 70 phút. SLI trong cửa sổ incident là khoảng 95,6714%, burn rate xấp xỉ 43,29x và actual error budget consumption khoảng 7,01% theo giả định đã nêu. Các kết quả này vẫn phụ thuộc độ tin cậy của impact start, event coverage, denominator, clock và attribution. Báo cáo tốt luôn đi cùng công thức, nguồn, giới hạn và phần còn chưa biết để hỗ trợ Incident Command và cải tiến vận hành một cách công bằng.

