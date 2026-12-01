# Thu nhận phản hồi từ người trực để cải tiến quy tắc

Người trực là người nhìn thấy cảnh báo trong bối cảnh sự cố thật: họ biết page có đến đúng lúc không, thông tin có đủ để hành động không, cảnh báo có bị lặp không và có tín hiệu quan trọng nào bị bỏ sót. Những quan sát này là dữ liệu đầu vào quan trọng để cải tiến alert rule. Nếu chỉ dựa vào số lần firing hoặc dashboard, đội có thể giảm số page nhưng vô tình làm chậm phát hiện sự cố; hoặc tăng độ nhạy mà khiến người trực bị quá tải.

Trong `DEVOPS_ALERTING_STRATEGY`, phản hồi từ người trực cần được chuyển thành thay đổi có bằng chứng đối với tín hiệu, ngưỡng, thời gian duy trì, grouping, inhibition, routing hoặc runbook. Bài học này trình bày cách thu nhận phản hồi trong và sau incident, phân loại vấn đề, kiểm tra bằng dữ liệu, tạo thay đổi nhỏ có thể kiểm chứng và theo dõi tác động sau triển khai.

## 1. Vì sao cần vòng phản hồi từ người trực?

Một alert rule được viết từ giả định về metric và hành vi bình thường. Khi đi vào production, nó gặp traffic thật, lịch deploy, sự cố dependency, thay đổi kiến trúc và cách đội trực thực sự xử lý. Người trực có thể phát hiện những vấn đề mà tác giả rule chưa dự đoán:

- Page xảy ra khi traffic rất thấp và không cần hành động.
- Tín hiệu quan trọng chỉ xuất hiện trong một vùng hoặc một route nhưng bị tổng hợp che khuất.
- `for` quá dài khiến cảnh báo đến sau khi người dùng đã chịu tác động đáng kể.
- Nhiều alert cùng một nguyên nhân tạo nhiều page riêng.
- Alert được định tuyến tới đội không sở hữu dịch vụ hoặc người đang không trực.
- Nội dung thiếu dashboard, runbook, phạm vi ảnh hưởng hoặc hành động đầu tiên.
- Alert resolved quá sớm dù SLI chưa ổn định, hoặc firing lại liên tục quanh ngưỡng.
- Incident được phát hiện qua khách hàng hoặc hỗ trợ nhưng không có alert tương ứng.

Vòng phản hồi giúp biến các trường hợp đó thành cải tiến có hệ thống. Mục tiêu không phải làm cho mọi page biến mất; mục tiêu là tăng tỷ lệ cảnh báo dẫn tới hành động đúng, giảm nhiễu và vẫn phát hiện đủ sớm các sự cố ảnh hưởng người dùng.

## 2. Thu nhận phản hồi ở nhiều thời điểm

Không nên chờ tới buổi post-incident review mới hỏi người trực. Ký ức về timeline, thông báo và hành động sẽ kém chính xác theo thời gian. Hãy thu nhận phản hồi ở các thời điểm phù hợp:

| Thời điểm | Câu hỏi cần trả lời | Cách ghi nhận |
|---|---|---|
| Khi acknowledge page | Cảnh báo có đúng dịch vụ, mức độ và owner không? | Ghi nhận sai route, thiếu ngữ cảnh hoặc nghi ngờ false positive |
| Trong lúc triage | Điều gì giúp hoặc cản trở việc xác minh tác động? | Ghi lại dashboard, query, runbook và tín hiệu còn thiếu |
| Sau mitigation | Alert có phản ánh đúng lúc tác động bắt đầu giảm không? | So sánh timeline alert với SLI và hành động |
| Khi resolved | Điều kiện phục hồi có đáng tin cậy không? Có firing lại không? | Ghi nhận flapping, resolved sớm hoặc notification trễ |
| Sau incident | Rule, routing, grouping hoặc runbook cần thay đổi gì? | Tạo action item có owner và cách kiểm chứng |
| Trong review định kỳ | Có mẫu lặp lại qua nhiều incident hoặc ca trực không? | Phân tích xu hướng và ưu tiên cải tiến |

Phản hồi trong lúc incident nên ngắn và không làm gián đoạn việc khôi phục. Có thể dùng các nhãn nhanh như `wrong-owner`, `no-action`, `late-page`, `missing-context`, `duplicate-page` hoặc `missed-signal`, sau đó bổ sung bằng chứng trong review.

## 3. Phân biệt vấn đề của rule với vấn đề của đường truyền

Không phải mọi phản hồi tiêu cực đều cần sửa PromQL. Hãy xác định lớp phát sinh vấn đề trước khi thay đổi:

| Lớp | Dấu hiệu | Hướng cải tiến |
|---|---|---|
| Instrumentation/SLI | Metric thiếu, sai đơn vị, label không chuẩn hoặc không phản ánh luồng người dùng | Sửa nguồn telemetry và định nghĩa SLI |
| Query/threshold | Ngưỡng quá nhạy, bỏ sót tác động hoặc mẫu số không phù hợp | Sửa PromQL, recording rule hoặc ngưỡng |
| Timing | Page quá sớm vì dao động hoặc quá muộn do `for`/cửa sổ đo | Điều chỉnh range window, evaluation interval hoặc `for` |
| Grouping/dedup | Một incident tạo nhiều notification hoặc nhiều sự cố bị gom chung | Sửa alert labels và `group_by` |
| Inhibition/silence | Cảnh báo cần thiết bị chặn hoặc cảnh báo phụ gây nhiễu | Thu hẹp matcher và kiểm tra vòng đời silence/inhibition |
| Routing/on-call | Sai team, lịch trực hoặc escalation | Sửa route tree, owner metadata và paging policy |
| Nội dung/runbook | Người nhận không hiểu tác động hoặc không biết bước đầu tiên | Sửa annotations, template, dashboard và runbook |
| Receiver/delivery | Webhook lỗi, notification đến trễ hoặc acknowledgement không được ghi nhận | Sửa integration, retry và quan sát đường truyền |

Ví dụ: người trực báo “page đến trễ” không đủ để kết luận `for` quá dài. Độ trễ có thể nằm ở scrape, rule evaluation, Alertmanager `group_wait`, webhook retry, paging provider hoặc thiết bị. Hãy dùng timestamp ở từng bước để tìm đúng lớp cần sửa.

## 4. Dùng một bản ghi phản hồi có cấu trúc nhưng ngắn

Phản hồi cần đủ thông tin để người khác tái hiện và đánh giá. Một bản ghi cho mỗi alert/incident có thể gồm:

- Incident ID và alert fingerprint/name.
- Service, environment, region và owner nhận cảnh báo.
- Thời điểm alert bắt đầu firing, notification được gửi, page được acknowledge và triage bắt đầu.
- SLI/SLO, burn rate, traffic và tác động người dùng tại thời điểm đó.
- Kết quả phân loại: actionable, false positive, late, missed, duplicate, wrong route hoặc insufficient context.
- Hành động thực tế đã làm và lý do alert có/không giúp hành động.
- Thay đổi đề xuất, người chịu trách nhiệm và cách xác minh.

Ví dụ mẫu ghi nhận:

```text
Incident: INC-2048
Alert: CheckoutHighErrorRate
Scope: checkout / production / ap-southeast-1
Feedback: PAGE_TOO_SENSITIVE_AT_LOW_TRAFFIC
Evidence:
  - Alert fired at 10:02:00 ICT
  - Traffic was 0.08 req/s
  - One failed synthetic transaction; customer impact limited
  - On-call verified recovery; no mitigation action required
Actual action: Investigated dashboard, then monitored
Suggested change: Add a traffic-aware condition and retain a separate synthetic check
Owner: Payments team
Validation: Replay low-traffic and real-incident windows; check missed detections
```

Đây là ví dụ minh họa. Không cần bắt người trực điền mọi trường trong lúc xử lý khẩn cấp. Có thể tự động đính kèm timeline, labels và dashboard link; người trực chỉ cần chọn loại phản hồi và ghi thêm điều hệ thống không thể suy ra.

## 5. Phân loại phản hồi theo kết quả vận hành

Một taxonomy thống nhất giúp tổng hợp qua nhiều đội:

| Loại phản hồi | Ý nghĩa | Câu hỏi tiếp theo |
|---|---|---|
| Actionable | Alert dẫn tới hành động cần thiết | Có thể làm nội dung hoặc route rõ hơn không? |
| False positive | Điều kiện firing nhưng không có tác động/hành động theo tiêu chí đã thống nhất | Metric, volume guard, ngưỡng hoặc thời gian duy trì có sai không? |
| No-action page | Page được nhận nhưng không có hành động khẩn cấp cần thực hiện | Đây có phải warning/ticket hoặc chỉ cần dashboard? |
| Late detection | Page đến sau khi tác động đã bắt đầu đáng kể | Độ trễ nằm ở metric, query, `for` hay notification delivery? |
| Missed detection | Sự cố được phát hiện từ nguồn khác mà alert không firing đúng lúc | Thiếu SLI, thiếu chiều phạm vi hay ngưỡng quá lỏng? |
| Duplicate/noisy | Nhiều page cùng một nguyên nhân hoặc firing/resolved liên tục | Cần grouping, dedup, inhibition hoặc hysteresis? |
| Wrong route | Người nhận không phải owner hoặc không có quyền hành động | Metadata team, route matcher hay lịch trực sai? |
| Insufficient context | Người trực phải tự tìm service, scope, tác động hoặc runbook | Cần bổ sung annotation/template/dashboard link? |
| Delivery failure | Alertmanager đã gửi nhưng receiver không giao nhận/acknowledge được | Webhook, retry, provider hay acknowledgement path lỗi? |

Đừng gộp `false positive` và `no-action page` thành một loại duy nhất. Một page có thể đúng về mặt tín hiệu nhưng không có hành động khẩn cấp; nguyên nhân có thể là severity mapping, ownership hoặc runbook chứ không phải query sai.

## 6. Đánh giá phản hồi bằng bằng chứng

Phản hồi của người trực là tín hiệu quan trọng nhưng cần được đối chiếu với dữ liệu. Với mỗi đề xuất thay đổi, hãy thu thập:

1. Timeline alert, notification, acknowledgement, triage, mitigation và resolution.
2. Metric thô và recording rule trong khoảng trước, trong và sau incident.
3. Traffic, số lỗi tuyệt đối, tỷ lệ lỗi, latency và synthetic checks.
4. SLI/SLO cùng error budget burn rate ở các cửa sổ liên quan.
5. Các alert khác có cùng fingerprint, service, region hoặc dependency.
6. Trạng thái route, receiver, silence và inhibition tại thời điểm đó.
7. Các incident tương tự trước đây và các near miss có thể bị bỏ sót.

Nếu người trực nói page quá nhạy vì một request lỗi, hãy xác nhận traffic thực tế và tác động của request đó. Nếu họ nói page đến muộn, hãy tách thời gian scrape, evaluation, `for`, `group_wait` và delivery. Nếu họ nói cảnh báo thiếu ngữ cảnh, xem nội dung đã gửi trên thiết bị thực tế chứ không chỉ xem YAML annotation.

Không điều chỉnh ngưỡng chỉ dựa trên một sự kiện đơn lẻ khi chưa biết đó là trường hợp đặc biệt hay mẫu lặp lại. Tuy nhiên, một near miss có hậu quả nghiêm trọng vẫn có thể đủ để tạo hành động khẩn cấp nếu rủi ro đã rõ.

## 7. Chuyển phản hồi thành giả thuyết có thể kiểm chứng

Mỗi thay đổi nên bắt đầu bằng một giả thuyết cụ thể:

```text
Quan sát: Page firing khi traffic dưới 0,1 request/giây và không có tác động người dùng đáng kể.
Giả thuyết: Tỷ lệ lỗi trên mẫu số rất nhỏ tạo page nhiễu.
Thay đổi: Thêm volume guard cho alert tỷ lệ lỗi; giữ synthetic check riêng cho luồng thanh toán.
Kết quả mong đợi: Giảm page do mẫu nhỏ nhưng vẫn phát hiện lỗi giao dịch thiết yếu.
Kiểm chứng: Replay các cửa sổ traffic thấp, sự cố thật và synthetic failure.
```

Một giả thuyết tốt nêu được:

- Bằng chứng hiện tại và giới hạn của bằng chứng.
- Nguyên nhân có khả năng nhất.
- Phần cấu hình hoặc telemetry sẽ thay đổi.
- Kết quả mong đợi đối với người trực và người dùng.
- Tình huống có thể bị ảnh hưởng ngoài dự kiến.
- Cách đo để xác nhận hoặc bác bỏ giả thuyết.

Tránh mô tả thay đổi chung chung như “tăng ngưỡng để giảm alert”. Hãy nói rõ ngưỡng nào, vì sao, trong phạm vi nào và điều kiện bảo vệ nào giữ khả năng phát hiện sự cố thật.

## 8. Ví dụ: giảm page nhiễu mà không bỏ sót luồng quan trọng

Giả sử rule ban đầu page khi tỷ lệ lỗi checkout vượt 2%:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum(rate(http_requests_total{service="checkout", outcome="error"}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.02
        for: 1m
        labels:
          severity: page
          team: payments
```

Người trực phản hồi rằng tỷ lệ có thể tăng mạnh khi chỉ có một vài request. Sau khi kiểm tra traffic, đội xác nhận cần volume guard cho alert tổng hợp và một synthetic check độc lập cho thanh toán.

Rule minh họa sau điều chỉnh:

```yaml
      - alert: CheckoutErrorRatioHigh
        expr: |
          (
            sum(rate(http_requests_total{service="checkout", outcome="error"}[5m]))
            /
            clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 1)
          ) > 0.02
          and
          sum(rate(http_requests_total{service="checkout"}[5m])) > 1
        for: 5m
        labels:
          severity: page
          team: payments
```

Ngưỡng 1 request/giây và `for: 5m` chỉ là giá trị minh họa; cần hiệu chỉnh bằng dữ liệu lịch sử và yêu cầu SLO. `clamp_min` tránh chia cho 0 nhưng không thay thế volume guard. Synthetic check phải có alert riêng và không bị volume guard của request thực che khuất.

Trước khi triển khai, replay ít nhất ba nhóm dữ liệu: traffic thấp bình thường, incident thật có tác động và synthetic transaction thất bại. Nếu page giả giảm nhưng synthetic failure hoặc incident thật bị phát hiện chậm hơn, thay đổi chưa đạt mục tiêu.

## 9. Ví dụ: sửa page đến muộn

Người trực báo rằng page chỉ tới sau khi checkout đã lỗi nhiều phút. Không nên ngay lập tức bỏ `for`. Hãy dựng timeline:

| Bước | Timestamp minh họa | Độ trễ |
|---|---|---:|
| SLI bắt đầu vượt ngưỡng | 10:00:00 | — |
| Scrape nhìn thấy mẫu đầu tiên | 10:00:15 | 15 giây |
| Rule chuyển firing sau `for` | 10:04:30 | 4 phút 30 giây |
| Alertmanager gửi notification | 10:05:00 | 30 giây |
| Paging provider nhận page | 10:05:08 | 8 giây |
| On-call acknowledge | 10:06:20 | 1 phút 12 giây |

Timeline cho thấy phần lớn độ trễ nằm ở `for` và một phần ở scrape/evaluation; notification delivery tương đối nhanh. Nếu SLO yêu cầu phản ứng sớm hơn, đội có thể xem xét giảm `for`, dùng cửa sổ ngắn hơn hoặc tạo fast-burn alert riêng. Nhưng cần replay dữ liệu bình thường để bảo đảm không tạo page do dao động ngắn.

Hãy ghi rõ response target là acknowledgement hay mitigation. Nếu page đến lúc 10:05 và acknowledge lúc 10:06 nhưng mitigation tới 10:20, vấn đề có thể nằm ở runbook, quyền truy cập hoặc dependency chứ không phải độ trễ notification.

## 10. Ví dụ: sửa cảnh báo đúng nhưng sai người nhận

Một page `DatabaseConnectionSaturation` được gửi tới đội ứng dụng, trong khi hành động cần thiết là điều chỉnh connection pool ở lớp platform database. Người trực phản hồi “alert sai” nhưng query và ngưỡng có thể hoàn toàn đúng.

Hãy kiểm tra:

- Label `team` do instrumentation hay rule gán có đúng owner không?
- Route matcher có ưu tiên route tổng quát trước route cụ thể không?
- `continue` có khiến một alert được gửi tới nhiều receiver ngoài ý muốn không?
- Lịch trực của đội database có đang hoạt động và có secondary không?
- Runbook có nêu rõ khi nào cần gọi đội dependency không?

Thay đổi có thể là sửa metadata owner hoặc route tree, không phải thay biểu thức PromQL. Sau khi sửa, gửi alert thử nghiệm qua đúng receiver và xác nhận người trực nhận được page.

## 11. Đo hiệu quả cải tiến bằng nhiều chỉ số

Không dùng số lượng page làm thước đo duy nhất. Một chính sách có thể giảm page bằng cách làm cảnh báo quá lỏng. Hãy theo dõi đồng thời chất lượng phát hiện và trải nghiệm người trực:

| Chỉ số | Câu hỏi | Cách diễn giải |
|---|---|---|
| Actionable page rate | Page có dẫn tới hành động cần thiết không? | Tăng thường tốt nếu missed incident không tăng |
| No-action page rate | Bao nhiêu page không cần hành động khẩn cấp? | Giảm là tốt nếu vẫn giữ độ nhạy cần thiết |
| Missed detection count | Incident nào không có alert phù hợp hoặc phát hiện quá muộn? | Phải phân tích nguyên nhân, không chỉ đếm |
| Time to acknowledge | Người trực xác nhận nhanh đến đâu? | Đánh giá khả năng tiếp nhận page |
| Time to mitigate | Tác động được giảm thiểu nhanh đến đâu? | Kết hợp chất lượng alert với runbook và quyền hành động |
| Duplicate notification rate | Một incident tạo bao nhiêu thông báo lặp? | Xem grouping, label identity và retry |
| Wrong-route rate | Page có tới đúng owner không? | Đánh giá metadata, route và lịch trực |
| SLO/error-budget impact | Thay đổi có làm giảm tác động người dùng không? | Chỉ số kết quả quan trọng nhất về độ tin cậy |
| Feedback closure time | Mất bao lâu từ phản hồi tới thay đổi đã xác minh? | Đánh giá tốc độ học hỏi của quy trình |

Phân tích theo service, region, urgency và loại alert. Tránh label metric có cardinality cao như incident ID hoặc người trực cụ thể; các định danh chi tiết nên nằm trong log, incident database hoặc báo cáo phân tích.

## 12. Ưu tiên phản hồi và quản lý backlog cải tiến

Không phải mọi đề xuất đều cần triển khai ngay. Có thể ưu tiên theo:

1. **Rủi ro bỏ sót:** phản hồi cho thấy sự cố nghiêm trọng không được phát hiện hoặc page đến quá muộn.
2. **Tác động tới người trực:** page sai owner, lặp nhiều hoặc thiếu thông tin làm chậm triage.
3. **Tần suất:** vấn đề lặp lại qua nhiều incident hoặc nhiều ca trực.
4. **Khả năng sửa:** thay đổi nhỏ, có thể kiểm thử và rollback an toàn.
5. **Phạm vi ảnh hưởng:** rule dùng chung cho nhiều service cần đánh giá rộng hơn rule riêng một service.

Mỗi action item nên có owner, mức ưu tiên, hạn hoàn thành, rule/service liên quan và tiêu chí xác nhận. Không để phản hồi chỉ nằm trong biên bản họp hoặc chat mà không có nơi theo dõi.

## 13. Quy trình thay đổi alert rule từ phản hồi

Một vòng cải tiến có thể thực hiện theo trình tự:

1. **Ghi nhận:** liên kết phản hồi với incident, alert fingerprint và timeline.
2. **Phân loại:** xác định vấn đề nằm ở telemetry, query, timing, grouping, inhibition, routing, content hay receiver.
3. **Thu thập bằng chứng:** xem metric, SLO, traffic, notification và hành động thực tế.
4. **Đề xuất giả thuyết:** mô tả thay đổi và kết quả mong đợi.
5. **Kiểm tra lịch sử:** replay dữ liệu bình thường, incident thật và near miss.
6. **Kiểm thử rule:** dùng `promtool check rules` và `promtool test rules` khi phù hợp; kiểm tra label đầu ra và trạng thái pending/firing/resolved.
7. **Kiểm thử đường truyền:** xác nhận Alertmanager route, receiver, grouping, notification content và acknowledgement.
8. **Triển khai có kiểm soát:** review thay đổi, giới hạn phạm vi nếu có thể và giữ phương án rollback.
9. **Quan sát sau triển khai:** theo dõi actionable page, missed detection, SLO impact và phản hồi người trực.
10. **Đóng phản hồi:** thông báo kết quả cho người đã nêu vấn đề và cập nhật runbook/tài liệu liên quan.

Một thay đổi chỉ được xem là hoàn tất khi đã kiểm chứng kết quả mong đợi, không phải khi code hoặc rule được merge.

## 14. Replay dữ liệu để tránh sửa theo một incident duy nhất

Trước khi thay ngưỡng hoặc `for`, hãy chạy biểu thức mới trên dữ liệu lịch sử nếu hệ thống lưu đủ metric. Chọn các khoảng:

- Ngày bình thường có traffic thấp và cao.
- Giai đoạn deploy hoặc batch job thường gây dao động.
- Incident thật có tác động người dùng.
- Near miss hoặc sự cố được phát hiện từ hỗ trợ khách hàng.
- Khoảng thời gian metric bị thiếu hoặc scrape lỗi.

So sánh rule cũ và mới:

| Kết quả | Rule cũ | Rule mới | Câu hỏi |
|---|---|---|---|
| Số page trong giờ bình thường | Baseline | Dự kiến giảm hoặc giữ ổn định | Có giảm nhiễu không? |
| Thời điểm phát hiện incident thật | Baseline | Không được muộn hơn giới hạn chấp nhận | Có làm giảm độ nhạy không? |
| Page do traffic thấp | Có thể nhiều | Dự kiến ít hơn | Có synthetic guard bảo vệ luồng quan trọng không? |
| Alert khi telemetry mất | Baseline | Phải giữ hoặc cải thiện | Có phân biệt không dữ liệu với khỏe mạnh không? |

Replay metric không thể tái tạo hoàn toàn delivery, routing hoặc phản ứng của người trực. Vì vậy, kết hợp rule test với staging end-to-end và review sau triển khai.

## 15. Tổ chức post-incident review không đổ lỗi

Người trực cần có thể nói rằng một page không hữu ích hoặc một rule bỏ sót sự cố mà không sợ bị quy trách nhiệm. Mục tiêu review là tìm điều kiện hệ thống khiến hành vi đó hợp lý tại thời điểm xảy ra.

Trong review:

- Tập trung vào dữ liệu, timeline, quyết định và ràng buộc thực tế.
- Hỏi thông tin nào người trực có tại thời điểm đó, không dùng kiến thức có sau sự cố để đánh giá ngược.
- Phân biệt lỗi cá nhân với thiếu sót của telemetry, tài liệu, quyền truy cập hoặc quy trình.
- Ghi nhận cả điều đã hoạt động tốt để giữ lại.
- Chỉ định owner cho cải tiến mà không biến review thành danh sách việc không có ưu tiên.

Phản hồi có thể mâu thuẫn giữa các ca trực. Một người thấy page quá nhạy trong giờ thấp điểm; người khác cần page ngay cho cùng luồng ít traffic. Hãy đối chiếu mục tiêu nghiệp vụ và dữ liệu, có thể cần hai tín hiệu riêng: error ratio có volume guard và synthetic transaction không phụ thuộc traffic thật.

## 16. Duy trì vòng phản hồi định kỳ

Để phản hồi không bị quên, tổ chức một nhịp review phù hợp với quy mô đội:

- **Sau incident nghiêm trọng:** review sớm các alert đã phát, alert bị thiếu, route và hành động.
- **Hàng tuần hoặc mỗi sprint:** xem các feedback/action item mới, page không hành động và ticket quá hạn.
- **Hàng tháng:** phân tích xu hướng theo service, team, region và loại alert; ưu tiên thay đổi dùng chung.
- **Sau thay đổi lớn:** kiểm tra lại rule liên quan khi deploy kiến trúc, đổi SLO, thêm region hoặc thay paging provider.

Không cần họp dài cho mọi alert. Một dashboard feedback và backlog có owner thường đủ để phát hiện mẫu lặp; chỉ tổ chức review sâu khi rủi ro hoặc phạm vi thay đổi đáng kể.

## 17. Những lỗi thường gặp

- **Chỉ hỏi “page có hữu ích không?”:** câu trả lời thiếu bằng chứng. Hỏi cụ thể tác động, hành động, thời gian và thông tin còn thiếu.
- **Sửa query cho mọi phản hồi:** lỗi có thể nằm ở route, receiver, runbook hoặc lịch trực.
- **Giảm số page làm mục tiêu duy nhất:** có thể tăng missed detection và SLO impact.
- **Hạ severity vì incident được xử lý nhanh:** page đúng lúc có thể chính là lý do xử lý nhanh.
- **Bỏ qua near miss:** chỉ review incident đã có alert sẽ không tìm được các tín hiệu bị thiếu.
- **Không ghi timestamp:** khó tách độ trễ phát hiện khỏi độ trễ delivery và acknowledgement.
- **Không kiểm tra lịch sử:** rule mới có thể giảm nhiễu ở một trường hợp nhưng bỏ sót incident khác.
- **Không có owner cho action item:** phản hồi được ghi nhận nhưng không tạo thay đổi.
- **Không đóng vòng phản hồi:** người trực không biết góp ý đã được xử lý hay vì sao không thay đổi.
- **Review theo cá nhân:** làm giảm sự cởi mở và khiến dữ liệu phản hồi kém tin cậy.

## 18. Danh sách kiểm tra trước khi đóng một feedback item

Với mỗi phản hồi từ người trực, hãy xác nhận:

- Phản hồi được liên kết với incident, alert fingerprint và timeline chưa?
- Loại vấn đề đã được phân biệt giữa query, timing, routing, grouping, content và receiver chưa?
- Tác động người dùng, SLI/SLO, traffic và hành động thực tế đã được kiểm tra chưa?
- Có giả thuyết cụ thể và kết quả mong đợi không?
- Rule cũ/mới đã được so sánh trên dữ liệu bình thường, incident và near miss chưa?
- Có kiểm thử firing, resolved, missing data, routing và notification không?
- Thay đổi có owner, reviewer, phương án rollback và chỉ số theo dõi không?
- Sau triển khai, actionable page và missed detection có được theo dõi không?
- Người gửi phản hồi đã nhận được kết quả và lý do quyết định chưa?

Thu nhận phản hồi từ người trực giúp alerting strategy học từ hoạt động thực tế. Khi phản hồi được ghi nhận kịp thời, phân loại đúng lớp vấn đề, đối chiếu với SLI/SLO và chuyển thành giả thuyết có thể kiểm thử, đội có thể cải tiến rule mà vẫn bảo vệ khả năng phát hiện sự cố. Vòng phản hồi chỉ thực sự hoàn tất khi thay đổi được đo lường sau triển khai và người trực biết kết quả góp ý của họ.
