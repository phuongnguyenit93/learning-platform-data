# Thiết kế cơ chế xác minh, phản hồi và điều chỉnh ngưỡng cảnh báo

Một hệ thống giám sát báo “số yêu cầu dịch vụ giảm bất thường”. Sau năm phút, cảnh báo được chuyển vào nhóm trực. Một giờ sau, bộ phận dữ liệu phát hiện nguyên nhân là pipeline nạp chậm, không phải người dùng ngừng sử dụng dịch vụ. Hôm sau, cùng detector báo thêm ba cảnh báo cho một sự cố API thực sự. Nếu người vận hành chỉ bấm “đã xem” rồi đóng ticket, hệ thống **không biết mình bắt đúng hay sai**, không biết bao nhiêu vụ đã bị bỏ sót, và không thể điều chỉnh ngưỡng theo cách có căn cứ.

Phát hiện điểm bất thường chỉ là **đầu vào**. Một cơ chế có giá trị cần cả vòng đời: **kiểm tra chất lượng dữ liệu → phân loại và định tuyến → xác minh bằng chứng → ghi nhận feedback có nhãn và độ tin cậy → đối soát cảnh báo bị bỏ sót → đánh giá theo thời gian và chi phí → điều chỉnh ngưỡng có kiểm soát → giám sát sau thay đổi**. Một detector có ít cảnh báo sai nhưng bỏ qua sự cố nghiêm trọng chưa chắc tốt hơn một detector có nhiều cảnh báo hơn mà đội vận hành thực sự có thể xử lý.

Trong chương **Phát hiện bất thường** thuộc module **DATA_ANALYTICS**, bài này thực hành chuyển yêu cầu kinh doanh thành quy trình phân tích có thể kiểm chứng. Python/pandas và SQL được dùng để minh họa tạo bảng đánh giá, tính confusion matrix, chọn ngưỡng và kiểm tra phiên bản dữ liệu. **Không xem score bất thường là xác suất gian lận hay nguyên nhân nhân quả**, và không thay bước xác minh con người bằng một quyết định tự động không có cơ chế xem xét.

Ví dụ xuyên suốt **hoàn toàn giả định**: hệ thống S cho điểm anomaly từ **0 đến 5** trên các **cửa sổ giám sát hằng ngày đã đủ dữ liệu**. Có **24 cửa sổ validation** trong 01–24/10/2026 và **20 cửa sổ test giữ lại** trong 01–20/11/2026. Một nhóm kiểm tra độc lập giả định đã xác minh **toàn bộ** cửa sổ, kể cả những cửa sổ không hề phát cảnh báo: validation có **11 incident cần hành động trên 24 cửa sổ**; test có **9 trên 20**. Score chỉ là **thang thứ bậc**, **không phải xác suất 0–100%**. Hai ngưỡng thử nghiệm là **score ≥2** và **score ≥3**.

Ở validation, ngưỡng ≥2 phát **13 cảnh báo**, bắt **9/11 sự cố**, nhưng vượt năng lực **8 lượt rà soát cảnh báo** của đội trực trong chu kỳ minh họa; ngưỡng ≥3 phát **7 cảnh báo**, bắt **6/11 sự cố**, vừa năng lực nhưng bỏ sót nhiều hơn. Khi gán **0,5 triệu VND cho một cảnh báo được rà soát** và **5 triệu VND cho một sự cố bị bỏ sót**, tổn thất giả định của hai chính sách lần lượt là **16,5 triệu** và **28,5 triệu VND** trên validation. Các con số chỉ phục vụ phép tính quyết định và **không phải chi phí thực, hiệu quả thực hay xác suất đã hiệu chỉnh**.

> **Nguyên tắc:** không được dùng riêng tỷ lệ “người nhận bấm đúng” để chọn ngưỡng. Cần phân biệt **candidate, alert, incident, ticket, reviewer decision và ground truth đã xác minh**; lấy nhãn từ **cả vùng không cảnh báo**; đo **tỷ lệ bỏ sót, tốc độ phát hiện, tổng tải xử lý, tác động kinh doanh và lỗi dữ liệu** trước khi thay policy.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Diễn giải cơ chế **candidate → data QA → alert → investigation → adjudication → feedback → threshold revision**.
2. Phân biệt **điểm bất thường, cảnh báo phát ra, ticket điều tra, incident thực và verdict reviewer**.
3. Xác định target nhãn **incident cần hành động** thay vì gộp mọi điểm hiếm, data defect và sự kiện hợp lệ.
4. Thiết kế **một đơn vị đánh giá ổn định** để tính đúng precision, recall, FP/FN, không nhân sự cố theo số email.
5. Phân biệt xác minh lỗi dữ liệu, xác minh bối cảnh kinh doanh và xác minh root cause kỹ thuật.
6. Xây taxonomy feedback gồm **confirmed, legitimate, data defect, insufficient evidence, pending**, và chính sách loại trừ rõ.
7. Lưu **`candidate_id`, `alert_id`, `incident_id`, `generated_at`, `detected_at`, `data_as_of`, `adjudicated_at`** để truy vết.
8. Thiết kế SLA theo mức ưu tiên, người sở hữu và quy tắc escalation/cooldown.
9. Hiểu lý do đánh giá chỉ trên những cảnh báo đã review tạo **verification/selection bias**.
10. Thiết kế **independent audit** đối với cửa sổ điểm thấp và dùng nguồn incident bên ngoài detector.
11. Tính confusion matrix cho ngưỡng **≥2** và **≥3** trên 24 cửa sổ validation và 20 cửa sổ test.
12. Tính **precision, recall, false-positive rate, workload** và chi phí quyết định theo giả định.
13. Phân biệt **threshold optimization** theo chất lượng thống kê với **operational feasibility** theo năng lực đội trực.
14. Chọn ngưỡng trên validation, giữ test **chưa sử dụng** để kiểm tra ngoài mẫu theo thời gian.
15. Phân biệt **score thứ bậc** với xác suất **đã calibration**, không gọi score 4/5 là 80% rủi ro.
16. Thiết kế versioning cho **model, threshold, feature snapshot, reviewer labels và policy**.
17. Viết Python/pandas tái lập bảng nhãn, confusion matrix, chi phí và cảnh báo bỏ sót.
18. Viết SQL chọn **bản feedback hợp lệ mới nhất theo as-of**, tránh trùng dòng do JOIN nhiều revisions.
19. Đề xuất **rollback, shadow mode, canary và guardrail** khi điều chỉnh ngưỡng.
20. Soạn báo cáo ra quyết định có điều kiện với **nguồn bằng chứng, chi phí, giới hạn và bước tiếp theo**.

## 2. Xác định mục tiêu: muốn bắt điều gì để làm gì?

Một yêu cầu “giảm số cảnh báo sai” chưa phải mục tiêu hoàn chỉnh. Hãy hỏi:

| Câu hỏi | Ví dụ cần xác định |
| --- | --- |
| **Đối tượng theo dõi** | Dịch vụ S, region nào, metric accepted requests hay API failure rate? |
| **Đơn vị thời gian** | 5 phút, 1 giờ, 1 ngày; có đủ dữ liệu khi phát cảnh báo? |
| **Incident cần bắt** | Gián đoạn dịch vụ ảnh hưởng khách; công suất thiếu; sự cố ghi nhận sai? |
| **Ai có thể hành động** | SRE, Data Engineering, Operations, Product, Fraud Review? |
| **Deadline can thiệp** | Trong 15 phút, 2 giờ, hay kỳ review cuối tuần? |
| **Tổn thất của bỏ sót** | SLA, yêu cầu bị ảnh hưởng, thời gian gián đoạn, thiệt hại đã xác minh? |
| **Chi phí báo sai** | Thời gian điều tra, chuyển ca, đóng băng một quy trình không cần thiết? |
| **Tín hiệu khác hỗ trợ** | Incident reports, nguồn logs độc lập, dashboard health, campaign calendar? |

Trong fixture, **nhãn dương (1)** được định nghĩa chặt: một **incident dịch vụ S đã được nhóm kiểm chứng độc lập xác nhận, đủ điều kiện phải có hành động theo runbook** trong cửa sổ giám sát. **Nhãn âm (0)** là cửa sổ đã kiểm tra và **không có incident thuộc mục tiêu đó**. Một lỗi pipeline thuần túy có thể là sự cố quan trọng của Data Engineering, nhưng **không tự là incident dịch vụ thuộc target**; phải route sang quy trình data-quality riêng, tránh đưa dữ liệu thiếu vào detector nhu cầu như một âm hợp lệ.

## 3. Candidate, alert, ticket và incident không đồng nghĩa

~~~text
Đầy đủ calendar × service × region × window
                       │
              Quality / completeness gate
                ┌──────┴───────────┐
             HOLD                  PASS
        điều tra nguồn               │
                               Score 0...5
                                  │
                           Threshold policy
                      ┌───────────┴──────────┐
                 Không alert               Alert
                      │                      │
             Audit lấy mẫu                  Route + ACK
                      │                      │
                      └──────────┬───────────┘
                          Evidence review
                                  │
                         Adjudicated label
                                  │
                   Feedback + missed-incident audit
                                  │
                       Temporal evaluation
                                  │
                       Policy/version change
~~~

**Candidate** là một đơn vị có thể được chấm điểm dù không phát alert. **Alert** là thông điệp do policy phát sinh khi đủ điều kiện. **Ticket** là đơn vị công việc được giao; nhiều alerts có thể gom vào **một incident**. **Incident** là kết quả điều tra về sự kiện thực, có phạm vi và thời điểm. **Feedback** có thể là xác nhận, bác bỏ hoặc chưa đủ bằng chứng; việc “ACK” không có nghĩa đã có nhãn thật.

Nếu trong một sự cố 30 phút hệ thống gửi 12 email thì **12 không phải 12 sự cố**. Cần một `episode_id`/`incident_id` gộp và định nghĩa cách tính cảnh báo, tỷ lệ sai cũng như chi phí theo **đơn vị thống nhất**.

## 4. Thiết kế đơn vị đánh giá trước khi tính confusion matrix

Fixture giả định **mỗi cửa sổ giám sát hằng ngày là một đơn vị không chồng lấn**, cho dịch vụ S ở phạm vi đã cố định. Mỗi cửa sổ có:

- Một `window_id` bất biến, một `local_date`, một score dựa trên dữ liệu ở thời điểm được phép.
- Một nhãn đã được kiểm chứng độc lập sau khi outcome đủ trưởng thành.
- Một quyết định alert hoặc không alert tại ngưỡng đang đánh giá.
- Không có ticket được tính hai lần vì severity escalation.

**Đây là một tập tổng hợp nhỏ được tác giả thiết kế có tỷ lệ incident cao để dễ tính**, không đại diện cho tỷ lệ incident thật của bất kỳ dịch vụ nào. Các con số như “7 cảnh báo/24 cửa sổ” chỉ mô tả **đúng tập này**, không được tự ngoại suy thành alert/day hay workload toàn tổ chức.

Trong hệ thống thật, một incident có thể kéo dài nhiều cửa sổ. Lúc đó có thể dùng:

1. **Window-level classification** để kiểm tra phát hiện đúng cửa sổ.
2. **Episode-level detection** để đánh giá incident có được bắt **ít nhất một lần** và mất bao lâu.
3. **Ticket-level workload** để tính số lần người trực phải thực sự xử lý.

Không cộng ba mẫu số thành một “precision chung”.

## 5. Ba lớp kiểm chứng theo thứ tự

**Lớp A — Dữ liệu đủ điều kiện?** Kiểm tra nguồn, timezone, unique IDs, event schema, watermark, delayed ingestion và true zero khác missing. Khi không đủ, đặt `QUALITY_HOLD`; không ép thành score 0 hay kết luận nhu cầu giảm.

**Lớp B — Biến động hợp lý theo bối cảnh?** Đối chiếu weekday, mùa vụ, lịch hoạt động, khách hàng lớn, campaign đã công bố, giá, chính sách và các phân khúc. Một ngày cao hơn thường lệ có thể là tăng trưởng hợp lệ.

**Lớp C — Có incident cần hành động?** So logs độc lập, status API, tickets khách hàng, incident timeline, mức ảnh hưởng, diễn biến trước/sau khi can thiệp. Xác minh hình thái khác với chứng minh **nguyên nhân nhân quả**; có thể biết service degradation là thật mà chưa xác định được một rollout cụ thể gây ra nó.

Một alert có thể qua lớp A nhưng bị phân loại “hoạt động hợp lệ” ở lớp B; một alert khác có thể được chứng minh là data defect ở lớp A. Hai loại phải ghi **verdict khác nhau** để cải tiến detector đúng hướng.

## 6. Taxonomy của feedback: đừng dùng một nút “Đúng/Sai”

| Feedback state | Điều kiện tối thiểu | Xử lý |
| --- | --- | --- |
| `CONFIRMED_ACTIONABLE` | Có incident thuộc target và đủ evidence. | Label 1 sau khi adjudicated FINAL. |
| `VERIFIED_NORMAL` | Đã rà soát, không có incident theo định nghĩa. | Label 0, ghi phương pháp audit. |
| `EXPECTED_BUSINESS_EVENT` | Lịch/điều kiện hợp lệ đã được xác minh, không phải sự cố mục tiêu. | Label 0 hoặc loại khỏi một benchmark cụ thể **theo quy tắc định trước**; không âm thầm xóa. |
| `DATA_QUALITY_DEFECT` | Dữ liệu/định nghĩa metric sai hoặc thiếu, không thể tin score. | `QUALITY_HOLD` / loại khỏi bảng confusion của target dịch vụ; tạo ticket dữ liệu. |
| `INCONCLUSIVE` | Bằng chứng không đủ để kết luận. | Label **NULL**, chưa được tính TP/FP/FN/TN. |
| `PENDING_REVIEW` | Chưa được xử lý hoặc chưa đủ maturity. | Label **NULL**, theo dõi backlog review. |
| `REOPENED` | Có chứng cứ mới làm thay đổi kết luận trước. | Tạo **revision mới**, không ghi đè nhãn đã dùng ở bản đánh giá cũ. |

**Không** gán `PENDING_REVIEW = 0`, vì như vậy detector có thể trông precision thấp hoặc false-positive rate cao giả. **Không** coi tất cả “không ai phản hồi” là alarm sai; cảnh báo quan trọng nhất đôi khi cũng là cảnh báo chưa có người xử lý.

## 7. Trạng thái alert và trạng thái bằng chứng nên tách riêng

Một workflow có thể dùng hai trường:

**`workflow_status`**: `CREATED → ROUTED → ACKNOWLEDGED → INVESTIGATING → ESCALATED/RESOLVED → CLOSED` (có thể reopen theo ticket).

**`adjudication_status`**: `UNREVIEWED → PROVISIONAL → FINAL` hoặc `INCONCLUSIVE`, đi kèm `label_code` ở mục 6.

Ví dụ một ticket đã `CLOSED` vì trùng incident khác **không đồng nghĩa** `VERIFIED_NORMAL`. Nhãn của cửa sổ vẫn có thể **dương** vì cùng một incident đã xác nhận. Ngược lại một alert được `ACKNOWLEDGED` mới chỉ có người nhận; chưa đủ evidence để dùng làm ground truth.

### 7.1. Một bảng thời gian giúp audit

| Trường | Ý nghĩa |
| --- | --- |
| `window_start`, `window_end` | Thời gian outcome của đơn vị đánh giá, nửa mở. |
| `data_as_of`, `source_watermark` | Nguồn nào có sẵn khi tính score; kiểm soát completeness. |
| `generated_at` | Khi score/candidate thực sự được tạo. |
| `alert_issued_at` | Khi policy phát alert, không phải khi incident bắt đầu. |
| `acknowledged_at` | Khi người trực nhận. |
| `first_investigation_at` | Lúc điều tra bắt đầu, dùng tính delay. |
| `incident_start_at` | Khi tác động thực bắt đầu theo evidence. |
| `mitigated_at`, `resolved_at` | Khi ảnh hưởng được giảm/khôi phục. |
| `label_recorded_at`, `label_final_at` | Khi feedback được ghi và chốt, có revision. |
| `evaluation_as_of` | Snapshot dùng tính KPI, không hồi tố thông tin mới vào bản cũ. |

Đặc biệt, `detected_at` không được là ngày đầu incident nếu alert thực phát muộn. Đặt đúng múi giờ và dùng **timestamp đầy đủ**, không chỉ `DATE`, để tính MTTD/MTTA.

## 8. Chốt cadence của điểm, cảnh báo và nhãn

Ví dụ một cửa sổ `2026-10-10` ở timezone `Asia/Ho_Chi_Minh`:

| Mốc | Quy ước giả định |
| --- | --- |
| Cửa sổ quan sát | `[10/10 00:00, 11/10 00:00)` giờ Việt Nam. |
| Data-complete | **11/10 07:00+07** nếu ingestion SLA đạt. |
| Detector issue | **11/10 08:00+07**. |
| Review ban đầu | Theo severity/SLA của đội trực. |
| Incident label maturity | Muộn nhất **7 ngày sau ngày mục tiêu**, ví dụ 17/10 08:00 cho ngày 10/10, theo giả định bài. |
| Evaluation as-of | Chỉ sử dụng labels đã `FINAL` và được ghi trước as-of đánh giá. |

Nếu dữ liệu 10/10 thực tế đủ lúc 09:30, một detector chạy lúc 08:00 **không được** dùng actual cuối ngày đã sửa về sau để tính lại score issue cũ rồi cho rằng cảnh báo đã phát 08:00. Cần ghi `QUALITY_HOLD`, fallback an toàn hoặc phát một **issue mới** với timestamp chính xác.

## 9. Quy tắc SLA và phân tuyến phụ thuộc rủi ro

Một ma trận **minh họa, không phải SLA bắt buộc của mọi công ty**:

| Mức độ | Trigger sơ bộ | Owner | ACK SLA | Tiếp theo |
| --- | --- | --- | --- | --- |
| **Critical** | Safety/availability hard guardrail bị vi phạm, dù score thấp. | On-call SRE/Operations | **15 phút** | Kiểm tra nguồn/impact ngay, escalation nếu chưa có người xử lý. |
| **High** | Score cao + impact lớn, xác minh dữ liệu PASS. | Product Ops/SRE | **2 giờ** | Check service metric, người dùng bị ảnh hưởng, mở incident khi có evidence. |
| **Medium** | Residual bối cảnh hoặc chuỗi ngắn, impact vừa. | Analyst/Ops | **1 ngày làm việc** | Triage, gộp cảnh báo cùng episode. |
| **Low/audit** | Điểm thấp được chọn để đánh giá FN. | QA/Analyst độc lập | Theo lịch audit | Không dùng để paging khẩn cấp. |
| **Data quality HOLD** | Watermark thiếu, metric schema đổi, join nổ dòng. | Data Engineering | Theo data incident SLA | Chặn kết luận business, thông báo dashboard nguồn. |

**Không** để threshold anomaly học máy vô hiệu hóa **hard guardrails** về an toàn, bảo mật hoặc sự cố nghiêm trọng. Chúng có thể dùng alert route riêng với ngưỡng đã phê duyệt. Khi hệ thống cảnh báo quá tải, bảo vệ luồng critical trước thay vì tắt toàn bộ cảnh báo.

## 10. Quy trình xác minh một cảnh báo cụ thể

1. **Đóng băng evidence:** candidate ID, issue ID, detector version, features, score, threshold, source snapshots, timestamps.
2. **Kiểm tra dữ liệu:** đủ ngày/giờ, không duplicate, không missing-as-zero, kiểm tra deployment và ingestion status.
3. **Đọc bối cảnh:** weekday, campaign, khách mới, thay đổi giá/giờ, diễn biến các vùng.
4. **Xác minh ảnh hưởng:** attempts, accepted, error rate, latency, backlog, complaints; xác định metric nào thực sự đổi.
5. **Ghép incident:** có sự cố khác cùng phạm vi/giờ? Gộp ticket, giữ liên kết nhiều alert IDs.
6. **Đặt nhãn:** confirmed, verified normal, expected event, data defect hoặc inconclusive.
7. **Ghi mức độ bằng chứng:** log/query IDs, ai duyệt, thời điểm xác minh, lý do.
8. **Hành động:** mitigation/escalation có owner, quy trình rollback nếu cần.
9. **Đóng vòng phản hồi:** lưu label revision và đánh giá threshold trong kỳ review, không tự thay model ngay khi có một review.

Reviewer phải được khuyến khích ghi **“chưa đủ bằng chứng”** khi cần; ép mọi ticket thành đúng/sai làm nhãn huấn luyện nhiễu.

## 11. Ba tình huống điều tra độc lập

**A — Data delay:** ngày 06/10 được báo accepted requests giảm 40%; trong log ingestion `posted_at` trễ hai giờ, đối soát cuối ngày đầy đủ. Kết luận **`DATA_QUALITY_DEFECT`**, không gọi mất 40% nhu cầu, không dùng làm nhãn âm mặc định trong target service incident. Phải điều tra pipeline và sửa completeness gate.

**B — Sự cố kỹ thuật:** API errors tăng, request attempts không giảm tương ứng nhưng accepted requests rơi mạnh, có on-call incident và thời gian giảm tác động được xác nhận. Có thể adjudicate **`CONFIRMED_ACTIONABLE`** với evidence; **nguyên nhân gốc** có thể vẫn đang được phân tích, không cần bịa lỗi do deployment nếu chưa có log.

**C — Hoạt động kinh doanh hợp lệ:** số yêu cầu tăng trong ngày campaign đã phê duyệt, logs không lỗi, service capacity phù hợp. Có thể `EXPECTED_BUSINESS_EVENT`, với điều kiện campaign scope/date thực được xác minh và target ở mục 2 là **sự cố cần xử lý**, không phải mọi thay đổi nhu cầu. Vẫn có thể gửi forecast update cho vận hành, nhưng đừng gọi campaign lift là **tác động nhân quả** nếu chưa có thiết kế đối chứng.

**Cả ba tình huống trên tách rời fixture 24/20 cửa sổ** và không được cộng vào bảng confusion phía sau.

## 12. Chất lượng nguồn là điều kiện tiên quyết

Một detector có thể phát false alert khi:

- API/warehouse lag làm dữ liệu ngày chưa đầy đủ nhưng lại được thay thành 0.
- Retry/duplicate làm requests tăng đột ngột.
- Đổi tên event/SDK làm số ghi nhận giảm giả.
- Chuyển UTC sang local date sau GROUP BY, làm sai ngày.
- JOIN `request_daily` với nhiều campaign events tạo nhân bản volume.
- Một vùng bị thiếu và hệ thống chỉ tính vùng còn lại.
- Cache/ETL ghi dữ liệu revision rồi overwrite bản issue cũ.
- Model được tính bằng features từ tương lai so với lúc phát alert.

**Quality gate đề xuất:** `PASS`, `PROVISIONAL`, `HOLD`. Chỉ `PASS` mới tự đưa vào bảng đánh giá chính; `PROVISIONAL` có thể phát cảnh báo an toàn nếu có nguồn độc lập, phải gắn nhãn; `HOLD` chuyển sang data incident workflow. Nhãn `HOLD` không phải `normal` hay score 0.

## 13. Kiểm chứng bằng chứng phải tách nguồn khỏi mô hình

Nếu detector dùng chính `accepted_requests` để tạo score, rồi reviewer nói “đúng vì accepted requests giảm”, đó là **xác nhận vòng tròn**. Cần ít nhất một nguồn **không chỉ lặp lại chính score**:

| Câu hỏi | Nguồn đối chiếu gợi ý |
| --- | --- |
| Có mất chức năng thật? | API error rates, synthetic probes, on-call incident timeline. |
| Có khách bị ảnh hưởng? | Client attempts, complaints, support tickets, request traces. |
| Dữ liệu có sai? | Ingestion logs, completeness/watermark, reconciliation với operational DB. |
| Sự kiện hợp lệ? | Campaign approval, lịch lễ và lịch thay đổi công suất được ghi trước. |
| Nguyên nhân gốc? | Deploy log, rollback evidence, incident retrospective, thay đổi config. |
| Incident kết thúc? | Recovery time, metric phục hồi và xác nhận owner. |

**Evidence độc lập không nhất thiết có nghĩa causal identification.** Khi nghi có quan hệ nhân quả, cần kiểm tra diễn biến thời gian, nhóm đối chứng hoặc can thiệp phù hợp; việc hai đường biểu đồ thay đổi cùng lúc chỉ là một tín hiệu điều tra.

## 14. Không chỉ học từ các alert đã được người trực mở

**Selection/verification bias:** nếu chỉ có nhãn cho score≥3, nhóm score≤2 gần như không bao giờ được điều tra. Khi tính precision chỉ trên alert có phản hồi:

- Không biết bao nhiêu incident thật đã bị bỏ qua (**FN**).
- Các alert dễ giải thích có thể được phản hồi nhiều hơn, làm precision có vẻ cao.
- Reviewer có thể bị **automation bias**: thấy score cao nên tin có vấn đề.
- Các kỳ không alert có thể có data defects/sự kiện được người khác phát hiện.

Để đánh giá recall, phải có **cơ chế tìm incident ngoài luồng alert**: incident management system, customer escalations, independent spot checks, matched external signals, và audit lấy mẫu theo score band/region/time.

**Không gán mọi cửa sổ không alert là negative.** Khi nhãn chưa có, đó là **unknown**. Nếu lấy mẫu audit có xác suất không đều, cần báo coverage và dùng **sampling weights** phù hợp, đồng thời nêu giới hạn nếu thiếu nhãn phụ thuộc vào yếu tố không quan sát.

## 15. Thiết kế audit độc lập và tránh label leakage

Một kế hoạch khả thi:

1. **Liệt kê toàn bộ eligible windows**, bao gồm score thấp, không chỉ có alert.
2. Chọn **mẫu audit ngẫu nhiên trong từng score band, vùng và kỳ**, ghi tỷ lệ chọn trước khi xem verdict.
3. Ghép thêm incident reports độc lập để bắt những sự cố ngoài sampling.
4. Reviewer có thể **ẩn score/predicted label** khi adjudicate để hạn chế thiên lệch.
5. Có hai reviewer cho ca nghiêm trọng/bất đồng; adjudicator thứ ba giải quyết.
6. Giữ `UNKNOWN` cho ca thiếu bằng chứng, ghi maturity window và tỷ lệ chưa chốt.
7. Đo **label coverage** toàn bộ candidate population và từng score band, không chỉ những alert nhận phản hồi.
8. Khóa **label revision** tại `evaluation_as_of` và không dùng verdict sau kỳ để chỉnh ngược threshold đã phát.

Trong **fixture** tất cả 24 và 20 cửa sổ đều đã được audit độc lập và chốt nhãn để phép tính đơn giản. Thực tế làm vậy cho **toàn bộ** cửa sổ có thể quá tốn; việc audit lấy mẫu sẽ cần thống kê phù hợp và không tự cho kết quả nhỏ này đại diện cho production.

## 16. Khóa lịch train, validation, test và trưởng thành nhãn

| Giai đoạn | Ngày mục tiêu | Được dùng để làm gì? |
| --- | --- | --- |
| **Train/feature fitting** | Trước **01/10/2026** (không cung cấp dữ liệu trong fixture). | Xây score/model giả định đã được đóng băng trước validation. |
| **Validation** | **01–24/10/2026**, 24 cửa sổ. | Thử/chọn threshold có xét chi phí và capacity. |
| **Validation labels mature** | Muộn nhất **31/10 08:00+07** theo quy tắc 7 ngày. | Có thể chọn policy lúc **01/11 08:00+07**. |
| **Test giữ lại** | **01–20/11/2026**, 20 cửa sổ. | **Chỉ dùng một lần đánh giá** sau khi khóa policy. |
| **Test labels mature** | Muộn nhất **27/11 08:00+07**. | Báo cáo test sau kỳ, ví dụ **01/12/2026**. |

Score của mỗi target day chỉ được phát hành **08:00 ngày hôm sau khi data PASS**. Ground truth có thể chỉ được chốt sau **7 ngày**; label maturity và forecast horizon là hai khái niệm khác nhau. Việc score đã được tính trước nhãn là điều kiện bắt buộc để đánh giá ngoài mẫu có ý nghĩa.

Khi thấy kết quả test kém, không được **đổi threshold cho vừa test rồi vẫn gọi chính test đó là holdout chưa nhìn**. Phải khóa bản test cũ, ghi quyết định thay đổi và chuẩn bị một kỳ prospective mới.

## 17. Bảng điểm và nhãn validation

Score là **số thứ bậc 0, 1, 2, 3, 4, 5**; số càng lớn càng ưu tiên điều tra, **không phải xác suất sự cố**. Các nhóm sau là dữ liệu nhân tạo do bài tạo, mỗi cửa sổ có đúng một score và một nhãn xác minh.

| Score | Số cửa sổ validation | Incident đã xác minh (label=1) | Không có incident mục tiêu (label=0) |
| --- | ---: | ---: | ---: |
| **5** | 1 | **1** | 0 |
| **4** | 2 | **2** | 0 |
| **3** | 4 | **3** | **1** |
| **2** | 6 | **3** | **3** |
| **1** | 4 | **1** | **3** |
| **0** | 7 | **1** | **6** |
| **Tổng** | **24** | **11** | **13** |

Trên validation, prevalence của incident được kiểm chứng:

\[
\mathrm{Prevalence}_{\mathrm{val}}=\frac{11}{24}
\approx\boxed{45{,}83\%}.
\]

**Rất cao** so với nhiều hệ thống giám sát thực; đây là **mẫu giảng dạy chủ động chọn nhiều incident**. Precision phụ thuộc mạnh vào prevalence, nên không ngoại suy tỷ lệ này thành hiệu suất khi chạy trên hàng triệu cửa sổ bình thường.

## 18. Bảng điểm và nhãn test giữ lại

| Score | Số cửa sổ test | Incident đã xác minh (label=1) | Không có incident mục tiêu (label=0) |
| --- | ---: | ---: | ---: |
| **5** | 1 | **1** | 0 |
| **4** | 2 | **1** | **1** |
| **3** | 3 | **2** | **1** |
| **2** | 5 | **3** | **2** |
| **1** | 4 | **1** | **3** |
| **0** | 5 | **1** | **4** |
| **Tổng** | **20** | **9** | **11** |

Test prevalence \(9/20=\boxed{45\%}\) cũng cao do fixture. Test được dùng để đánh giá **policy đã chọn ở validation**, không dùng để chọn trước rồi sau đó tự tuyên bố policy ngoài mẫu đạt ngưỡng mong muốn.

## 19. Cách định nghĩa threshold và confusion matrix

Với ngưỡng nguyên \(T\):

\[
\widehat a_i(T)=\mathbf1(s_i\ge T),
\]

trong đó \(s_i\in\{0,1,2,3,4,5\}\) và \(a_i\in\{0,1\}\) là nhãn đã xác minh.

| | Incident thật \(a=1\) | Không incident \(a=0\) |
| --- | ---: | ---: |
| **Có alert (\(\widehat a=1\))** | TP | FP |
| **Không alert (\(\widehat a=0\))** | FN | TN |

Điều kiện để bảng 2×2 hợp lệ: **tất cả đơn vị tính đều có quality PASS và nhãn FINAL cùng định nghĩa**, và window IDs không trùng. Nếu có `PENDING`, `UNKNOWN` hoặc `QUALITY_HOLD`, phải báo **coverage** riêng, không ép các hàng đó vào TN.

Các công thức:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN},
\]

\[
\mathrm{FPR}=\frac{FP}{FP+TN},
\qquad
\mathrm{FNR}=\frac{FN}{FN+TP}.
\]

Khi mẫu số bằng 0, metric **không xác định**; không điền 0% cho đẹp báo cáo. `Alert workload` là \(TP+FP\), khác số incidents, và alert count có thể khác ticket count nếu có episode grouping.

## 20. Validation với threshold ≥3: ít cảnh báo, bỏ sót nhiều

Score ≥3 gồm score 5, 4, 3:

- **Alerts:** \(1+2+4=\boxed{7}\).
- **TP:** \(1+2+3=\boxed{6}\).
- **FP:** \(7-6=\boxed{1}\).
- **FN:** \(11-6=\boxed{5}\).
- **TN:** \(13-1=\boxed{12}\).

\[
\mathrm{Precision}_{T3}=\frac67
\approx\boxed{85{,}71\%},
\]

\[
\mathrm{Recall}_{T3}=\frac6{11}
\approx\boxed{54{,}55\%}.
\]

FPR \(=1/13\approx\boxed{7{,}69\%}\), FNR \(=5/11\approx\boxed{45{,}45\%}\). **Cảnh báo khá “sạch” trong fixture nhưng bỏ sót 5/11 incidents**, gồm 3 ở score 2, 1 ở score 1 và 1 ở score 0. Không thể kết luận việc bỏ sót có chi phí thấp nếu chưa biết severity/impact.

## 21. Validation với threshold ≥2: bắt nhiều hơn, tăng tải

Khi mở thêm score 2:

- **Alerts:** \(1+2+4+6=\boxed{13}\).
- **TP:** \(1+2+3+3=\boxed{9}\).
- **FP:** \(13-9=\boxed{4}\).
- **FN:** \(11-9=\boxed{2}\).
- **TN:** \(13-4=\boxed{9}\).

\[
\mathrm{Precision}_{T2}=\frac9{13}
\approx\boxed{69{,}23\%},
\]

\[
\mathrm{Recall}_{T2}=\frac9{11}
\approx\boxed{81{,}82\%}.
\]

FPR \(=4/13\approx\boxed{30{,}77\%}\); FNR \(=2/11\approx\boxed{18{,}18\%}\). Từ T3 chuyển sang T2, detector bắt thêm **3 incident thật** nhưng phải xử lý thêm **6 alert**, trong đó **3 alert không có incident mục tiêu**. Cần xem liệu đội trực có đủ nhân lực và tác động tránh bỏ sót có đáng với công rà soát.

## 22. So sánh ngưỡng trên validation

| Chỉ số | **T≥3** | **T≥2** |
| --- | ---: | ---: |
| Eligible windows | 24 | 24 |
| Incidents label=1 | 11 | 11 |
| **Alerts** | **7** | **13** |
| **TP / FP** | **6 / 1** | **9 / 4** |
| **FN / TN** | **5 / 12** | **2 / 9** |
| **Precision** | **85,71%** | **69,23%** |
| **Recall** | **54,55%** | **81,82%** |
| **FPR** | **7,69%** | **30,77%** |
| **Số alert tăng so T≥3** | — | **+6** |

**Không** kết luận “T≥3 tốt hơn vì precision cao”, cũng **không** kết luận “T≥2 tốt hơn vì recall cao”. Đây là **đường đánh đổi** giữa nhiễu/khối lượng xử lý và sự cố bị bỏ qua. Với hệ thống xử lý thật, phải cộng thêm ràng buộc **SLA, ca trực, severity, review time và tác động khi hành động**.

## 23. Ràng buộc năng lực xử lý: ngưỡng thống kê chưa chắc khả thi

Giả sử trong chu kỳ 24 cửa sổ tương tự validation, đội trực chỉ đủ **8 lượt rà soát alert**. Đây là **giả định capacity dành riêng cho luồng xử lý alert**, còn chương trình audit độc lập ở mục 15 có nguồn lực riêng; nếu dùng chung đội, phải tính cả hai vào tải.

- **T≥3:** 7 alerts ⇒ **đủ năng lực** với capacity 8, còn 1 slot dự phòng.
- **T≥2:** 13 alerts ⇒ **vượt capacity 5 lượt**.

Nói “cứ dùng T≥2 vì có lợi” là thiếu điều kiện thực hiện. Khi alert đến nhanh hơn khả năng xử lý, reviewer có thể không hoàn tất kịp, backlog điều tra tăng và detector mất hiệu quả thực tế. Một số phương án:

1. Giữ **T≥3** trong luồng sản xuất, mở **shadow mode T≥2** để đo thêm score-2 cases mà không paging tràn lan.
2. Tăng capacity operational từ 8 lên **ít nhất 13 lượt** trong chu kỳ, kiểm tra khối lượng review/SLA trước khi hạ ngưỡng.
3. Chỉ đưa score-2 alerts có **severity cao/impact lớn** vào luồng ưu tiên bằng **policy mới được kiểm định riêng**; không gọi kết quả của policy ấy là kết quả T≥2 thuần.
4. Thiết kế **episode grouping, enrichment và suppression có kiểm soát** để giảm công người, nhưng không xóa hard safety alerts.

**Năng lực “8 trên 24 cửa sổ” là giả định trong fixture**, không phải công suất thực của một ca/tuần doanh nghiệp. Không suy “mỗi analyst làm được đúng 8 alert” từ bảng này.

## 24. Tính chi phí quyết định minh họa

Giả định:

- Mỗi **alert được đưa vào review** tốn **500.000 VND**, bất kể cuối cùng là TP hay FP.
- Mỗi **incident thuộc target bị bỏ sót** tốn thêm **5.000.000 VND** theo quy ước bài.
- Chưa tính chi phí khắc phục TP, trùng ticket, trọng số severity, thiệt hại lan truyền hay lợi ích từ việc phát hiện sớm.

Hàm loss:

\[
\boxed{
L(T)=500000(TP+FP)+5000000(FN).
}
\]

Trên validation:

\[
L(T\ge3)=7(500000)+5(5000000)
=\boxed{28500000\text{ VND}},
\]

\[
L(T\ge2)=13(500000)+2(5000000)
=\boxed{16500000\text{ VND}}.
\]

**Giảm loss giả định 12 triệu** khi hạ ngưỡng từ 3 xuống 2 trên validation, **nhưng phương án T≥2 vượt capacity hiện tại**, nên chưa phải lựa chọn triển khai an toàn. Các giá trị 0,5 và 5 triệu chỉ là **tham số kịch bản**, không phải đo lường kinh tế đã được kiểm định. Nếu một incident chỉ gây tổn thất 100 nghìn hoặc một review tốn 2 triệu, kết luận có thể đổi hẳn.

## 25. Threshold sensitivity: khi nào hạ ngưỡng đáng giá?

Giữ ký hiệu \(c_R\) là **chi phí điều tra mỗi alert** và \(c_M\) là **chi phí giả định của một incident bị bỏ sót**, tính ở cùng đơn vị tiền.

Từ T≥3 xuống T≥2 trên validation:

- Alert tăng \(13-7=6\).
- FN giảm \(5-2=3\).
- Vì thế mức đổi loss là:

\[
\boxed{
L(T2)-L(T3)=6c_R-3c_M.
}
\]

Nếu **không xét capacity** và mọi chi phí cố định như giả định, T≥2 có loss nhỏ hơn khi:

\[
6c_R-3c_M<0
\quad\Longleftrightarrow\quad
\boxed{c_M>2c_R}.
\]

Với \(c_R=0{,}5\) triệu, điều kiện là \(c_M>1\) triệu VND/incident. Bài lấy \(c_M=5\) triệu nên T≥2 có loss thấp hơn validation. **Đây chỉ là độ nhạy có điều kiện**, không phải một định luật chọn ngưỡng: nếu severity khác nhau, nhãn không đủ hoặc alert review thay đổi outcome, phải làm mô hình chi phí phù hợp hơn.

**Nút thắt triển khai vẫn là năng lực 8 alert reviews**, không phải bất đẳng thức trên giấy. Lợi ích giả định không thể được hiện thực nếu các alert mới không được xử lý trước SLA.

## 26. Kiểm tra một lần trên test đã giữ lại

Sau khi chọn policy dựa **chỉ validation** và capacity, hãy đánh giá trên **test 20 cửa sổ**, gồm 9 incident và 11 cửa sổ âm đã được xác minh độc lập.

Với **T≥3**: score 5/4/3 tạo \(1+2+3=\boxed{6}\) alerts:

- TP \(=1+1+2=\boxed{4}\).
- FP \(=6-4=\boxed{2}\).
- FN \(=9-4=\boxed{5}\).
- TN \(=11-2=\boxed{9}\).

\[
\mathrm{Precision}_{\mathrm{test},T3}=\frac46
\approx\boxed{66{,}67\%},
\quad
\mathrm{Recall}_{\mathrm{test},T3}=\frac49
\approx\boxed{44{,}44\%}.
\]

Với **T≥2**, cộng nhóm score 2 gồm 5 cửa sổ với 3 incident:

- Alerts \(=6+5=\boxed{11}\).
- TP \(=4+3=\boxed{7}\); FP \(=11-7=\boxed{4}\).
- FN \(=9-7=\boxed{2}\); TN \(=11-4=\boxed{7}\).

\[
\mathrm{Precision}_{\mathrm{test},T2}=\frac7{11}
\approx\boxed{63{,}64\%},
\quad
\mathrm{Recall}_{\mathrm{test},T2}=\frac79
\approx\boxed{77{,}78\%}.
\]

| Chỉ số test | **T≥3** | **T≥2** |
| --- | ---: | ---: |
| **Alerts** | **6** | **11** |
| **TP / FP** | **4 / 2** | **7 / 4** |
| **FN / TN** | **5 / 9** | **2 / 7** |
| **Precision** | **66,67%** | **63,64%** |
| **Recall** | **44,44%** | **77,78%** |
| **FPR** | \(2/11=\) **18,18%** | \(4/11=\) **36,36%** |
| **Workload ≤8?** | **Có** | **Không** |

Trong test, precision của T≥3 giảm từ **85,71% validation** xuống **66,67% test**, recall từ **54,55%** xuống **44,44%**. Hai tập **rất nhỏ**; đây có thể là sample variability hoặc sự thay đổi thực, chưa đủ bằng chứng kết luận drift. Điều quan trọng là phải **công bố kết quả giữ lại không đẹp** thay vì liên tục sửa threshold theo test rồi quảng bá nó là out-of-sample.

## 27. Chi phí trên test và giới hạn kết luận

Vẫn dùng \(c_R=500.000\) VND/alert và \(c_M=5.000.000\) VND/FN:

\[
L_{\mathrm{test}}(T3)
=6(500000)+5(5000000)
=\boxed{28000000\text{ VND}}.
\]

\[
L_{\mathrm{test}}(T2)
=11(500000)+2(5000000)
=\boxed{15500000\text{ VND}}.
\]

Theo bộ chi phí giả định, T≥2 ít loss hơn **12,5 triệu VND** trên test, nhưng vẫn **vượt capacity 8** nếu mỗi alert đều phải review trong cùng chu kỳ. **Không thể vừa giả định chỉ có 8 slot, vừa báo mọi alert của T≥2 đều được xử lý đầy đủ và đúng SLA**.

Ngoài ra, offline test chỉ đánh giá **độ trùng giữa score và nhãn incident**. Nó **không chứng minh** nếu thực sự phát thêm cảnh báo thì sẽ tránh được 5 triệu thiệt hại cho mọi incident, vì cần biết **thời gian phát hiện, khả năng can thiệp và outcome phản thực tế**. Muốn đo tác động triển khai policy, dùng prospective trial/shadow-to-canary với guardrails, không chỉ confusion matrix.

## 28. Cơ chế phản hồi phải có độ trễ và snapshot

Lấy ví dụ cửa sổ test cuối **20/11/2026**:

- Detector phát score/alert có thể vào **21/11 08:00+07** sau khi data source PASS.
- Nhãn incident có thể chưa `FINAL` tới **27/11 08:00+07**.
- Báo cáo test được dựng **01/12** mới được dùng nhãn đã chốt.

Không tạo `label=0` lúc 21/11 chỉ vì chưa có ticket. Cần lưu `event_time`, `ingestion_time`, `score_issued_at`, `label_recorded_at`, `label_final_at`, `evaluation_as_of`.

Khi một incident mới được xác nhận sau 01/12, phải tạo **revision label** và có thể phát hành **báo cáo accuracy revision**, không ghi đè báo cáo ngày 01/12. Điều này đặc biệt quan trọng nếu root-cause investigation kéo dài hơn 7 ngày giả định: **quy tắc maturity là SLA thiết kế, không phải cam kết mọi case có thể chốt trong 7 ngày**.

## 29. Đánh giá chất lượng reviewer và sự đồng thuận nhãn

Một feedback loop tốt cần kiểm tra cả **detector** lẫn **quy trình xác minh**:

1. **Rubric nhãn**: thế nào là incident actionable, expected event, data defect, unknown?
2. **Evidence minimum**: cần log/ticket nào; một screenshot dashboard có đủ không?
3. **Blind review**: nếu khả thi, reviewer không nhìn score để hạn chế xác nhận theo dự đoán.
4. **Double review**: ưu tiên các ca nghiêm trọng hoặc bất đồng; lưu hai verdict ban đầu.
5. **Adjudication**: người thứ ba phán quyết nếu hai nhãn khác nhau, ghi lý do thay đổi.
6. **Inter-rater agreement**: báo tỷ lệ đồng thuận và, khi phù hợp, Cohen's kappa; không coi agreement cao khi đa số đều âm là chất lượng mặc nhiên tốt.
7. **Label stability**: tỷ lệ nhãn bị mở lại, thời gian chốt, phân bố `INCONCLUSIVE`.
8. **Reviewer independence**: người duyệt threshold không tự ý chỉnh nhãn để policy trông tốt hơn.

Nếu 10/20 ca đang `PENDING`, precision tính trên 10 ca còn lại **không đại diện** nếu ca khó có nhiều khả năng chưa chốt. Báo cả coverage và mẫu nào thiếu, chứ không giấu những ca chưa biết.

## 30. Điều chỉnh ngưỡng theo severity, nhóm và thời gian

Một ngưỡng chung có thể kém khi:

- Đơn vị nhiều traffic có score distribution khác đơn vị nhỏ.
- Ngày Chủ nhật khác ngày làm việc.
- Incident safety phải ưu tiên dù anomaly score thấp.
- Reviewer capacity khác nhau theo ca, kỳ nghỉ hoặc bộ phận.
- Có chiến dịch đã được duyệt làm tăng biến động hợp lệ.

Tuy nhiên **ngưỡng riêng theo vùng/ca** cần đủ dữ liệu để đánh giá false-alert rate và recall; nếu mỗi nhóm chỉ có hai incident, một threshold “tối ưu” thường là overfit. Có thể sử dụng **pooled/hierarchical calibration**, business guardrails bất biến và monitoring theo từng phân khúc.

**Không tự động hạ ngưỡng khi vừa thấy một FN**, cũng không tăng ngưỡng ngay sau một hôm nhiều FP. Đặt **chu kỳ review, minimum sample, quy trình phê duyệt, thời gian quan sát sau thay đổi và quy tắc rollback**.

### 30.1. Score cao chưa chắc là probability cao

Score 4/5 của fixture là **mức xếp hạng 4**, không tự có nghĩa incident probability 80%. Nếu cần dự báo xác suất, phải xây/hiệu chỉnh mô hình xác suất riêng và đánh giá reliability, Brier score/log loss, calibration theo nhóm/thời gian. Dữ liệu có 20–24 cửa sổ không đủ để suy ra calibration production đáng tin.

## 31. Chọn policy tối thiểu có thể triển khai

Với **ngưỡng duy nhất T≥2 hoặc T≥3**, **capacity 8** và validation làm tiêu chuẩn ra quyết định, hướng xử lý nhất quán là:

**Giai đoạn đầu:** dùng **T≥3** cho luồng operational alerts trong pilot vì 7/24 alerts nằm trong capacity minh họa, nhưng **ghi rõ recall validation chỉ 54,55%** và không coi policy là phát hiện đủ mọi sự cố.

**Song song:** ghi score≥2 trong **shadow mode** không paging, làm **audit độc lập ở các score band thấp** và thu thập incidents không do detector phát hiện. Không bỏ qua hard safety rules.

**Điều kiện nâng cấp:** khi chứng minh nhu cầu kiểm tra thêm và bảo đảm capacity đủ **ít nhất 13 lượt trên chu kỳ tương đương validation**, có thể thiết kế canary ngưỡng T≥2, đo latency/cost/coverage thực, rồi đưa ra quyết định mới. Có thể dùng một routing policy kết hợp impact/priority thay vì ngưỡng cứng, nhưng chính policy mới phải có đánh giá riêng.

**Không suy ra phải tăng ngay 5 nhân sự**: chênh capacity là **5 lượt review**, không phải 5 nhân viên; muốn tính người phải biết thời gian mỗi review, thời gian trực, số ca và công suất song song.

## 32. Phát hành ngưỡng mới: shadow, canary, rollback

~~~text
Policy v1: T >= 3   ───► operational alerts ──► reviewer
          │
          └──► Shadow v2: T >= 2
                     │
               ghi nhưng không paging
                     │
                audit + cost + capacity
                     │
              canary giới hạn phạm vi
                ┌────┴─────┐
             đạt SLA     lỗi/overload
                │           │
          phê duyệt mở    rollback v1
             rộng             │
                └────► review và giữ audit history
~~~

Quy trình thay đổi:

1. Khóa snapshot train/validation và đánh giá trên test giữ lại đúng một lần.
2. Ghi **policy ID**, threshold, detector version, nhóm áp dụng, effective timestamp và approval.
3. Chạy shadow cùng traffic, đo số alert dự kiến **và cảnh báo có được review thật không**.
4. Canary trên phạm vi nhỏ có kiểm soát, đảm bảo luồng safety không bị chặn.
5. Theo dõi **review queue, ACK SLA, false alerts, severity-weighted FN**, dữ liệu quality và phản hồi người trực.
6. Mở rộng nếu các guardrails đạt; rollback nếu alert flood, stale data, label integrity hoặc latency vượt giới hạn.
7. Giữ nguyên các **vintages**; đánh giá lại sau khi outcome đủ trưởng thành, không rewrite policy lịch sử.

Một threshold change **không tự là cải tiến**; phải chứng minh chính sách mới **vận hành được và cải thiện quyết định** trong hoàn cảnh thực.

## 33. Thiết kế bảng lưu candidate, nhãn và quyết định

Ví dụ schema logic, chưa phải cấu trúc cố định cho mọi hệ thống:

| Bảng | Khóa / trường quan trọng | Vai trò |
| --- | --- | --- |
| `candidate_issues` | `issue_id, window_id, service_id, local_date, score, generated_at, detector_version, source_snapshot_id, quality_status` | Một bản score bất biến tại một issue; **lưu cả cửa sổ không alert**. |
| `alert_decisions` | `alert_id, issue_id, window_id, policy_id, threshold, issued_at, severity, routing_status` | Một quyết định phát cảnh báo, có thể không tồn tại với cửa sổ score thấp. |
| `review_feedback_versions` | `window_id, revision_no, recorded_at, status, label_code, actionable_label, reviewer_id, evidence_refs` | Nhiều revisions, lấy bản hợp lệ theo `evaluation_as_of`. |
| `incident_registry` | `incident_id, start_at, end_at, scope, severity, confirmation_status, evidence` | Nguồn incidents độc lập để bắt FN và gom episode. |
| `policy_registry` | `policy_id, score_version, threshold, effective_from, effective_to, owner, approval` | Có thể tái hiện quyết định vào thời điểm cũ. |
| `evaluation_snapshots` | `evaluation_id, dataset_vintage, policy_id, label_as_of, metrics, exclusions` | Đóng băng báo cáo và tính lại khi nhãn đổi. |

Chọn **khóa theo đơn vị đánh giá** (`window_id`) và **khóa bản phát hành** (`issue_id`). Nếu cùng một cửa sổ được score lại sau correction, giữ hai issues, không overwrite; khi đo policy đã vận hành phải chọn **issue thực sự sẵn có ở lúc ra quyết định**.

## 34. SQL: lưu score và feedback có revision

Ví dụ PostgreSQL, bảng **demo** nhằm diễn giải ràng buộc chứ không chạy migration cho production:

~~~sql
CREATE TABLE IF NOT EXISTS candidate_issues_demo (
    issue_id text NOT NULL,
    window_id text NOT NULL,
    service_id text NOT NULL,
    local_date date NOT NULL,
    score smallint NOT NULL CHECK (score BETWEEN 0 AND 5),
    generated_at timestamptz NOT NULL,
    data_as_of timestamptz NOT NULL,
    detector_version text NOT NULL,
    source_snapshot_id text NOT NULL,
    quality_status text NOT NULL,
    PRIMARY KEY (issue_id, window_id)
);

CREATE TABLE IF NOT EXISTS review_feedback_versions_demo (
    window_id text NOT NULL,
    revision_no integer NOT NULL,
    recorded_at timestamptz NOT NULL,
    final_at timestamptz,
    adjudication_status text NOT NULL,
    label_code text NOT NULL,
    actionable_label smallint CHECK (actionable_label IN (0, 1)),
    evidence_ref text,
    reviewer_id text NOT NULL,
    PRIMARY KEY (window_id, revision_no)
);

-- Không UPDATE row cũ để giả vờ một verdict mới đã có từ trước.
-- Khi bằng chứng thay đổi, thêm một revision mới với recorded_at thật.
-- Incident registry và policy registry cần có khóa riêng khi vận hành.
~~~

**Đặc biệt:** hàng `quality_status='HOLD'` không được âm thầm tham gia bảng confusion. `PENDING`/`INCONCLUSIVE` phải có `actionable_label=NULL`. Hãy tách permissions người tạo score, người adjudicate và người duyệt policy.

## 35. SQL: chọn nhãn mới nhất theo as-of mà không nhân dòng

Giả sử mỗi `window_id` của ví dụ chỉ có **một issue ứng với policy đang đánh giá**; nếu có nhiều issues, phải khóa đúng `issue_id` theo `generated_at` trước khi JOIN.

~~~sql
-- PostgreSQL: snapshot đánh giá sau maturity test.
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-01 08:00:00+07'
           AS evaluation_as_of
),
ranked_feedback AS (
    SELECT
        v.window_id, v.revision_no, v.recorded_at,
        v.adjudication_status, v.actionable_label,
        ROW_NUMBER() OVER (
            PARTITION BY v.window_id
            ORDER BY v.recorded_at DESC, v.revision_no DESC
        ) AS rn
    FROM review_feedback_versions_demo v
    CROSS JOIN params p
    WHERE v.recorded_at <= p.evaluation_as_of
),
latest_feedback AS (
    SELECT window_id, adjudication_status, actionable_label
    FROM ranked_feedback
    WHERE rn = 1
),
population AS (
    SELECT
        c.window_id, c.score, c.quality_status,
        l.adjudication_status, l.actionable_label
    FROM candidate_issues_demo c
    LEFT JOIN latest_feedback l
      ON l.window_id = c.window_id
    WHERE c.service_id = 'S'
      AND c.issue_id = 'test_202611_frozen'
)
SELECT
    COUNT(*) AS n_candidate_issues,
    COUNT(*) FILTER (WHERE quality_status <> 'PASS')
        AS n_quality_not_pass,
    COUNT(*) FILTER (
        WHERE adjudication_status <> 'FINAL'
           OR adjudication_status IS NULL
           OR actionable_label IS NULL
    ) AS n_unlabeled,
    COUNT(*) FILTER (
        WHERE quality_status = 'PASS'
          AND adjudication_status = 'FINAL'
          AND actionable_label IN (0, 1)
    ) AS n_evaluable
FROM population;
~~~

Với **fixture test**, mong `n_candidate_issues=20`, `n_quality_not_pass=0`, `n_unlabeled=0`, `n_evaluable=20`. Khi không đạt, **không** tính chỉ số như thể mọi cửa sổ đã có nhãn. Query chọn **revision mới nhất được biết tại evaluation_as_of**, sau đó mới xét FINAL; không lọc `status='FINAL'` *trước* bước xếp revision, vì như vậy một nhãn FINAL cũ có thể lấn át revision mới đang bị reopen.

### 35.1. Cẩn trọng với khóa revision

Nếu một `window_id` có thể thuộc nhiều dịch vụ hoặc nhiều loại incident target, phải mở rộng khóa thành **`service_id × scope × window_id × label_definition_version`**. Không áp dụng nhãn của metric khác vào chính sách S. Với alert severity khác nhau, giữ policy ID/version khi phân tích tải review.

## 36. SQL: tính confusion theo threshold trên population đã chốt

Ví dụ dựa trên một view chuẩn hóa `candidate_labels_final_snapshot` với **một hàng duy nhất/cửa sổ**, `cohort`, `score`, `actionable_label` 0/1, `quality_status`, `label_status`, `evaluation_as_of`. View chỉ được xuất bản sau khi QA chứng minh đủ nhãn, không có data leakage.

~~~sql
-- PostgreSQL: đánh giá THUẦN threshold score>=2 hoặc >=3.
WITH thresholds AS (
    SELECT 2::integer AS threshold
    UNION ALL
    SELECT 3::integer AS threshold
),
evaluable AS (
    SELECT window_id, score, actionable_label
    FROM candidate_labels_final_snapshot
    WHERE cohort = 'validation_202610'
      AND quality_status = 'PASS'
      AND label_status = 'FINAL'
      AND actionable_label IN (0, 1)
      AND evaluation_as_of =
          TIMESTAMPTZ '2026-11-01 08:00:00+07'
),
scored AS (
    SELECT
        t.threshold, e.window_id, e.score, e.actionable_label,
        CASE WHEN e.score >= t.threshold THEN 1 ELSE 0
        END AS alert_predicted
    FROM evaluable e CROSS JOIN thresholds t
)
SELECT
    threshold,
    COUNT(*) AS n_windows,
    SUM(CASE WHEN alert_predicted = 1 AND actionable_label = 1
             THEN 1 ELSE 0 END) AS tp,
    SUM(CASE WHEN alert_predicted = 1 AND actionable_label = 0
             THEN 1 ELSE 0 END) AS fp,
    SUM(CASE WHEN alert_predicted = 0 AND actionable_label = 1
             THEN 1 ELSE 0 END) AS fn,
    SUM(CASE WHEN alert_predicted = 0 AND actionable_label = 0
             THEN 1 ELSE 0 END) AS tn
FROM scored
GROUP BY threshold
ORDER BY threshold;
~~~

Kỳ vọng validation: **T≥2 có TP9/FP4/FN2/TN9**, **T≥3 có TP6/FP1/FN5/TN12**. **Phải kiểm tra trước** view có đúng **24 distinct `window_id`**, đủ 24 nhãn, và không có duplicate issuances. Nếu chỉ 21 nhãn FINAL thì câu SQL vẫn chạy nhưng **không cho phép** diễn giải recall trên toàn bộ 24 cửa sổ.

## 37. Python: tạo bộ validation/test có nhãn đầy đủ

Các đoạn Python dùng `pandas`/`NumPy`, thiết kế để chạy **theo thứ tự trong một notebook** nếu đã cài thư viện. Đây là **code minh họa, không được thực thi trong bước biên soạn Markdown**. Mọi nhãn đều do bài học cài; không mô phỏng một quy trình adjudication thật.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
val_scores = np.array([
    5, 4, 4, 3, 3, 3, 3,
    2, 2, 2, 2, 2, 2,
    1, 1, 1, 1,
    0, 0, 0, 0, 0, 0, 0,
], dtype=int)
val_truth = np.array([
    1, 1, 1, 1, 1, 1, 0,
    1, 1, 1, 0, 0, 0,
    1, 0, 0, 0,
    1, 0, 0, 0, 0, 0, 0,
], dtype=int)
test_scores = np.array([
    5, 4, 4, 3, 3, 3,
    2, 2, 2, 2, 2,
    1, 1, 1, 1,
    0, 0, 0, 0, 0,
], dtype=int)
test_truth = np.array([
    1, 1, 0, 1, 1, 0,
    1, 1, 1, 0, 0,
    1, 0, 0, 0,
    1, 0, 0, 0, 0,
], dtype=int)

def make_cohort(name, start_day, scores, truth):
    if len(scores) != len(truth):
        raise ValueError("scores/truth lengths mismatch")
    dates = pd.date_range(
        start_day, periods=len(scores), freq="D", tz=TZ
    )
    z = pd.DataFrame({
        "window_id": [f"{name}_{i+1:02d}" for i in range(len(scores))],
        "cohort": name,
        "local_date": dates,
        "score": scores,
        "actionable_label": truth,
        "quality_status": "PASS",
        "label_status": "FINAL",
    })
    # Day t full data available at 07:00 on t+1; issue at 08:00.
    z["score_issued_at"] = (
        z["local_date"] + pd.Timedelta(days=1, hours=8)
    )
    # Teaching-only: evidence label completed at t+7 days, 08:00.
    z["label_final_at"] = (
        z["local_date"] + pd.Timedelta(days=7, hours=8)
    )
    return z

validation = make_cohort(
    "validation", "2026-10-01", val_scores, val_truth
)
test = make_cohort(
    "test", "2026-11-01", test_scores, test_truth
)
assert len(validation) == 24 and len(test) == 20
assert validation["window_id"].is_unique
assert test["window_id"].is_unique
assert int(validation["actionable_label"].sum()) == 11
assert int(test["actionable_label"].sum()) == 9
assert validation["score_issued_at"].lt(
    validation["label_final_at"]
).all()
assert validation["label_final_at"].max() <= pd.Timestamp(
    "2026-11-01T08:00:00+07:00"
)
assert test["label_final_at"].max() <= pd.Timestamp(
    "2026-12-01T08:00:00+07:00"
)
~~~

Trong production, **không được tạo `actionable_label` từ chính score**. Nhãn phải đến từ evidence/incident audit độc lập, có revision và maturity. Bảng ngày/score ở đây **cố tình sắp theo score** trong mỗi cohort để dễ kiểm tra; thứ tự ngày **không phản ánh một mô hình chuỗi thời gian thực**, không dùng nó để suy event trend theo lịch.

## 38. Python: confusion matrix và kiểm tra theo score band

~~~python
def evaluate_threshold(df, threshold):
    if not df["window_id"].is_unique:
        raise ValueError("Duplicate candidate windows")
    if not df["quality_status"].eq("PASS").all():
        raise ValueError("Quality gate has unresolved issues")
    if not df["label_status"].eq("FINAL").all():
        raise ValueError("Incomplete adjudications")
    if not df["actionable_label"].isin([0, 1]).all():
        raise ValueError("Unknown labels; cannot compute confusion")

    pred = df["score"].ge(threshold).to_numpy()
    actual = df["actionable_label"].eq(1).to_numpy()
    tp = int(np.sum(pred & actual))
    fp = int(np.sum(pred & ~actual))
    fn = int(np.sum(~pred & actual))
    tn = int(np.sum(~pred & ~actual))
    assert tp + fp + fn + tn == len(df)
    return {
        "threshold": threshold,
        "n": len(df),
        "alerts": tp + fp,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": tp / (tp + fp) if tp + fp else np.nan,
        "recall": tp / (tp + fn) if tp + fn else np.nan,
        "fpr": fp / (fp + tn) if fp + tn else np.nan,
    }

expected_confusion = {
    ("validation", 2): (9, 4, 2, 9),
    ("validation", 3): (6, 1, 5, 12),
    ("test", 2): (7, 4, 2, 7),
    ("test", 3): (4, 2, 5, 9),
}
results = []
for name, sample in [("validation", validation), ("test", test)]:
    for t in [2, 3]:
        item = evaluate_threshold(sample, t)
        item["cohort"] = name
        actual = (item["tp"], item["fp"], item["fn"], item["tn"])
        assert actual == expected_confusion[(name, t)]
        results.append(item)

metrics = pd.DataFrame(results)
print(metrics[[
    "cohort", "threshold", "alerts", "tp",
    "fp", "fn", "tn", "precision", "recall",
]])
assert np.isclose(
    metrics.query("cohort == 'validation' and threshold == 3")
           ["precision"].iloc[0],
    6 / 7
)
assert np.isclose(
    metrics.query("cohort == 'test' and threshold == 2")
           ["recall"].iloc[0],
    7 / 9
)
~~~

Chỉ được dùng `validation` để **chọn threshold**. Ở đây tính thử cả hai ngưỡng trên test để **mô tả tradeoff trong bài giảng**, nhưng khi triển khai thật, policy chọn trước và kết quả test của policy đó là số nên ghi chính thức; không quay lại chọn threshold dựa trên test rồi báo test là dữ liệu hoàn toàn chưa được dùng.

## 39. Python: chi phí, năng lực và độ nhạy của quyết định

~~~python
REVIEW_VND = 500_000
MISSED_INCIDENT_VND = 5_000_000
REVIEW_CAPACITY = 8  # pilot assumption over the comparable evaluation cycle

metrics["loss_vnd"] = (
    metrics["alerts"] * REVIEW_VND
    + metrics["fn"] * MISSED_INCIDENT_VND
)
metrics["within_review_capacity"] = (
    metrics["alerts"] <= REVIEW_CAPACITY
)

def get_row(name, threshold):
    return metrics.loc[
        (metrics["cohort"] == name)
        & (metrics["threshold"] == threshold)
    ].iloc[0]

assert int(get_row("validation", 2)["loss_vnd"]) == 16_500_000
assert int(get_row("validation", 3)["loss_vnd"]) == 28_500_000
assert int(get_row("test", 2)["loss_vnd"]) == 15_500_000
assert int(get_row("test", 3)["loss_vnd"]) == 28_000_000
assert not bool(get_row("validation", 2)["within_review_capacity"])
assert bool(get_row("validation", 3)["within_review_capacity"])
assert not bool(get_row("test", 2)["within_review_capacity"])
assert bool(get_row("test", 3)["within_review_capacity"])

# Policy chọn từ validation (không chọn theo test).
feasible_val = metrics.loc[
    (metrics["cohort"] == "validation")
    & metrics["within_review_capacity"]
].copy()
chosen_threshold = int(
    feasible_val.sort_values("loss_vnd").iloc[0]["threshold"]
)
assert chosen_threshold == 3

# Mức giảm tổn thất nếu T2 có đủ capacity trong mô hình chi phí:
val_delta_vnd = (
    get_row("validation", 3)["loss_vnd"]
    - get_row("validation", 2)["loss_vnd"]
)
assert int(val_delta_vnd) == 12_000_000

# 6 reviews thêm mang lại 3 TP thêm trên validation:
assert (13 - 7, 9 - 6, 5 - 2) == (6, 3, 3)
print(metrics[[
    "cohort", "threshold", "alerts",
    "loss_vnd", "within_review_capacity",
]])
~~~

`chosen_threshold==3` đúng **chỉ trong tập hai ứng viên 2/3, capacity và cost của fixture**. Không được tuyên bố đó là threshold tối ưu toàn cục; các ngưỡng 0, 1, 4, 5, policy theo severity/region, hay năng lực review động có thể tạo kết quả khác. Tất cả giá trị loss mang tính giả định, không phải hiện kim đã tiết kiệm.

## 40. Quy trình rà soát ngưỡng định kỳ và QA checklist

Một cuộc họp hiệu chỉnh ngưỡng hiệu quả cần trả lời:

| Nhóm | Checklist PASS |
| --- | --- |
| **Data** | Quality PASS, full eligible population, không missing-as-zero/duplicate, source snapshot và watermark đã lưu. |
| **Label** | Rubric đúng, known/unknown tách biệt, nhãn độc lập, review coverage đủ, label revisions kiểm soát. |
| **Temporal** | Score tạo trước outcome/feedback, train/validation/test đúng thứ tự, không nhìn trước. |
| **Metrics** | TP/FP/FN/TN theo đơn vị phù hợp, precision/recall/FPR, latency, alert workload, confidence intervals nếu có đủ mẫu. |
| **Costs** | Chi phí review và miss được kiểm chứng, severity tách riêng, chú thích mọi giả định. |
| **Capacity** | Số alert thực, ticket grouping, năng lực on-call, SLA/aging và escalation. |
| **Fairness** | Không tự động xử phạt cá nhân chỉ vì score; kiểm tra tỷ lệ báo sai theo các nhóm được phép phân tích. |
| **Release** | Policy/model/feature version bất biến, owner phê duyệt, shadow/canary, rollback plan. |
| **Monitoring** | Theo dõi shift phân phối score, label coverage, calibration (nếu có), FP flood và FN từ nguồn độc lập. |
| **Decision** | Nêu rõ **giữ ngưỡng, hạ ngưỡng, mở rộng capacity hay sửa data pipeline**, kèm trigger và thời hạn. |

### 40.1. Memo ra quyết định có điều kiện

> “Tại pilot giả định của dịch vụ S, trong **24 cửa sổ validation được audit độc lập**, ngưỡng **score≥3** phát **7 alert**, xác nhận **6 TP**, **1 FP**, bỏ sót **5/11 incidents**, precision **85,71%** và recall **54,55%**. Ngưỡng **≥2** bắt **9/11 incidents**, nhưng phát **13 alert**, vượt năng lực **8 reviews/chu kỳ** hiện tại. Với chi phí giả định **0,5 triệu VND/review** và **5 triệu VND/missed incident**, loss validation là **28,5 triệu** ở ≥3 so với **16,5 triệu** ở ≥2; đây chưa phải lợi ích kinh tế thực vì mức tổn thất và khả năng can thiệp chưa được kiểm chứng. Kỳ test giữ lại của threshold ≥3 chỉ đạt **4 TP, 2 FP, 5 FN, 9 TN**, cho thấy cần thận trọng khi ngoại suy. Đề xuất **giữ ≥3 trong pilot**, không ảnh hưởng các hard safety alerts; chạy **shadow ≥2** và audit độc lập score thấp để tìm FN, đồng thời đánh giá tăng capacity hoặc routing severity trước canary. Chỉ đổi ngưỡng sau khi quality/label maturity, review SLA, chi phí thực và rollback được xác nhận; không dùng riêng phản hồi của những người đã mở alert làm ground truth.”

## 41. Sai lầm thường gặp

1. **Gọi ACK hoặc ticket CLOSED là true positive**, trong khi chưa có kết luận điều tra.
2. **Gán không phản hồi = negative**, biến pending review thành TN/FP sai.
3. **Chỉ review score cao** rồi tính recall như thể score thấp chắc chắn bình thường.
4. **Gộp lỗi pipeline vào incident dịch vụ** mà không có quy tắc target/QA riêng.
5. **Không lưu evidence ID, reviewer, timestamp và version**, không thể tái hiện nhãn.
6. **Nhiều alert của một incident được tính nhiều TP độc lập**, tăng kết quả giả.
7. **JOIN nhiều label revisions vào một candidate** rồi đếm một window nhiều lần.
8. **Chọn revision FINAL cũ dù revision mới đang reopened**, che tranh chấp nhãn.
9. **Không khóa `evaluation_as_of`**, dùng bằng chứng tương lai trong báo cáo quá khứ.
10. **Tối ưu trên test giữ lại**, rồi gọi kết quả sau chỉnh threshold là outside-sample.
11. **Chọn T≥3 chỉ vì precision 85,71%** mà không xem recall 54,55%.
12. **Chọn T≥2 vì recall 81,82%** mà không xem 13 alerts vượt capacity 8.
13. **Tính review cost chỉ trên FP**, bỏ thời gian rà soát TP cũng tốn công.
14. **Coi 5 triệu/FN là đo lường kinh tế thật** khi đó chỉ là giả định fixture.
15. **Gọi score 4/5 là xác suất incident 80%**, chưa calibration.
16. **Gộp mọi loại incident có severity khác nhau** vào một loss 5 triệu nếu cần quyết định an toàn.
17. **Tắt safety guardrail khi detector học máy nhiều FP**, đặt hệ thống vào rủi ro.
18. **Hạ ngưỡng ngay sau một FN** mà không có validation/rollout plan.
19. **Tăng ngưỡng sau một hôm alert flood** nhưng không kiểm tra ingestion/schema.
20. **Dùng dữ liệu ngày chưa đóng làm score**, tạo alert giả và mất niềm tin.
21. **Không ghi thời điểm incident bắt đầu và detected_at riêng**, làm MTTD tốt giả.
22. **Gọi T2 loss thấp hơn 12 triệu là lợi nhuận đã tăng 12 triệu**, chưa đo can thiệp.
23. **Không kiểm tra label agreement**, reviewer lệch nhau nhưng dùng nhãn như tuyệt đối.
24. **Áp ngưỡng đã chọn từ mẫu enriched** cho toàn traffic mà không kiểm tra base rate và workload.
25. **Không giữ nhóm audit độc lập**, bỏ qua sự cố mà detector vốn không thể quan sát.
26. **Đổi ngưỡng mà không có canary/rollback**, không biết khi nào cần khôi phục.

## 42. Bài tập vận dụng

**Bài 1–17** dùng đúng một fixture: validation **24 cửa sổ**, 11 incident/13 nonincident, test **20 cửa sổ**, 9 incident/11 nonincident; score 0–5 và các bảng theo score ở mục 17–18. Hai policy **score ≥2**, **score ≥3**. Chi phí **500.000 VND cho mỗi alert được review**, thêm **5.000.000 VND cho mỗi incident bị bỏ sót**; capacity **8 operational alert reviews trên một chu kỳ giống validation**, audit độc lập có nguồn lực riêng. **Bài 18–20** là tình huống/quy trình độc lập, không cộng số vào fixture. Mọi câu cần ghi rõ **mẫu số, cohort, đơn vị, origin và giới hạn nhãn**.

1. Nêu sự khác nhau giữa candidate, alert, ticket, incident và adjudicated feedback; vì sao ticket CLOSED chưa đủ để gọi TP?
2. Liệt kê năm feedback labels/nhóm trạng thái và giải thích vì sao `PENDING` hoặc `QUALITY_HOLD` không nên ép thành 0.
3. Với validation, kiểm tra tổng số cửa sổ và tổng incident từ bảng từng score.
4. Tính số alert ở validation nếu threshold ≥3; chia thành TP/FP/FN/TN.
5. Tính precision, recall, FPR và FNR ở validation T≥3.
6. Tính số alert và TP/FP/FN/TN ở validation T≥2.
7. Tính precision, recall và FPR ở validation T≥2; so với T≥3.
8. Hạ ngưỡng từ 3 xuống 2 tăng bao nhiêu alert, tăng bao nhiêu TP, giảm bao nhiêu FN? Có đạt capacity 8 không?
9. Tính loss theo chi phí giả định cho T≥3 và T≥2 trên validation.
10. Đặt \(c_R\) chi phí một review, \(c_M\) chi phí một FN. Tìm bất đẳng thức khiến T≥2 có loss thấp hơn T≥3 trên validation, chưa xét capacity.
11. Tính confusion matrix của T≥3 trên test 20 cửa sổ.
12. Tính precision, recall và FPR ở test T≥3; nêu sự khác nhau so validation.
13. Tính confusion matrix của T≥2 trên test, precision và recall.
14. Tính loss của T≥2 và T≥3 trên test; trong hai policy policy nào khả thi dưới capacity 8?
15. Nếu nhóm trực có capacity 8 và audit là luồng độc lập, chọn policy nào cho pilot giữa hai ngưỡng? Nêu ít nhất ba điều kiện để thử hạ ngưỡng.
16. Một issue score được tạo lúc 08:00 ngày sau cửa sổ, nhãn chỉ FINAL sau 7 ngày. Có thể coi ngày chưa có review là negative không? Nêu hai timestamps cần khóa để tránh hindsight.
17. Nếu một incident kéo dài 3 ngày và sinh 9 alert, có được báo là 9 incidents thật không? Thiết kế ít nhất hai cấp metric phù hợp.
18. **Tình huống độc lập:** Data Engineering thấy warehouse chậm 3 giờ, requests được backfill đủ sau đó. Đưa ra QA/adjudication workflow; có nên tự động coi “dip” trước backfill là mất nhu cầu?
19. **Tình huống độc lập:** chỉ 60% alerts có reviewer feedback, không có independent audit score thấp. Có thể tính recall production không? Đề xuất cách lấy dữ liệu thêm và kiểm tra thiên lệch.
20. Viết memo 5–7 câu cho trưởng vận hành: đề xuất ngưỡng pilot, nêu hai kết quả validation/test, capacity, giả định chi phí, kiểm tra FN, version/canary và rollback.

### Tự đối chiếu

1. **Candidate** là cửa sổ đủ điều kiện chấm score; **alert** là quyết định phát khi policy vượt ngưỡng; **ticket** là đơn vị công việc; **incident** là sự kiện thực đã được xác minh; **feedback** là nhận định kèm mức chứng cứ/phiên bản. CLOSED chỉ nghĩa ticket đã đóng, có thể do duplicate hoặc không đủ bằng chứng, không tự là TP.
2. Ví dụ `CONFIRMED_ACTIONABLE` → 1, `VERIFIED_NORMAL` → 0, `EXPECTED_BUSINESS_EVENT` → 0 theo target đã định, `DATA_QUALITY_DEFECT` → HOLD/loại phân tích mục tiêu nếu score không tin cậy, `PENDING_REVIEW`/`INCONCLUSIVE` → NULL, có `REOPENED` revision. Không ép chưa biết thành 0 vì sẽ thiên lệch confusion.
3. Validation có số cửa sổ \(1+2+4+6+4+7=\boxed{24}\); số incident \(1+2+3+3+1+1=\boxed{11}\), nonincident \(24-11=\boxed{13}\).
4. T≥3: alerts \(1+2+4=\boxed{7}\); TP \(1+2+3=\boxed{6}\); FP **1**, FN \(11-6=\boxed{5}\), TN \(13-1=\boxed{12}\). \(6+1+5+12=24\).
5. Precision \(6/7\approx\boxed{85,71\%}\); recall \(6/11\approx\boxed{54,55\%}\); FPR \(1/13\approx\boxed{7,69\%}\); FNR \(5/11\approx\boxed{45,45\%}\).
6. T≥2: alerts \(1+2+4+6=\boxed{13}\); TP \(1+2+3+3=\boxed{9}\); FP \(13-9=\boxed{4}\); FN \(11-9=\boxed{2}\); TN \(13-4=\boxed{9}\). Tổng \(9+4+2+9=24\).
7. T≥2 precision \(9/13\approx\boxed{69,23\%}\), recall \(9/11\approx\boxed{81,82\%}\), FPR \(4/13\approx\boxed{30,77\%}\). So T≥3 precision giảm nhưng recall tăng, review nhiều hơn.
8. Alerts tăng \(13-7=\boxed{6}\), TP tăng \(9-6=\boxed{3}\), FN giảm \(5-2=\boxed{3}\). T≥2 có 13 alerts **vượt capacity 8 thêm 5 lượt**; T≥3 có 7 nên đủ.
9. T≥3 \(7(500000)+5(5000000)=\boxed{28,5\text{ triệu VND}}\); T≥2 \(13(500000)+2(5000000)=\boxed{16,5\text{ triệu VND}}\). Chênh **12 triệu** là loss giả định trên sample, không phải tiền tiết kiệm đã xác minh.
10. \(L(T2)-L(T3)=6c_R-3c_M\); T≥2 tốt hơn khi \(6c_R<3c_M\), tức \(\boxed{c_M>2c_R}\). Với \(c_R=0,5\) triệu thì \(c_M>1\) triệu, nhưng phải giải quyết capacity.
11. T≥3 trên test có alerts **6**, TP \(1+1+2=\boxed{4}\), FP \(\boxed{2}\), FN \(9-4=\boxed{5}\), TN \(11-2=\boxed{9}\), tổng 20.
12. Test T≥3 precision \(4/6=\boxed{66,67\%}\), recall \(4/9=\boxed{44,44\%}\), FPR \(2/11=\boxed{18,18\%}\). Validation T≥3 là **85,71%/54,55%/7,69%**; test thấp hơn về precision/recall trên mẫu nhỏ, chưa đủ kết luận drift.
13. T≥2 test alerts \(\boxed{11}\), TP \(\boxed{7}\), FP \(\boxed{4}\), FN \(\boxed{2}\), TN \(\boxed{7}\). Precision \(7/11\approx\boxed{63,64\%}\), recall \(7/9\approx\boxed{77,78\%}\).
14. Test T≥2 \(11(0,5)+2(5)=\boxed{15,5\text{ triệu}}\); T≥3 \(6(0,5)+5(5)=\boxed{28\text{ triệu}}\). Với capacity 8 thì **chỉ T≥3** trong hai policy khả thi; test không được dùng để chọn rồi lại gọi là untouched.
15. **Chọn T≥3 cho pilot có kiểm soát** vì validation 7≤8 reviews, đồng thời **công bố 5/11 FN**. Để thử T≥2 cần (a) capacity đủ ≥13 reviews/chu kỳ tương tự hoặc routing policy riêng, (b) shadow đo tải và audit score thấp, (c) source/label đủ chất lượng và không leakage, (d) canary + SLA + rollback, (e) giữ hard safety alerts.
16. **Không**, nhãn chưa review là NULL/PENDING. Phải khóa `score_issued_at`/`data_as_of` để biết lúc detector thực sự có thông tin, và `label_recorded_at`/`evaluation_as_of` để biết nhãn nào đã trưởng thành lúc đánh giá; không áp bản sửa sau vào issue cũ.
17. **Không**, 9 alerts có thể chỉ liên quan **một incident**. Cần window-level TP/FP/FN/TN theo cửa sổ và episode-level detection (incident được bắt ít nhất một lần, delay), cộng ticket-level workload/cooldown nếu đo công người; không trộn mẫu số.
18. Trước hết `QUALITY_HOLD`, kiểm tra ingestion watermark/posted_at, source reconciliation, dedup/schema/timezone; sửa backfill và tạo issue mới có timestamp. Adjudicate data-quality defect, không ép false business demand dip thành mất nhu cầu; giữ version và thông báo dashboard impacted.
19. **Không**, thiếu nhãn cho 40% alerts và toàn bộ phần không alert khiến FN chưa biết. Cần sample audit ngẫu nhiên theo score band/cửa sổ, nguồn incident độc lập, outcome maturity, báo coverage theo phân khúc, reviewer blind nếu có thể và dùng weights thích hợp với thiết kế lấy mẫu; không giả định unreviewed=0.
20. Ví dụ: “Trên **24 cửa sổ validation giả định** có 11 incident, ngưỡng **≥3** phát 7 alert, TP6/FP1/FN5/TN12, precision **85,71%**, recall **54,55%**. Ngưỡng **≥2** bắt TP9, FN2 nhưng phát **13 alert**, vượt năng lực **8 reviews** của đội trực. Chi phí giả định 0,5 triệu/review và 5 triệu/missed incident cho loss validation **28,5 triệu** ở ≥3 so với **16,5 triệu** ở ≥2, nhưng chưa là giá trị kinh tế thực. Test giữ lại của ≥3 có TP4/FP2/FN5/TN9, precision **66,67%**, recall **44,44%**, nên phải theo dõi FN và không tô hồng hiệu suất. Đề nghị **giữ ≥3 trong pilot**, shadow ≥2 và audit độc lập các cửa sổ score thấp, đồng thời đánh giá năng lực mở rộng trước hạn. Khi data-quality/labels/SLA/owner được xác nhận, thử canary có version, guardrails và rollback, không thay đổi hard safety rules.”

## Ghi nhớ

**Cảnh báo chỉ hữu ích khi có cơ chế xác minh, phản hồi và học lại ngưỡng theo bằng chứng, không theo cảm giác.** Khóa **đơn vị đánh giá và nhãn incident cần hành động**, tách **candidate/alert/ticket/incident**, kiểm tra **data quality**, và giữ **feedback `PENDING/INCONCLUSIVE` là chưa biết** chứ không biến thành âm. Phải có **audit độc lập cả các cửa sổ không alert** mới biết FN/recall; chỉ dùng nhãn của alert đã review sẽ tạo selection bias. Trên fixture validation 24 cửa sổ/11 incidents, **T≥3** phát **7 alert**, TP6/FP1/FN5/TN12 (precision **85,71%**, recall **54,55%**) và vừa giả định capacity 8; **T≥2** phát **13 alert**, TP9/FP4/FN2/TN9 (precision **69,23%**, recall **81,82%**) nhưng vượt capacity. Với giả định 0,5 triệu VND/review và 5 triệu VND/missed incident, loss validation **28,5 triệu so 16,5 triệu**; test độc lập cho kết quả **T≥3 TP4/FP2/FN5/TN9** và **T≥2 TP7/FP4/FN2/TN7**, không được dùng kết quả test để chọn ngược policy rồi gọi đó là thử nghiệm ngoài mẫu. **Cách làm có căn cứ** là giữ policy khả thi, đo missed incidents và review latency, thu thập nhãn có nguồn/phiên bản theo as-of, chạy **shadow/canary/rollback**, mở rộng capacity hoặc thay routing khi được kiểm chứng, và tuyệt đối không coi score thứ bậc hay nhãn phản hồi sơ bộ là **xác suất chắc chắn, nguyên nhân nhân quả hoặc lý do xử phạt tự động**.

