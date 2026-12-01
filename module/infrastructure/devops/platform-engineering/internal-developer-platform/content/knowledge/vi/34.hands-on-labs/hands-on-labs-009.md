# Đo thời gian hoàn thành, nhu cầu hỗ trợ và phản hồi người dùng thử

> **Chương:** Thực hành  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Mục tiêu module:** Thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Lab này đo trải nghiệm của một golden path từ lúc developer bắt đầu tới khi đạt outcome có thể xác minh, đồng thời đo nhu cầu hỗ trợ và phản hồi để tìm điểm cần cải thiện.

## 1. Bối cảnh và bài toán thực hành

Bạn đang phụ trách một pilot của Internal Developer Platform. Platform đã có service catalog, template tạo repository, self-service API, provisioning workflow và pipeline deploy staging. Một nhóm developer được mời thử journey “Tạo HTTP service và deploy staging lần đầu”.

Sau pilot, platform team báo cáo rằng có nhiều lượt truy cập portal và nhiều repository được tạo. Developer lại phản ánh rằng họ phải hỏi platform team về quyền, không hiểu trạng thái provisioning và mất nhiều thời gian tìm hướng dẫn. Bạn cần trả lời bằng dữ liệu:

- Bao nhiêu người bắt đầu và bao nhiêu người hoàn thành journey?
- Từ lúc bắt đầu đến khi có service staging-ready mất bao lâu?
- Họ thường mắc ở bước nào và chờ điều gì?
- Bao nhiêu journey cần hỗ trợ, hỗ trợ qua kênh nào và vì lý do gì?
- Người dùng đánh giá trải nghiệm ra sao, vì sao họ cho điểm đó?
- Nên cải thiện bước nào trước và làm sao biết thay đổi có hiệu quả?

Lab sử dụng một dataset giả lập để luyện cách thiết kế đo lường và phân tích. Khi áp dụng vào pilot thật, thay dữ liệu giả bằng event, ticket và feedback đã thu thập theo chính sách nội bộ.

## 2. Kết quả cần đạt

Sau lab, bạn có thể:

1. Định nghĩa một developer journey và điểm bắt đầu/kết thúc có thể kiểm chứng.
2. Thiết kế event instrumentation tối thiểu để đo funnel và thời gian.
3. Tính completion rate, time-to-completion, support demand và feedback.
4. Phân tích điểm nghẽn theo step, archetype, experience level và template version.
5. Kết hợp dữ liệu định lượng với phỏng vấn để giải thích nguyên nhân.
6. Đề xuất một cải tiến có hypothesis, metric, guardrail và kế hoạch đánh giá.
7. Viết báo cáo pilot ngắn có insight và hành động ưu tiên.

## 3. Phạm vi journey của lab

Chọn một journey đủ cụ thể để quan sát từ đầu tới cuối:

**“Tạo HTTP service theo golden path và deploy staging thành công lần đầu.”**

Journey bao gồm:

1. Tìm và chọn template HTTP service.
2. Khai báo tên service, owner team và environment.
3. Chạy preflight kiểm tra quyền, quota và policy.
4. Tạo repository và catalog record.
5. Provision runtime, identity và dependency profile cần thiết.
6. Build và deploy lên staging.
7. Xác minh health/readiness và truy cập endpoint.
8. Xem dashboard/runbook và xác nhận bàn giao vận hành cơ bản.

Không coi việc mở portal, tạo repository hoặc nhận HTTP 202 là hoàn thành. Completion chỉ xảy ra khi deployment staging và các postconditions đã được xác minh.

## 4. Định nghĩa start, completion và abandonment

Đo thời gian chỉ có ý nghĩa khi mọi người dùng cùng định nghĩa.

| Mốc | Event | Quy tắc |
|---|---|---|
| Bắt đầu | `journey_started` | Người dùng chủ động bắt đầu journey với intent hợp lệ |
| Preflight | `preflight_completed` | Có kết quả pass/fail và timestamp |
| Provision | `provisioning_completed` | Required resources đạt điều kiện tạo/cấu hình |
| First deploy | `deployment_verified` | Artifact đã deploy vào staging và smoke test đạt |
| Hoàn thành | `journey_completed` | Tất cả postconditions của journey đạt |
| Bỏ dở | `journey_abandoned` | Người dùng chủ động dừng hoặc journey hết hạn theo quy tắc đã định |

### Quy tắc quan trọng

- Một người có thể tạo nhiều journey; mỗi lần có `journey_id` riêng.
- Retry của cùng ý định giữ cùng journey/operation identity.
- Journey chưa hoàn tất tại thời điểm chốt dữ liệu là `in_progress` hoặc `expired`, không tự gán `abandoned` nếu chưa có quy tắc.
- Pause được định nghĩa riêng; không tính thời gian chờ người dùng vào active time nếu đang đo touch time.
- Không xóa journey lỗi khỏi denominator; nếu loại trừ, phải ghi rõ lý do và báo cả số bị loại.

## 5. Chọn bộ metric tối thiểu

Đo ba lớp kết quả: hoàn thành công việc, công sức cần bỏ ra và cảm nhận của developer.

| Nhóm | Metric | Câu hỏi |
|---|---|---|
| Outcome | Journey completion rate | Có bao nhiêu journey đạt outcome? |
| Speed | Time-to-completion | Mất bao lâu từ start tới verified Ready? |
| Effort | Support incidence/contact count | Cần nhờ ai và bao nhiêu lần? |
| Friction | Abandonment by step | Người dùng dừng ở đâu? |
| Quality | First-pass success/rework | Có phải sửa hoặc thử lại? |
| Experience | CSAT/free-text feedback | Người dùng cảm nhận thế nào? |

Không dùng page views, số lần click hoặc số repository tạo được làm metric thành công chính. Các số đó hữu ích để giải thích funnel nhưng không chứng minh developer đã hoàn thành công việc.

## 6. Thiết kế pilot và cohort

Một pilot nhỏ giúp kiểm tra instrumentation và tìm friction trước khi rollout rộng.

### Cohort mẫu

- 10 developer được mời thử trong một tuần.
- Có cả người đã dùng IDP và người mới.
- Cùng một journey và cùng một template version trong dataset minh họa.
- Mỗi người có thể có một journey chính trong bài tập.
- Hỗ trợ được phép qua portal support, chat hoặc ticket; mọi contact cần được ghi nhận.

### Ghi rõ điều kiện thử nghiệm

Ghi template version, portal/API version, environment, service archetype, ngày thử, nhóm kinh nghiệm và điều kiện quota/permission. Nếu platform thay đổi giữa pilot, đánh dấu version hoặc cohort riêng.

### Không suy rộng từ mẫu nhỏ

10 người đủ để thực hành tính toán và phát hiện vấn đề rõ rệt, nhưng không đại diện cho toàn tổ chức. Khi ra quyết định rollout, cần pilot lớn hơn hoặc lặp nhiều cohort và báo độ bất định.

## 7. Event instrumentation: thu thập đúng điểm đo

Event nên được phát từ hệ thống có thể xác minh sự kiện, không chỉ từ frontend click.

### Event tối thiểu

| Event | Producer phù hợp | Thuộc tính cần có |
|---|---|---|
| `journey_started` | Portal/API | journey_id, actor pseudonym, journey_type |
| `step_started` | Orchestrator | journey_id, step_id, timestamp |
| `step_completed` | Orchestrator/provider observer | step_id, result, duration |
| `step_failed` | Orchestrator | step_id, error_category, retryable |
| `support_requested` | Support integration | support_id, channel, category |
| `support_resolved` | Support system | support_id, resolution, duration |
| `deployment_verified` | Deployment/health observer | environment, artifact, verification |
| `journey_completed` | Journey orchestrator | completion_evidence, duration |
| `journey_abandoned` | Journey service/rule engine | last_step, reason if known |
| `feedback_submitted` | Survey/portal | rating, comment reference, submitted_at |

### Event contract

Mỗi event nên có `event_id`, `event_type`, `occurred_at`, `ingested_at`, `journey_id`, `service_id` nếu đã có, `actor_key` dạng giả danh, `team_segment`, `template_version`, `environment`, `step_id`, `result` và `correlation_id`.

Event cần idempotent ingestion. `occurred_at` phản ánh lúc sự kiện xảy ra; `ingested_at` giúp đo độ trễ telemetry. Không dùng thời gian ingest thay thời gian thực hiện journey.

## 8. Đo thời gian: elapsed time và active time

Một journey có thể mất 2 ngày theo lịch nhưng chỉ cần 45 phút thao tác. Hai số trả lời hai câu hỏi khác nhau.

- **Elapsed time:** từ `journey_started` tới `journey_completed`; bao gồm cả queue, approval và chờ provider.
- **Active time:** tổng thời gian người dùng hoặc hệ thống thực sự thực hiện step, theo định nghĩa instrumentation.
- **Wait time:** thời gian chờ approval, queue, provider, quota hoặc người khác.
- **Rework time:** thời gian lặp lại bước do lỗi hoặc thiếu thông tin.
- **Support wait:** thời gian từ khi yêu cầu hỗ trợ tới khi được phản hồi/giải quyết.

Báo elapsed time là metric chính của time-to-value. Dùng active/wait/rework để giải thích tại sao journey chậm. Không trừ thời gian chờ khỏi metric chính nếu mục tiêu là đo trải nghiệm thực tế từ góc nhìn developer.

## 9. Đo nhu cầu hỗ trợ

Một ticket không phải lúc nào cũng tương đương một lần hỗ trợ. Một ticket có thể có nhiều lần trao đổi; một câu hỏi chat có thể không tạo ticket.

### Định nghĩa support contact

Một contact là một yêu cầu trợ giúp riêng có liên quan tới journey, được gắn một `support_id` hoặc một record đã deduplicate. Ghi:
- Journey/service liên quan.
- Kênh: portal, chat, ticket, office hours.
- Category: permission, template, provisioning, pipeline, policy, docs, runtime.
- Mức độ/blocking.
- Thời điểm mở, phản hồi đầu tiên và giải quyết.
- Team xử lý và resolution code.

### Hai metric khác nhau

- Support incidence: tỷ lệ journey có ít nhất một support contact.
- Support contacts per journey: tổng contact chia cho số journey trong cohort.

Báo thêm contact theo category và blocking status. Không dùng số ticket đơn thuần nếu quy trình ticketing giữa các team không nhất quán.

## 10. Thu thập phản hồi người dùng thử

Kết hợp câu hỏi định lượng ngắn với câu hỏi mở để hiểu vì sao người dùng gặp khó.

### Survey ngay sau journey

Dùng thang điểm 1–5:
- Tôi biết bước tiếp theo cần làm.
- Trạng thái và thông báo của platform dễ hiểu.
- Tôi có thể hoàn thành công việc mà không cần nhờ người khác.
- Tôi tin rằng service đã sẵn sàng cho staging.
- Nhìn chung, trải nghiệm này hữu ích.

Câu hỏi mở:
- Bước nào mất thời gian hoặc khó hiểu nhất?
- Bạn đã phải nhờ ai hỗ trợ và vì sao?
- Có điều gì khiến bạn không tin trạng thái hiển thị?
- Nếu chỉ sửa một điều, bạn muốn sửa điều gì?

### Survey cho người bỏ dở

Không chỉ hỏi người hoàn thành. Với người abandon, hỏi họ dừng ở đâu, lý do chính, có chuyển sang workaround không và có muốn tiếp tục khi vấn đề được xử lý không.

### Không dẫn dắt câu trả lời

Tránh hỏi “Bạn có thấy portal mới nhanh và tiện không?”. Hỏi trung lập về hành vi và sự kiện cụ thể để không ép người dùng khen sản phẩm.

## 11. Dataset thực hành

Bảng dưới đây là dữ liệu giả lập của 10 lượt thử. `elapsed_min` của journey chưa hoàn thành là thời gian quan sát tới lúc người dùng dừng/chốt pilot, không phải time-to-completion.

| ID | Kết quả | Elapsed (phút) | Support contacts | Rating (1–5) | Bước cuối/điểm vướng | Nhóm hỗ trợ |
|---|---|---:|---:|---:|---|---|
| D01 | Completed | 42 | 0 | 5 | Ready | — |
| D02 | Completed | 55 | 1 | 4 | Deploy | Pipeline |
| D03 | Completed | 38 | 0 | 5 | Ready | — |
| D04 | Completed | 95 | 2 | 3 | Provision | Permission |
| D05 | Abandoned | 120 | 3 | 2 | Provision | Quota |
| D06 | Completed | 64 | 1 | 4 | Deploy | Runtime |
| D07 | Completed | 48 | 0 | 4 | Ready | — |
| D08 | Abandoned | 90 | 2 | 2 | Approval | Approval |
| D09 | Completed | 72 | 1 | 3 | Verify | Docs |
| D10 | Completed | 50 | 0 | 5 | Ready | — |

### Giả định cho bài tập

- Có 10 journey bắt đầu và mỗi ID đại diện một journey.
- 8 journey hoàn thành; 2 journey abandon theo quy tắc pilot.
- Support contacts đã deduplicate theo yêu cầu trợ giúp riêng.
- Rating là câu hỏi CSAT tổng thể sau phiên thử; người bỏ dở cũng được mời trả lời.
- Dữ liệu không có missing value để người học tập trung vào cách tính. Trong pilot thật, phải xử lý missing/unknown riêng.

## 12. Tính completion rate và time-to-completion

### Completion rate

\[
\text{Completion rate} =
\frac{\text{Completed journeys}}{\text{Started journeys}}\times 100\%
\]

Với dataset:

\[
\frac{8}{10}\times 100\%=80\%
\]

Hai trong mười journey không đạt outcome. Hãy giữ cả hai trong denominator vì họ đã bắt đầu journey và việc bỏ dở là một phần trải nghiệm.

### Time-to-completion

Chỉ dùng các journey completed:

- Thời gian: 42, 55, 38, 95, 64, 48, 72, 50 phút.
- Sắp xếp: 38, 42, 48, 50, 55, 64, 72, 95.
- Median: \((50+55)/2=52.5\) phút.
- Mean: \(464/8=58\) phút.
- Min/max: 38/95 phút.

Báo median là số chính vì ít bị kéo bởi journey 95 phút. Mean vẫn hữu ích để thấy tổng effort và so sánh khi phân phối ổn định. Luôn báo số journey hoàn thành đi kèm; không được lặng lẽ bỏ các journey abandon rồi gọi median là trải nghiệm của toàn cohort.

### Censoring

Hai journey abandon có 120 và 90 phút quan sát nhưng không có completion time. Không đưa chúng vào median completed time. Báo riêng abandonment và thời điểm cuối quan sát; với phân tích thống kê nâng cao, có thể dùng survival analysis để xử lý dữ liệu censored.

## 13. Tính nhu cầu hỗ trợ

Tổng support contacts:

\[
0+1+0+2+3+1+0+2+1+0=10
\]

Có 6/10 journey phát sinh ít nhất một contact.

- **Support incidence:** \(6/10=60\%\).
- **Contacts per started journey:** \(10/10=1.0\).
- **Contacts trên journey completed:** \(5/8=0.625\), vì D02, D04, D06 và D09 là bốn journey completed có tổng cộng năm contact.
- **Contacts trên journey abandoned:** \(5/2=2.5\), vì D05 và D08 có tổng cộng năm contact.

### Cách đọc

Hai journey abandon có trung bình 2.5 contact, cao hơn nhóm completed. Đây là tín hiệu đáng điều tra: người dùng có thể phải hỏi nhiều lần mà vẫn không vượt qua được blocker. Dataset nhỏ không chứng minh support gây abandonment; có thể journey khó hơn khiến cả support và abandonment cùng tăng.

### Phân loại support

Trong ví dụ, các nhóm gồm pipeline, permission, quota, runtime, approval và docs. Khi thu dữ liệu thật, chuẩn hóa category và cho phép `other/unknown`; đừng ép support agent chọn category sai chỉ để lấp đủ trường.

## 14. Phân tích feedback

Tổng rating là 37 điểm trên 10 phản hồi:

\[
\text{Mean CSAT} = 37/10 = 3.7 \text{ trên 5}
\]

Nhóm completed có điểm trung bình \(33/8=4.125\). Nhóm abandoned có \(4/2=2.0\).

### Không dừng ở điểm trung bình

Đọc comment theo chủ đề:
- Clarity: người dùng có biết bước tiếp theo không?
- Trust: trạng thái hiển thị có đáng tin không?
- Effort: có phải nhập lại hoặc chuyển nhiều công cụ không?
- Support: có nhận được trợ giúp đúng lúc không?
- Outcome: service có thực sự deploy và sử dụng được không?

### Feedback không đại diện cho tất cả người dùng

Báo số người được mời, số phản hồi và response rate. Người có trải nghiệm rất tốt hoặc rất xấu thường dễ phản hồi hơn. Không diễn giải điểm trung bình như ý kiến của toàn bộ developer nếu tỷ lệ trả lời thấp.

## 15. Phân tích funnel và abandonment theo bước

Funnel minh họa cho journey:

| Bước | Số journey tới bước | Conversion từ bước trước |
|---|---:|---:|
| Started | 10 | — |
| Preflight passed | 9 | 90% |
| Repository scaffolded | 9 | 100% |
| Provisioning ready | 7 | 77.8% |
| First deploy verified | 8 | 114.3%* |
| Operational handoff | 8 | 100% |

\* Ví dụ funnel trên cố ý cho thấy một vấn đề định nghĩa: first deploy verified nhiều hơn provisioning-ready vì một journey được ghi nhận ở provisioning bằng event thiếu/đến muộn. Không nên chấp nhận funnel không đơn điệu mà không điều tra event loss, event ordering hoặc cohort logic.

### Cách làm đúng

- Dùng cùng cohort và cùng journey identity xuyên suốt.
- Xác định step bắt buộc và step tùy chọn.
- Đếm distinct journey ID đã đạt step, không đếm event rows.
- Xác định event time window và late-arriving events.
- Kiểm tra thứ tự step theo timestamp/source version.
- Nếu một bước có thể chạy song song, dùng dependency graph thay cho giả định tuyến tính.

Với dataset 10 người, `last_step` cho biết D05 dừng ở Provision và D08 dừng ở Approval. Đây là hai điểm cần xem log và phỏng vấn trước khi kết luận.

## 16. Phân đoạn kết quả để tìm nhóm gặp khó

Tỷ lệ toàn cohort có thể che khác biệt theo experience level, archetype, team, environment hoặc template version.

### Segment nên thu thập

- Developer mới với IDP và developer đã dùng thường xuyên.
- Service archetype: HTTP API, worker, batch job, data pipeline.
- Template/profile version.
- Team/domain và environment.
- First-time journey so với repeat journey.
- Có/không có quyền sẵn, quota sẵn và approval cần thiết.

### Ví dụ câu hỏi phân đoạn

- Người mới có time-to-first-value dài hơn người đã quen không?
- Template version nào có first-pass success cao hơn?
- Journey cần production approval có support wait dài hơn không?
- Một team có nhiều abandon do quyền/quota vì onboarding thiếu bước?
- Journey có dependency database có nhiều rework hơn stateless service không?

Không phân đoạn quá nhỏ khi mẫu ít. Nếu một segment chỉ có một hoặc hai người, mô tả case cụ thể thay vì so sánh tỷ lệ như kết luận chắc chắn.

## 17. SQL mẫu để tính metric

Ví dụ dưới đây dùng cú pháp PostgreSQL. Dữ liệu được đưa vào CTE để có thể chạy trong SQL editor; khi dùng thật, thay CTE bằng bảng đã chuẩn hóa.

~~~sql
WITH trials (
  participant_id, outcome, elapsed_min,
  support_contacts, rating, last_step
) AS (
  VALUES
    ('D01', 'completed', 42, 0, 5, 'ready'),
    ('D02', 'completed', 55, 1, 4, 'deploy'),
    ('D03', 'completed', 38, 0, 5, 'ready'),
    ('D04', 'completed', 95, 2, 3, 'provision'),
    ('D05', 'abandoned', 120, 3, 2, 'provision'),
    ('D06', 'completed', 64, 1, 4, 'deploy'),
    ('D07', 'completed', 48, 0, 4, 'ready'),
    ('D08', 'abandoned', 90, 2, 2, 'approval'),
    ('D09', 'completed', 72, 1, 3, 'verify'),
    ('D10', 'completed', 50, 0, 5, 'ready')
)
SELECT
  COUNT(*) AS started,
  COUNT(*) FILTER (WHERE outcome = 'completed') AS completed,
  ROUND(
    100.0 * COUNT(*) FILTER (WHERE outcome = 'completed')
    / NULLIF(COUNT(*), 0), 1
  ) AS completion_rate_pct,
  ROUND(AVG(elapsed_min) FILTER (WHERE outcome = 'completed'), 1)
    AS mean_completion_min,
  percentile_cont(0.5) WITHIN GROUP (ORDER BY elapsed_min)
    FILTER (WHERE outcome = 'completed') AS median_completion_min,
  SUM(support_contacts) AS total_support_contacts,
  COUNT(*) FILTER (WHERE support_contacts > 0) AS journeys_with_support,
  ROUND(AVG(rating::numeric), 2) AS mean_rating
FROM trials;
~~~

### Kết quả cần đối chiếu

| Output | Kết quả |
|---|---:|
| started | 10 |
| completed | 8 |
| completion_rate_pct | 80.0 |
| mean_completion_min | 58.0 |
| median_completion_min | 52.5 |
| total_support_contacts | 10 |
| journeys_with_support | 6 |
| mean_rating | 3.70 |

Nếu kết quả khác, kiểm tra filter outcome, NULL handling, duplicate journey và việc tính thời gian cho người abandon.

## 18. Phân tích support theo category và journey outcome

Với bảng support đã chuẩn hóa, nhóm contact theo category để biết platform cần cải thiện capability nào.

~~~sql
SELECT
  category,
  COUNT(*) AS contacts,
  COUNT(DISTINCT journey_id) AS affected_journeys,
  COUNT(*) FILTER (WHERE blocking) AS blocking_contacts,
  percentile_cont(0.5) WITHIN GROUP (
    ORDER BY resolved_at - opened_at
  ) AS median_resolution_time
FROM support_contacts
WHERE opened_at >= :pilot_start
  AND opened_at < :pilot_end
GROUP BY category
ORDER BY contacts DESC;
~~~

### Cần diễn giải cùng denominator

Một category có nhiều contact có thể chỉ vì nó được dùng trong nhiều journey. Hãy báo:
- Contact count.
- Distinct journeys affected.
- Contacts per journey ở nhóm liên quan.
- Blocking contacts.
- Resolution time.
- Tỷ lệ journey hoàn thành sau khi nhận hỗ trợ.

Không so sánh category nếu một nhóm ghi chat contact còn nhóm kia chỉ ghi ticket. Chuẩn hóa định nghĩa và coverage trước khi xếp hạng.

## 19. Phỏng vấn ngắn để tìm nguyên nhân

Sau khi xem số liệu, phỏng vấn có mục tiêu 4–6 người: một số người hoàn thành nhanh, người cần nhiều hỗ trợ và người abandon. Với mẫu nhỏ, chọn case tương phản để tìm giả thuyết.

### Kịch bản 15–20 phút

1. “Hãy kể lại lần thử gần nhất từ lúc bắt đầu.”
2. “Bạn mong đợi điều gì ở bước này?”
3. “Điều gì xảy ra trên màn hình/hệ thống?”
4. “Bạn đã làm gì tiếp theo hoặc tìm trợ giúp ở đâu?”
5. “Bạn có workaround nào không?”
6. “Điều gì khiến bạn tin hoặc không tin trạng thái?”
7. “Nếu sửa một điều, thay đổi nào giúp bạn hoàn thành dễ hơn?”

### Phỏng vấn không phải bài kiểm tra người dùng

Không gợi ý đáp án, không đổ lỗi vì họ không hiểu thuật ngữ. Quan sát cách họ tìm kiếm, đọc thông báo, chọn template và phản ứng với lỗi. Ghi quote đã ẩn danh và phân biệt quote với diễn giải của người nghiên cứu.

## 20. Kết hợp định lượng và định tính

Metrics cho biết điều gì đang xảy ra; phỏng vấn, ticket và event timeline giúp giải thích tại sao.

| Quan sát định lượng | Bằng chứng cần tìm thêm |
|---|---|
| Time-to-completion cao | Wait time, step latency, approval/provider dependency |
| Support incidence cao | Ticket category, chat context, repeated question |
| Abandonment ở Provision | Quota, permission, provider error, status clarity |
| Rating thấp dù hoàn thành | Rework, workaround, trust, handoff effort |
| First-pass success thấp | Validation gaps, template defaults, retries |
| Người mới gặp khó hơn | Discoverability, terminology, onboarding, docs |

### Triangulation

Chỉ coi một nguyên nhân là giả thuyết mạnh khi nhiều nguồn độc lập hỗ trợ: event cho thấy step bị chậm, ticket cho thấy category tương ứng và phỏng vấn mô tả cùng friction. Nếu nguồn mâu thuẫn, ghi nhận uncertainty và thu thập thêm dữ liệu.

## 21. Chọn bottleneck cần cải thiện

Không chọn cải tiến chỉ vì một team yêu cầu hoặc một metric đang thấp. Kết hợp mức độ ảnh hưởng, tần suất, khả năng giải quyết và rủi ro.

### Ma trận ưu tiên

| Tiêu chí | Câu hỏi | Điểm gợi ý |
|---|---|---|
| Impact | Blocker có ngăn developer đạt outcome không? | 1–5 |
| Frequency | Bao nhiêu journey/team gặp? | 1–5 |
| Effort | Có thể giảm bao nhiêu thời gian/toil? | 1–5 |
| Confidence | Có nhiều nguồn evidence hỗ trợ? | 1–5 |
| Risk | Thay đổi có nguy cơ làm yếu guardrail? | 1–5, điểm cao là rủi ro cao |

Có thể dùng score sơ bộ:

\[
\text{Priority score} =
\frac{Impact \times Frequency \times Effort \times Confidence}{Risk}
\]

Đây là công cụ thảo luận, không phải công thức khách quan. Ghi rõ giả định và không dùng điểm số thay cho review kỹ thuật/security.

### Áp dụng vào dataset

D05 dừng ở Provision do quota và có ba support contacts; D04 gặp permission ở Provision; D08 dừng ở Approval. Đây là tín hiệu có thể ưu tiên preflight quyền/quota và làm rõ approval status. Trước khi kết luận, kiểm tra event/ticket và hỏi người dùng để xác định đây là một bottleneck chung hay ba nguyên nhân khác nhau.

## 22. Viết hypothesis cho một cải tiến cụ thể

Hypothesis cần nối thay đổi với hành vi và outcome có thể đo.

### Ví dụ hypothesis

“Với developer lần đầu tạo HTTP service, nếu portal chạy preflight quyền/quota trước khi tạo repository và hiển thị owner/next action cho approval, thì tỷ lệ journey hoàn thành tăng và support contact về permission/quota giảm, vì người dùng biết blocker trước khi bắt đầu provisioning.”

### Metric cho hypothesis

- **Primary:** journey completion rate.
- **Secondary:** time-to-first-deploy, support incidence, support contacts per journey, abandonment ở Provision/Approval, CSAT.
- **Guardrails:** policy violation, unauthorized action, false Ready, duplicate resource, production approval bypass và provider error rate.

### Tiêu chí thành công

Định nghĩa trước ngưỡng cải thiện có ý nghĩa cho pilot và thời gian quan sát. Ví dụ, đặt mục tiêu directional là completion tăng ít nhất 10 điểm phần trăm và support incidence giảm ít nhất 15% tương đối, đồng thời không tăng policy/security incidents. Đây là ngưỡng minh họa; team phải chọn theo baseline, sample size và risk appetite.

## 23. Thiết kế experiment hoặc pilot tiếp theo

Một thử nghiệm hữu ích cần có cohort, baseline, change, duration, primary metric và guardrails.

### Thiết kế gợi ý

- Cohort: developer lần đầu tạo HTTP service staging.
- Control: journey hiện tại.
- Variant: preflight quyền/quota, approval owner và status/next action rõ.
- Phân bổ: ngẫu nhiên nếu có đủ mẫu và không ảnh hưởng vận hành; nếu không, dùng rollout theo nhóm tương đồng hoặc before/after có ghi nhận khác biệt.
- Thời gian: đủ để bao phủ nhiều ngày làm việc và các bước có approval/provider wait.
- Primary metric: verified journey completion rate.
- Secondary: median time-to-ready, support incidence, abandonment by step, CSAT.
- Guardrails: policy compliance, unauthorized access, false Ready, duplicate resources, production incident.

### Kiểm soát biến nhiễu

Giữ template/API version ổn định trong cohort nếu có thể. Ghi thay đổi provider capacity, quota, team staffing, holiday và incident trong thời gian thử. Nếu có thay đổi lớn giữa hai cohort, báo cáo như limitation thay vì quy toàn bộ khác biệt cho UI.

### Không rollout chỉ dựa trên một metric

Completion có thể tăng vì người dùng bỏ qua bước kiểm tra; time có thể giảm vì hệ thống đánh dấu Ready sớm. Chỉ chấp nhận cải tiến khi primary metric tốt lên và guardrails vẫn đạt.

## 24. Theo dõi experiment theo tuần

Review dữ liệu trong khi thử nghiệm để phát hiện lỗi instrumentation và rủi ro sớm. Tránh thay đổi hypothesis liên tục sau khi đã thấy kết quả.

### Nhịp review

- Hằng ngày: kiểm tra event loss, operation stuck, support blocker và guardrail incidents.
- Hằng tuần: xem funnel, time-to-ready, support categories, feedback và segment.
- Cuối pilot: khóa dataset, ghi exclusions, phân tích cohort và quyết định tiếp tục/sửa/dừng.

### Khi nào dừng sớm

Dừng hoặc pause variant nếu xuất hiện unauthorized access, policy bypass, false Ready nghiêm trọng, duplicate resource hoặc impact production. Việc dừng phải được ghi lại; không xóa kết quả khỏi báo cáo.

## 25. Privacy và data minimization

Đo trải nghiệm không cần thu thập nội dung source code, secret, token hoặc toàn bộ hội thoại hỗ trợ.

### Nguyên tắc dữ liệu

- Dùng actor pseudonym thay user email/name trong analytics.
- Chỉ lưu team segment nếu cần phân tích và được phép.
- Không ghi secret, request body nhạy cảm hoặc provider credentials.
- Nội dung feedback tự do có thể chứa thông tin cá nhân; phân quyền, redact và đặt retention.
- Chỉ liên kết ticket với journey bằng ID/reference được phép.
- Thông báo mục đích đo lường và tuân theo chính sách nội bộ.
- Giới hạn truy cập raw events; dashboard chỉ hiển thị dữ liệu tổng hợp khi phù hợp.
- Xóa hoặc aggregate dữ liệu khi hết retention period.

### Tránh giám sát cá nhân

Mục tiêu là cải thiện journey và platform, không xếp hạng năng suất từng developer. Báo cáo nên tập trung vào cohort, step và friction. Nếu cần phân tích case cụ thể để hỗ trợ, giới hạn người xem và thời gian lưu theo policy.

## 26. Mẫu báo cáo kết quả pilot

Báo cáo nên ngắn, có denominator và phân biệt fact với interpretation.

### Pilot summary

| Trường | Giá trị mẫu |
|---|---|
| Journey | Create HTTP service → first staging deploy |
| Cohort | 10 developer thử nghiệm |
| Window | 1 tuần |
| Started | 10 |
| Completed | 8 |
| Completion rate | 80% |
| Median completion time | 52.5 phút (n=8 completed) |
| Mean completion time | 58 phút (n=8 completed) |
| Support incidence | 60% (6/10 journeys) |
| Support contacts | 10 (1.0/journey started) |
| Mean CSAT | 3.7/5 (n=10 responses) |
| Abandoned | 2/10 |
| Top observed blockers | Provision quota/permission; approval clarity |

### Cấu trúc báo cáo

1. **Decision question:** cần quyết định điều gì?
2. **Scope/cohort:** ai thử, journey nào, version nào, thời gian nào?
3. **Definitions:** start, completion, abandonment, support contact.
4. **Results:** funnel, completion, time, support và feedback kèm denominator.
5. **Findings:** evidence định lượng và quote/observation đã ẩn danh.
6. **Limitations:** sample size, missing events, selection bias, version changes.
7. **Recommendation:** cải tiến nào, owner nào, metric/guardrail nào?
8. **Next review:** ngày/cohort tiếp theo và điều kiện rollout.

### Tách fact và interpretation

Fact: “2/10 journey abandon; một ở Provision do quota, một ở Approval.”  
Interpretation: “Preflight và approval visibility có thể giảm abandonment.”  
Action: “Thử preflight quota và hiển thị reviewer/next action trong cohort tiếp theo.”

Không trình bày interpretation như nguyên nhân đã được chứng minh.

## 27. Bài tập thực hành cho người học

Dùng dataset và định nghĩa ở các phần trước, tự hoàn thành các nhiệm vụ:

1. Tính completion rate và số journey abandon.
2. Tính median/mean time-to-completion chỉ trên completed journeys.
3. Tính support incidence, contacts per started journey và support rate theo outcome.
4. Tính mean CSAT chung, completed và abandoned.
5. Xác định hai điểm vướng cần điều tra trước.
6. Nêu ít nhất ba rủi ro về chất lượng dữ liệu trong funnel minh họa.
7. Viết một hypothesis có primary metric và hai guardrails.
8. Đề xuất cohort/experiment tiếp theo.
9. Viết một đoạn kết luận 5–7 câu, phân biệt fact, interpretation và action.

### Câu hỏi suy nghĩ

- Nếu completion rate tăng nhưng support incidence cũng tăng, bạn sẽ điều tra gì?
- Nếu median time giảm nhưng abandoned tăng, có thể xảy ra điều gì?
- Nếu chỉ người hoàn thành trả lời survey, điểm CSAT có thiên lệch thế nào?
- Nếu ticketing không ghi nhận chat hỗ trợ, support demand bị đánh giá sai ra sao?
- Nếu provider có incident trong tuần pilot, bạn xử lý so sánh cohort thế nào?

## 28. Kết quả tham khảo và cách diễn giải

### Kết quả định lượng

- Completion: 8/10 = 80%.
- Abandonment: 2/10 = 20%.
- Completed time: median 52.5 phút, mean 58 phút, n=8.
- Support incidence: 6/10 = 60%.
- Total support contacts: 10; trung bình 1.0 contact trên mỗi journey bắt đầu.
- Support contacts trên completed journeys: 5/8 = 0.625.
- Support contacts trên abandoned journeys: 5/2 = 2.5.
- CSAT trung bình: 3.7/5; completed 4.125, abandoned 2.0.

### Diễn giải hợp lý

Journey có completion rate 80%, nhưng 60% journey cần ít nhất một contact hỗ trợ. Hai journey abandon tập trung ở Provision và Approval, đồng thời có support demand cao. Điều này gợi ý nên kiểm tra preflight quota/permission và visibility của approval. Người hoàn thành có rating trung bình cao hơn người abandon, nhưng mẫu nhỏ và feedback tự chọn nên không thể kết luận quan hệ nhân quả.

### Những điều chưa thể kết luận

- Chưa chứng minh preflight sẽ tăng completion.
- Chưa chứng minh support gây ra abandonment.
- Chưa đủ mẫu để khẳng định trải nghiệm của toàn tổ chức.
- Chưa thể so sánh team/template version vì dataset chưa có segment.
- Funnel có conversion lớn hơn 100% ở một bước, cần sửa instrumentation trước khi dùng để ra quyết định.

## 29. Sai lầm thường gặp khi đo pilot

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Đếm page view thay completion | Báo adoption cao giả tạo | Định nghĩa verified outcome |
| Chỉ hỏi người hoàn thành | Bỏ qua người gặp friction nặng | Survey abandon |
| Dùng mean duy nhất | Outlier che trải nghiệm điển hình | Báo median, mean và distribution |
| Loại journey lỗi khỏi denominator | Completion bị thổi phồng | Giữ eligible starts, ghi exclusions |
| Gộp elapsed với active time | Không biết chậm do thao tác hay chờ | Tách touch/wait/rework |
| Đếm ticket thiếu chat | Support demand thấp giả | Chuẩn hóa contact across channels |
| Không deduplicate support | Support demand cao giả | Stable support ID |
| So sánh cohort khác version | Gán nhầm tác động | Ghi version và confounders |
| Suy nguyên nhân từ tương quan | Đưa ra cải tiến sai | Triangulate logs/tickets/interviews |
| Mẫu nhỏ nhưng kết luận rộng | Overclaim | Báo n, uncertainty và lặp cohort |
| Không đo guardrails | Tăng tốc bằng cách giảm an toàn | Policy/security/reliability counter-metrics |
| Không có owner cho action | Insight không thành cải tiến | Gán owner, deadline và review |

## 30. Checklist nghiệm thu và bàn giao lab

### Trước pilot

- [ ] Journey có job statement, archetype và outcome rõ.
- [ ] Start/completion/abandonment/pause có định nghĩa.
- [ ] Cohort, template/API version và time window được ghi.
- [ ] Metric có công thức, denominator và nguồn dữ liệu.
- [ ] Event schema có journey ID, event ID, timestamp và step.
- [ ] Event được phát từ nguồn có thể xác minh.
- [ ] Support contact được deduplicate và phân loại.
- [ ] Survey có câu hỏi trung lập cho cả completed và abandoned.
- [ ] Privacy, access và retention được review.

### Sau pilot

- [ ] Completion và abandonment được tính trên đúng cohort.
- [ ] Time-to-completion chỉ tính journey hoàn thành; censored cases báo riêng.
- [ ] Median/mean và sample size được công bố.
- [ ] Support incidence và contacts per journey được tách.
- [ ] CSAT có response count và response rate.
- [ ] Funnel được kiểm tra event loss, duplicate và ordering.
- [ ] Segment nhỏ được diễn giải thận trọng.
- [ ] Định lượng được đối chiếu với ticket/interview.
- [ ] Fact, interpretation và hypothesis được phân biệt.
- [ ] Có ít nhất một cải tiến với owner, primary metric và guardrails.
- [ ] Có kế hoạch pilot tiếp theo và điều kiện rollout/stop.

### Kết luận

Lab này giúp đo IDP như một sản phẩm dựa trên công việc developer hoàn thành: từ ý định tạo service tới first staging deploy đã được xác minh. Ba nhóm dữ liệu cần được đọc cùng nhau là **thời gian hoàn thành**, **nhu cầu hỗ trợ** và **phản hồi người dùng thử**. Completion rate cho biết outcome đạt tới đâu; elapsed/active/wait time chỉ ra công sức và điểm chờ; support contacts và feedback giúp tìm friction mà event đơn thuần không giải thích được.

Dữ liệu pilot không tự động nói nguyên nhân. Hãy kết hợp event timeline, ticket, quan sát và phỏng vấn; báo denominator, sample size, limitation và guardrails. Chọn một bottleneck có evidence, thử một thay đổi có hypothesis, đo lại trên cohort phù hợp và chỉ mở rộng khi completion/time-to-value cải thiện mà security, policy và reliability vẫn được giữ vững.



