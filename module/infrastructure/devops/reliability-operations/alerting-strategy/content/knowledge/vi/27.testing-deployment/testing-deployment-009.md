# Đánh giá cảnh báo bằng dữ liệu sự cố đã biết

Một cảnh báo có thể vượt qua kiểm tra cú pháp, chạy đúng trong Prometheus và gửi được notification, nhưng vẫn thất bại trong tình huống vận hành thật. Nó có thể bỏ sót sự cố đã từng xảy ra, chỉ firing sau khi người dùng đã chịu ảnh hưởng quá lâu, hoặc page liên tục trong những giai đoạn hệ thống hoạt động bình thường. Đánh giá cảnh báo bằng dữ liệu sự cố đã biết giúp kiểm tra những điểm này trước khi đưa rule vào production hoặc sau khi thay đổi ngưỡng.

Với `DEVOPS_ALERTING_STRATEGY`, mục tiêu là xác định một cảnh báo có phát hiện đúng vấn đề, đúng thời điểm, tới đúng đội và dẫn tới hành động hữu ích hay không. Dữ liệu sự cố đã biết cung cấp bằng chứng về các lần dịch vụ từng suy giảm; dữ liệu vận hành bình thường giúp đo mức nhiễu. Cần kết hợp cả hai, giữ nguyên mốc thời gian và ngữ cảnh, rồi đánh giá ở cấp sự cố thay vì chỉ đếm số lần một biểu thức vượt ngưỡng.

## 1. Vì sao cần đánh giá bằng sự cố lịch sử?

Kiểm thử bằng một vài chuỗi metric tự tạo rất hữu ích để xác nhận cú pháp, trạng thái `pending`/`firing`, nhãn và thời gian `for`. Tuy nhiên, dữ liệu tổng hợp thường đơn giản hơn thực tế. Nó ít thể hiện các yếu tố như:

- Lưu lượng tăng theo giờ, theo ngày hoặc theo chiến dịch.
- Triệu chứng xuất hiện trước, trong hoặc sau thời điểm sự cố được khai báo.
- Nhiều dịch vụ cùng suy giảm vì một dependency chung.
- Metric bị thiếu, scrape chậm, cardinality thay đổi hoặc telemetry không đầy đủ.
- Sự cố ngắn, sự cố kéo dài, lỗi chỉ ảnh hưởng một vùng hoặc một nhóm người dùng.
- Các lần deploy, bảo trì và batch hợp lệ tạo tín hiệu giống bất thường.
- Cảnh báo phát hiện đúng nhưng gửi quá nhiều page hoặc tới sai đội.

Lịch sử sự cố cho biết hệ thống đã từng gặp những tình huống nào và lúc nào người vận hành xác nhận chúng. Khi replay các tình huống đó, có thể trả lời:

1. Rule có phát hiện được những sự cố mà nó được thiết kế để phát hiện không?
2. Cảnh báo có firing đủ sớm để đội trực còn thời gian giảm thiểu tác động không?
3. Những lần firing không gắn với sự cố có thật sự cần hành động không?
4. Một sự cố có tạo ra quá nhiều alert hoặc notification trùng lặp không?
5. Cảnh báo có đủ thông tin để xác định owner, phạm vi và runbook không?

Đánh giá lịch sử không chứng minh rule sẽ phát hiện mọi sự cố trong tương lai. Nó cho biết rule hoạt động thế nào trên tập tình huống đã quan sát, với chất lượng dữ liệu và nhãn sự cố hiện có. Kết quả cần được kết hợp với kiểm thử tổng hợp, staging và theo dõi sau triển khai.

## 2. Xây dựng tập dữ liệu sự cố đáng tin cậy

### Thu thập nguồn dữ liệu

Nguồn phù hợp có thể gồm:

- Hồ sơ incident trong hệ thống quản lý sự cố: mã sự cố, severity, service owner, trạng thái và timeline.
- Postmortem hoặc báo cáo sau sự cố: triệu chứng, nguyên nhân, tác động, thời điểm phát hiện và giảm thiểu.
- Lịch sử alert từ Prometheus, Alertmanager hoặc nền tảng paging: alertname, labels, trạng thái, thời điểm firing/resolved và receiver.
- Metric lịch sử từ Prometheus, remote write hoặc kho time-series: error rate, latency, traffic, saturation, queue age và các tín hiệu liên quan.
- Log, trace, deploy event, thay đổi cấu hình và sự kiện bảo trì: bằng chứng để xác định điều gì đã xảy ra.
- Lịch trực và lịch sử acknowledgement: ai đã nhận, thời gian xác nhận và các lần escalation.

Không mặc định một nguồn duy nhất là sự thật đầy đủ. Ticket có thể được tạo muộn hơn thời điểm ảnh hưởng; alert có thể được resolve trước khi người dùng hết lỗi; postmortem có thể ghi thời gian ước lượng. Cần giữ lại nguồn và mức tin cậy của từng mốc.

### Mô tả một sự cố bằng các mốc riêng biệt

Một incident record nên phân biệt ít nhất các thời điểm sau:

| Trường | Ý nghĩa |
| --- | --- |
| `impact_start_at` | Thời điểm ảnh hưởng tới người dùng hoặc SLO bắt đầu, đã xác nhận hoặc ước tính |
| `first_symptom_at` | Thời điểm triệu chứng kỹ thuật đầu tiên có bằng chứng |
| `detected_at` | Thời điểm con người hoặc hệ thống lần đầu phát hiện sự cố trong thực tế |
| `declared_at` | Thời điểm incident được khai báo trong công cụ quản lý |
| `mitigated_at` | Thời điểm biện pháp giảm thiểu làm tác động giảm đáng kể |
| `resolved_at` | Thời điểm ảnh hưởng kết thúc theo tiêu chí đã thống nhất |

Không dùng `declared_at` làm thời điểm bắt đầu sự cố nếu incident được khai báo sau khi người dùng đã bị ảnh hưởng. Khi đánh giá độ trễ phát hiện, mốc phù hợp thường là `impact_start_at` hoặc `first_symptom_at`, tùy mục tiêu SLI và chất lượng bằng chứng. Ghi rõ mốc nào được chọn để tránh so sánh các rule theo cách khác nhau.

Ví dụ một record tối thiểu:

```yaml
incident_id: INC-2026-041
service: checkout
environment: production
region: ap-southeast-1
severity: SEV2
impact_start_at: "2026-04-18T09:12:00Z"
first_symptom_at: "2026-04-18T09:10:30Z"
detected_at: "2026-04-18T09:16:00Z"
declared_at: "2026-04-18T09:20:00Z"
mitigated_at: "2026-04-18T09:38:00Z"
resolved_at: "2026-04-18T09:51:00Z"
symptoms:
  - elevated_5xx
  - payment_timeout
root_cause: database_connection_exhaustion
evidence_confidence: confirmed
```

Đây là dữ liệu minh họa, không phải incident thật. Timestamp dùng UTC và ISO 8601 để tránh nhập nhằng múi giờ. Nếu thời điểm chỉ ước lượng, hãy lưu khoảng thời gian hoặc cờ `estimated`; không tạo độ chính xác giả bằng cách tự gán một giây cụ thể.

### Gắn nhãn mức tin cậy

Không phải incident nào cũng có timeline hoàn chỉnh. Nên phân loại:

- **Confirmed:** thời điểm và triệu chứng được hỗ trợ bởi metric, log, trace hoặc postmortem đã xác nhận.
- **Probable:** có bằng chứng gián tiếp nhưng một vài mốc chưa chắc chắn.
- **Unknown / incomplete:** thiếu dữ liệu hoặc nhiều nguồn mâu thuẫn.

Dùng tập `confirmed` để tính metric chính. Có thể chạy thêm phân tích nhạy cảm với `probable` để xem kết quả thay đổi ra sao. Không tự động coi record thiếu mốc là negative; nó có thể là một sự cố bị bỏ sót trong hệ thống quản lý incident.

## 3. Chuẩn hóa dữ liệu trước khi replay

Trước khi so sánh alert với incident, chuẩn hóa:

- **Thời gian:** chuyển về UTC, ghi rõ nguồn timestamp và độ chính xác.
- **Service:** ánh xạ tên cũ, tên mới và service alias về một định danh thống nhất.
- **Environment:** tách production, staging, development và môi trường thử nghiệm.
- **Region/cluster:** dùng cùng mã vùng, cluster và dependency giữa incident, metric và alert.
- **Severity:** ghi nhận severity ban đầu và các lần thay đổi, không chỉ lưu mức cuối cùng.
- **Triệu chứng:** dùng taxonomy nhất quán như elevated error rate, latency, saturation, queue backlog hoặc dependency unavailable.
- **Nguyên nhân:** tách nguyên nhân gốc khỏi triệu chứng. Một alert có thể phát hiện triệu chứng dù không xác định được root cause.

Ví dụ, incident ghi `checkout-api`, metric ghi `service="checkout"`, còn alert dùng `app="payments-gateway"`. Cần có bảng ánh xạ được kiểm duyệt trước khi tính độ phủ. Không nên ghép theo tên chuỗi gần giống hoặc suy đoán dựa trên nội dung tự do mà không ghi lại quy tắc.

### Định nghĩa phạm vi ghép nối

Một alert được xem là liên quan đến incident khi các điều kiện đã định nghĩa cùng khớp, ví dụ:

1. Cùng service hoặc nằm trong quan hệ dependency được ghi nhận.
2. Cùng environment và region, trừ trường hợp incident ảnh hưởng đa vùng.
3. Alertname hoặc symptom thuộc nhóm có khả năng phát hiện vấn đề đó.
4. Thời điểm firing nằm trong cửa sổ incident, hoặc nằm trong cửa sổ cảnh báo sớm được chấp nhận.
5. Severity và route phù hợp với mức hành động mong muốn.

Không ghép mọi alert xảy ra trong cùng ngày với một incident. Cửa sổ quá rộng sẽ làm precision cao giả tạo vì bất kỳ page nào cũng có thể được gắn với một sự cố đang diễn ra. Cửa sổ quá hẹp lại bỏ qua cảnh báo sớm hợp lệ hoặc độ trễ khai báo. Ghi rõ tiêu chí ghép và chạy phân tích độ nhạy với một vài cửa sổ hợp lý.

## 4. Tạo tập thời gian có incident và không có incident

Để đánh giá cả khả năng phát hiện và mức nhiễu, cần có hai loại khoảng thời gian:

- **Positive windows:** khoảng thời gian có incident đã xác nhận, gồm thời điểm trước ảnh hưởng nếu mục tiêu là đánh giá cảnh báo sớm, khoảng ảnh hưởng và giai đoạn phục hồi.
- **Negative/control windows:** các khoảng vận hành bình thường hoặc sự kiện hợp lệ không được coi là incident, như traffic peak theo lịch, batch, deploy thành công và bảo trì đã lên kế hoạch.

Negative windows cần được chọn cẩn thận. Nếu chỉ lấy những ngày yên tĩnh, rule sẽ có vẻ rất chính xác nhưng có thể page liên tục vào giờ cao điểm. Nên chọn các khoảng tương đồng về service, traffic, giờ trong ngày và loại hoạt động. Một số cửa sổ có thể chưa được điều tra đầy đủ; đánh dấu `unreviewed` thay vì coi là negative chắc chắn.

### Lấy mẫu control windows

Có thể chọn:

- Các ngày trước và sau incident mà dịch vụ được xác nhận hoạt động bình thường.
- Các giờ cao điểm không có incident.
- Các đợt batch hoặc chiến dịch hợp lệ.
- Các lần deploy có metric biến động nhưng không gây tác động người dùng.
- Các giai đoạn bảo trì có alert được silence theo chính sách.

Đối với từng control window, lưu lý do chọn và bằng chứng xác nhận. Nếu lấy mẫu ngẫu nhiên từ toàn bộ lịch sử, giữ tỷ lệ thời gian bình thường và thời gian sự cố đủ đại diện; nếu tập quá lớn, lấy mẫu phân tầng theo service, region, traffic và khung giờ.

## 5. Replay cảnh báo bằng dữ liệu lịch sử

Có nhiều mức replay. Chọn mức phù hợp với câu hỏi cần trả lời.

### Mức 1: kiểm tra rule với chuỗi dữ liệu có kiểm soát

`promtool test rules` cho phép kiểm tra alert rule bằng các chuỗi sample có timestamp xác định. Đây là cách phù hợp để xác nhận:

- Biểu thức PromQL trả về kết quả đúng ở các tình huống đã định nghĩa.
- `for` chuyển alert từ pending sang firing đúng thời điểm dự kiến.
- Labels và annotations được tạo đúng.
- Một spike ngắn không firing nếu chưa đủ thời gian chờ.
- Điều kiện mất hoặc phục hồi làm alert resolve theo thiết kế.

Ví dụ file rule:

```yaml
groups:
  - name: checkout-alerts
    interval: 1m
    rules:
      - alert: CheckoutHighErrorRatio
        expr: checkout_error_ratio > 0.05
        for: 2m
        labels:
          service: checkout
          severity: page
        annotations:
          summary: "Tỷ lệ lỗi checkout cao"
```

Ví dụ test:

```yaml
rule_files:
  - checkout-alerts.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'checkout_error_ratio{region="ap-southeast-1"}'
        values: '0 0.08 0.08 0.08 0'
    alert_rule_test:
      - eval_time: 3m
        alertname: CheckoutHighErrorRatio
        exp_alerts:
          - exp_labels:
              region: ap-southeast-1
              service: checkout
              severity: page
            exp_annotations:
              summary: "Tỷ lệ lỗi checkout cao"
```

Chuỗi sample và `eval_time` ở đây minh họa điều kiện duy trì đủ hai phút với evaluation interval một phút. Cần chạy `promtool test rules` trên đúng phiên bản Prometheus tương ứng, kiểm tra kết quả thực tế và điều chỉnh mốc test nếu semantics phiên bản hoặc cấu hình rule group khác. Unit test rule không tái tạo toàn bộ lịch sử production.

### Mức 2: đánh giá biểu thức trên kho metric lịch sử

Nếu metric lịch sử còn đủ độ phân giải, có thể đánh giá biểu thức tại các mốc thời gian trong quá khứ. `query_range` hữu ích để xem giá trị expression theo một `start`, `end` và `step` xác định. Nó giúp tìm các khoảng biểu thức vượt ngưỡng và so sánh với incident windows.

Tuy nhiên, truy vấn range đơn thuần thường không tái tạo đầy đủ trạng thái alert. Muốn đánh giá `for`, cần mô phỏng trạng thái pending liên tục qua các lần evaluation, cùng quy tắc reset khi series biến mất hoặc labels thay đổi. Nếu chỉ nhìn các điểm query trả về true, không được kết luận alert đã firing đúng như Prometheus.

### Mức 3: replay trong Prometheus cô lập

Để kiểm tra gần production hơn, có thể nạp dữ liệu metric lịch sử vào một Prometheus thử nghiệm riêng, dùng cùng:

- Phiên bản Prometheus và semantics PromQL.
- Scrape/evaluation interval hoặc lịch đánh giá tương đương.
- Rule files, recording rules, labels và external labels đúng phiên bản.
- Tham số `for`, `keep_firing_for` và các rule phụ thuộc.
- Phạm vi dữ liệu đủ trước và trong incident để các query window hoạt động đúng.

Không trỏ một replay thử nghiệm vào Alertmanager hoặc paging receiver production. Dùng Alertmanager và receiver cô lập để kiểm tra grouping, inhibition, routing và notification. Dữ liệu replay cần được gắn nhãn thử nghiệm để không bị hiểu nhầm là cảnh báo production.

### Mức 4: replay đường truyền tới người nhận

Sau khi xác nhận rule firing, kiểm tra riêng:

1. Prometheus gửi alert tới đúng Alertmanager endpoint.
2. Alertmanager chọn đúng route và receiver.
3. Grouping/dedup/inhibition có tạo đúng notification.
4. Notification template có thông tin service, severity, symptom và runbook.
5. Receiver thử nghiệm nhận được notification.
6. Hệ thống paging ghi nhận acknowledgement hoặc escalation theo cấu hình.

Replay metric lịch sử không tự chứng minh notification đã được gửi hoặc người trực đã nhận. Đây là hai lớp kiểm thử riêng cần ghép kết quả khi đánh giá end-to-end.

## 6. Xác định một alert có phát hiện đúng incident hay không

Trước khi tính precision hoặc recall, cần quy định đơn vị đánh giá. Với hệ thống alerting, nên dùng cả hai cấp:

- **Alert-instance level:** một alert identity firing trong một khoảng thời gian. Cấp này giúp kiểm tra rule và nhãn.
- **Incident level:** một sự cố được phát hiện bởi ít nhất một alert có liên quan và đủ điều kiện hành động. Cấp này phản ánh giá trị vận hành.

Một incident có thể tạo hàng chục alert instance do nhiều pod hoặc dependency. Nếu chỉ đếm alert instance, một incident lớn có thể chi phối toàn bộ kết quả và làm đội ngũ tưởng rằng recall rất cao. Vì vậy, cần báo cáo incident-level metrics song song với số alert và notification.

### Ma trận kết quả

Ở cấp incident, có thể định nghĩa:

| Kết quả | Định nghĩa |
| --- | --- |
| True positive (TP) | Incident đã biết có ít nhất một alert liên quan, đúng owner/severity và firing trước deadline phát hiện |
| False negative (FN) | Incident đủ điều kiện nhưng không có alert phù hợp trước deadline |
| False positive (FP) | Một page cần hành động nhưng không khớp incident hay sự kiện hợp lệ đã được chấp nhận |
| True negative (TN) | Một control window được đánh giá và không có page không cần thiết |

Với hệ thống giám sát liên tục, TN khó định nghĩa vì có vô số khoảng thời gian không có sự cố. Không nên tạo một con số specificity giả bằng cách đếm từng phút bình thường thành true negative. Thay vào đó, báo cáo page false positive trên service-day, page không hành động trên ca trực, hoặc tỷ lệ control windows không tạo page.

Một warning không cần đánh thức người trực không nhất thiết là false positive. Nếu warning được thiết kế để tạo ticket hoặc theo dõi xu hướng và thực sự có ích, hãy đánh giá theo mục đích riêng. Không gộp warning, ticket và page thành cùng một loại kết quả.

## 7. Các chỉ số đánh giá chính

### Precision và recall

Ở cùng một đơn vị đánh giá và cùng quy tắc ghép nối:

\[
Precision = \frac{TP}{TP + FP}
\]

Precision cho biết trong các cảnh báo được xem là cần hành động, tỷ lệ nào gắn với incident thực sự hoặc tình huống đã được xác nhận.

\[
Recall = \frac{TP}{TP + FN}
\]

Recall cho biết tỷ lệ incident đủ điều kiện đã được cảnh báo đúng hạn.

Ví dụ, có 20 incident đã xác nhận. Rule phát hiện đúng hạn 17 incident và bỏ sót 3, nên recall là 85%. Trong cùng giai đoạn, rule tạo 22 page; 17 page gắn với incident, 5 page không cần hành động, nên precision là khoảng 77,3% nếu mỗi page được ghép một-một với incident. Nếu một incident tạo nhiều page, cần deduplicate theo incident trước khi tính incident-level precision và báo cáo page burden riêng.

### F1 và chi phí vận hành

F1 là trung bình điều hòa của precision và recall:

\[
F1 = 2 \times \frac{Precision \times Recall}{Precision + Recall}
\]

F1 giúp so sánh một số cấu hình, nhưng không thể hiện mức nghiêm trọng của từng incident hoặc chi phí đánh thức người trực. Một rule bỏ sót SEV1 nhưng phát hiện mọi incident SEV4 vẫn có thể có recall tổng khá cao. Nên báo cáo theo severity, service và symptom; cân nhắc trọng số theo tác động khi chọn ngưỡng, đồng thời vẫn giữ số liệu thô.

### Độ trễ phát hiện

Với incident được phát hiện đúng hạn:

\[
Detection\ latency = T_{first\ actionable\ alert} - T_{impact\ start}
\]

Nếu có cảnh báo sớm trước khi tác động bắt đầu, latency có thể âm; báo cáo riêng lead time và chỉ coi là phát hiện sớm khi alert có quan hệ rõ với incident, không phải một tín hiệu ngẫu nhiên. Theo dõi median, p90/p95 và phân bố theo severity. Trung bình có thể che giấu một số incident được phát hiện rất muộn.

### Các chỉ số bổ sung

| Chỉ số | Cách hiểu | Vì sao cần |
| --- | --- | --- |
| Page burden | Số page trên service-day hoặc ca trực | Đo mức tải mà người trực phải tiếp nhận |
| Duplicate page rate | Tỷ lệ page lặp cùng incident mà không có thông tin/hành động mới | Đo chất lượng grouping và dedup |
| Actionability rate | Tỷ lệ page dẫn tới điều tra hoặc hành động phù hợp | Đánh giá cảnh báo có ích trong thực tế |
| Incident coverage by severity | Tỷ lệ incident được phát hiện, chia theo severity | Tránh bỏ sót sự cố nghiêm trọng trong số liệu tổng |
| Detection latency p50/p95 | Phân vị thời gian từ impact start tới alert actionable | Kiểm tra khả năng đáp ứng thời gian phát hiện |
| Alert-to-incident ratio | Số alert instance hoặc page trên mỗi incident | Tìm alert storm và cấu hình group chưa phù hợp |
| Route correctness | Tỷ lệ alert tới đúng owner/receiver | Kiểm tra khả năng hành động sau khi phát hiện |
| SLO detection coverage | Tỷ lệ vi phạm SLO có cảnh báo trong ngân sách phát hiện | Liên hệ chất lượng alert với cam kết dịch vụ |

## 8. Phân biệt phát hiện đúng với page có thể hành động

Một alert firing trong incident window chưa chắc là true positive cho mục tiêu page. Ví dụ, alert CPU cao trên một pod có thể firing cùng lúc với sự cố thanh toán nhưng không giúp đội checkout xử lý. Cần kiểm tra:

- Alert có biểu thị triệu chứng hoặc nguyên nhân liên quan tới incident không?
- Severity có phù hợp với mức ảnh hưởng không?
- Alert có route tới service owner hoặc đội có quyền hành động không?
- Có runbook hoặc bước điều tra cụ thể không?
- Notification có đến trước deadline cần hành động không?
- Alert có tạo một page mới cần thiết hay chỉ lặp lại thông tin đã có trong cùng incident?

Đối với warning hoặc ticket, tiêu chí hữu ích có thể khác page. Một cảnh báo backlog tăng chậm có thể tạo ticket tốt dù chưa có người dùng bị ảnh hưởng. Ghi rõ loại hành động mong muốn trong metadata của rule để đánh giá theo mục đích.

Nên phân loại kết quả thành:

- **Actionable detection:** phát hiện đúng, đúng hạn, đúng owner và có hành động.
- **Useful early warning:** cảnh báo trước ảnh hưởng, cho phép ngăn incident hoặc giảm severity.
- **Correct but late:** phát hiện đúng nhưng sau deadline hoặc sau khi người dùng chịu ảnh hưởng quá lâu.
- **Redundant:** thông tin đã được một page hoặc incident group khác bao phủ, không tạo hành động mới.
- **False positive:** không có incident hoặc tình huống được chấp nhận để giải thích page.
- **Missed detection:** incident đủ điều kiện nhưng không có cảnh báo phù hợp.

Phân loại này giúp sửa đúng vấn đề. Correct but late có thể cần giảm `for` hoặc cải thiện query window; redundant có thể cần grouping; false positive cần điều chỉnh tín hiệu hoặc ngưỡng; missed detection có thể cần metric mới hoặc alert rule khác.

## 9. Tránh rò rỉ dữ liệu tương lai (data leakage)

Backtest rất dễ tạo kết quả đẹp giả tạo nếu dùng thông tin chỉ biết sau khi incident xảy ra. Ví dụ:

- Dùng severity cuối cùng được cập nhật sau khi sự cố đã mở để quyết định alert đáng lẽ phải firing lúc nào.
- Dùng nhãn `root_cause` được xác định trong postmortem như một input của rule ở thời điểm trước đó.
- Dùng thời gian `resolved_at` hoặc trạng thái ticket tương lai để tạo feature cho quyết định quá khứ.
- Điều chỉnh threshold nhiều lần dựa trên toàn bộ tập dữ liệu, rồi báo cáo kết quả trên chính tập đó.
- Dùng metric đã được sửa, backfill hoặc downsample sau sự cố mà không giữ phiên bản dữ liệu đã có ở thời điểm vận hành.

Nguyên tắc là mỗi lần đánh giá chỉ được dùng thông tin mà hệ thống có thể quan sát tại thời điểm đó. `impact_start_at` và `resolved_at` có thể dùng làm ground truth để chấm điểm sau replay, nhưng không được đưa vào biểu thức alert hoặc feature dự báo nếu tại thời điểm vận hành chưa biết.

### Chia dữ liệu theo thời gian

Không chia ngẫu nhiên từng sample time thành train và test. Các điểm metric liền kề có tương quan cao; nếu một nửa incident nằm trong train và nửa còn lại nằm trong test, kết quả có thể rò rỉ mẫu của cùng sự cố.

Nên chia theo thời gian hoặc theo incident family:

1. **Development:** dùng các incident cũ để xây dựng rule và kiểm tra logic.
2. **Validation:** dùng một giai đoạn sau đó để hiệu chỉnh ngưỡng, `for`, query window và route.
3. **Holdout/test:** giữ lại các incident mới hơn hoặc các nhóm nguyên nhân chưa dùng để tuning; chỉ mở khi cấu hình đã được chốt.

Nếu số incident ít, dùng rolling-origin evaluation: huấn luyện/tuning trên quá khứ, đánh giá trên giai đoạn kế tiếp, rồi tiến thời điểm cắt theo từng vòng. Giữ các incident cùng nguyên nhân hoặc cùng đợt triển khai trong cùng một fold nếu chúng có tương quan mạnh.

Không chọn một rule chỉ vì nó tối ưu F1 trên holdout. Nếu thay đổi rule sau khi xem kết quả holdout, tập đó đã trở thành validation; cần một giai đoạn mới để đánh giá độc lập.

## 10. Xử lý các trường hợp khó trong dữ liệu sự cố

### Incident chồng lấn

Hai incident có thể xảy ra cùng thời gian ở cùng service. Một page có thể liên quan tới cả hai hoặc chỉ một incident. Không ép ghép một-một nếu bằng chứng cho thấy dependency chung. Ghi quan hệ many-to-many hoặc dùng incident parent/child để tránh tính trùng. Báo cáo riêng số incident độc lập và số sự cố con do một nguyên nhân chung.

### Incident không có alert lịch sử

Đây có thể là false negative thật, nhưng cũng có thể do lịch sử alert đã hết retention, receiver log không đầy đủ hoặc alert được gửi qua hệ thống khác. Kiểm tra nguồn dữ liệu trước khi kết luận. Nếu không thể xác định, đánh dấu `unscorable` thay vì đưa vào FN một cách chắc chắn.

### Alert đã bị silence hoặc inhibition

Rule có thể firing nhưng notification không được gửi do silence, inhibition hoặc route policy. Phân biệt:

- Rule không phát hiện: không có alert instance firing.
- Alert bị ức chế: target firing nhưng notification bị ngăn bởi inhibition.
- Alert bị silence: điều kiện match silence đang hoạt động.
- Alert không được định tuyến: không có receiver phù hợp hoặc cấu hình route sai.
- Notification gửi lỗi: receiver/provider không nhận được thông báo.

Đối với đánh giá phát hiện, alert firing có thể là detection. Đối với đánh giá vận hành end-to-end, cần xem notification có tới đúng người không. Không gộp các lỗi này thành một false negative duy nhất vì biện pháp sửa khác nhau.

### Dữ liệu thiếu hoặc bị downsample

Nếu metric lịch sử thiếu sample, có khoảng trống scrape hoặc chỉ còn dữ liệu downsample, kết quả replay có thể không tái hiện được `rate()`, histogram quantile hoặc cửa sổ ngắn. Ghi lại coverage và độ phân giải dữ liệu. Không nội suy âm thầm các khoảng trống rồi coi kết quả là ground truth.

### Incident do hành động con người hoặc nhà cung cấp

Một số sự cố được phát hiện qua ticket nhà cung cấp, báo cáo người dùng hoặc kiểm tra thủ công. Chúng vẫn có thể thuộc phạm vi alerting nếu metric có khả năng quan sát triệu chứng. Tuy nhiên, nếu không có telemetry liên quan, hãy ghi rõ giới hạn observability thay vì kết luận rule threshold kém.

## 11. Ví dụ phân tích kết quả một rule

Giả sử đội kiểm tra rule `CheckoutHighErrorRatio` trên 12 incident đã xác nhận và 30 ngày control windows. Kết quả:

| Kết quả | Số lượng |
| --- | ---: |
| Incident được phát hiện đúng hạn | 10 |
| Incident không có page phù hợp trước deadline | 2 |
| Page gắn với incident và đúng owner | 10 |
| Page không có incident hoặc hành động hợp lệ | 4 |
| Page lặp cùng incident mà không thêm thông tin | 6 |
| Median detection latency | 1 phút 40 giây |
| p95 detection latency | 4 phút 20 giây |

Recall incident-level là \(10/12 = 83,3\%\). Sau khi gộp sáu notification lặp vào group gốc, có 14 page group độc lập: 10 group gắn với incident và 4 group false, nên precision ở cấp group là \(10/14 = 71,4\%\). Sáu notification lặp vẫn phải được báo cáo trong page burden và duplicate rate; chúng không phải sáu incident mới và cũng không được xóa khỏi thống kê lượng thông báo thực tế.

Kết quả này gợi ý hai việc khác nhau: điều tra hai incident bị bỏ sót để xem metric hoặc biểu thức có thiếu; đồng thời điều chỉnh grouping/dedup để giảm sáu page lặp. Bốn page false cần được phân loại theo bối cảnh: traffic peak hợp lệ, lỗi test hay threshold quá nhạy. Không nên tăng `for` ngay lập tức nếu nguyên nhân là grouping chưa tốt.

Nếu hai incident bị bỏ sót đều là SEV1, ưu tiên sửa recall cho severity cao trước khi tối ưu số page tổng. Nếu p95 detection latency vượt ngân sách phát hiện, kiểm tra scrape/evaluation interval, query window, `for` và receiver latency theo từng mốc.

## 12. Quy trình backtest có thể lặp lại

Một quy trình đánh giá có thể được chuẩn hóa như sau:

```mermaid
flowchart TD
    A[Chọn rule và phiên bản cấu hình] --> B[Thu thập incident và control windows]
    B --> C[Chuẩn hóa timeline, service, region và symptom]
    C --> D[Kiểm tra độ phủ và chất lượng metric lịch sử]
    D --> E[Replay Prometheus rule theo thời gian]
    E --> F[Ghép alert với incident theo tiêu chí đã định]
    F --> G[Đánh giá notification, route và owner]
    G --> H[Tính precision, recall, latency và page burden]
    H --> I[Phân tích FP/FN và kiểm tra data leakage]
    I --> J[Điều chỉnh rule trên validation]
    J --> K[Đánh giá holdout và staging]
```

Chi tiết từng bước:

1. **Đóng băng rule version:** lưu nội dung PromQL, labels, annotations, `for`, evaluation interval, recording rules và phiên bản Prometheus.
2. **Chọn incident cohort:** chọn incident theo service, severity, symptom và khoảng thời gian có dữ liệu đủ.
3. **Chọn control cohort:** thêm các khoảng bình thường, peak, batch, deploy và maintenance đã được xác nhận.
4. **Kiểm tra coverage:** xác nhận metric cần thiết tồn tại, scrape gap và retention đủ cho query window.
5. **Replay:** chạy rule trong môi trường cô lập với semantics và chu kỳ đánh giá tương đương.
6. **Tạo alert event ledger:** lưu alert identity, labels, first pending, firing, resolved và trạng thái notification.
7. **Ghép với incident:** áp dụng quy tắc service/region/symptom/time window đã công bố.
8. **Đánh giá route:** kiểm tra receiver, severity, owner, silence, inhibition và acknowledgement.
9. **Tính metric:** báo cáo incident-level và alert/page-level riêng.
10. **Phân tích sai lệch:** xem từng FP, FN, late detection và duplicate để xác định nguyên nhân.
11. **Tuning có kiểm soát:** chỉ thay đổi trên development/validation; giữ holdout cho lần đánh giá cuối.
12. **Lưu kết quả:** ghi cấu hình, dữ liệu, giả định, phiên bản tool, metric và quyết định chấp nhận.

Mỗi lần chạy cần có run ID hoặc mã phiên bản đánh giá, thời gian chạy, commit rule và tham chiếu dataset. Điều này giúp so sánh hai phiên bản mà không phải suy đoán cấu hình nào đã tạo ra kết quả.

## 13. Bảng phân loại false positive và false negative

Không dừng ở việc đếm lỗi. Mỗi trường hợp cần có nguyên nhân và hướng xử lý:

| Loại | Ví dụ | Hướng cải thiện thường gặp |
| --- | --- | --- |
| False positive do traffic hợp lệ | Tỷ lệ lỗi dao động khi chỉ có vài request | Thêm volume floor, synthetic check hoặc mẫu phù hợp |
| False positive do burst ngắn | CPU tăng trong batch ngắn nhưng SLO không bị ảnh hưởng | Điều chỉnh cửa sổ, `for` hoặc chuyển thành warning |
| False positive do metric sai | Counter reset, label mapping sai hoặc exporter lỗi | Sửa instrumentation, recording rule và kiểm tra dữ liệu |
| False positive do ngưỡng | Ngưỡng thấp hơn biến thiên bình thường | Hiệu chỉnh threshold theo SLO và baseline có kiểm chứng |
| False negative do thiếu metric | Không có SLI cho hành trình quan trọng | Bổ sung instrumentation hoặc synthetic monitoring |
| False negative do query | Aggregation che khuất một vùng hoặc partition | Tách chiều region/partition và kiểm tra vector matching |
| False negative do `for` quá dài | Incident kết thúc hoặc vượt deadline trước khi firing | Giảm pending duration hoặc tạo rule fast-burn riêng |
| False negative do scrape gap | Metric không được lấy mẫu trong lúc sự cố | Cảnh báo telemetry, cải thiện scrape và kiểm tra dữ liệu thiếu |
| Late detection do query window | Cửa sổ dài làm tín hiệu xuất hiện muộn | Chọn cửa sổ phù hợp, multi-window hoặc SLI khác |
| Notification failure | Alert firing nhưng receiver không nhận | Kiểm tra Alertmanager, route, webhook và paging provider |

Một alert firing không có incident trong dataset có thể là false positive, nhưng cũng có thể là incident chưa được khai báo. Trước khi kết luận, kiểm tra log, deploy, phản hồi người dùng và ticket liên quan. Tương tự, một incident không có alert có thể do telemetry thiếu hoặc retention, không nhất thiết do ngưỡng sai.

## 14. So sánh nhiều cấu hình mà không overfit

Khi tuning threshold, `for`, query window hoặc volume floor, hãy so sánh một số cấu hình có lý do rõ ràng:

- Cấu hình hiện tại (baseline).
- Cấu hình nhạy hơn để xem recall và detection latency có cải thiện không.
- Cấu hình ít nhiễu hơn để xem page burden và false positives giảm ra sao.
- Cấu hình có thêm SLI hoặc synthetic signal nếu metric hiện tại không đủ.

Tạo bảng so sánh trên cùng cohort:

| Phiên bản | Recall incident | Precision page | p95 detection latency | False page/service-day | SEV1 missed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | 83% | 71% | 4m 20s | 0,13 | 0 |
| Threshold nhạy hơn | 92% | 58% | 2m 50s | 0,31 | 0 |
| `for` dài hơn | 75% | 82% | 6m 10s | 0,07 | 1 |

Các con số chỉ minh họa cách trình bày. Cấu hình `for` dài hơn có thể giảm page giả nhưng lại làm bỏ sót hoặc phát hiện muộn một incident nghiêm trọng. Không chọn cấu hình dựa trên precision hoặc F1 riêng lẻ. Hãy đặt guardrail, ví dụ không được bỏ sót SEV1 trong holdout, p95 detection latency phải nằm trong ngân sách và page burden không vượt khả năng trực.

Không thử hàng trăm threshold trên cùng một tập nhỏ rồi chọn giá trị đẹp nhất. Cách đó overfit vào các incident đã biết. Ưu tiên số lượng cấu hình nhỏ, có giả thuyết rõ, và đánh giá cuối trên giai đoạn chưa dùng để tuning.

## 15. Kết hợp đánh giá rule với Alertmanager

Backtest Prometheus cho biết rule có firing, nhưng người trực nhận được gì còn phụ thuộc Alertmanager:

- **Grouping:** nhiều alert của một incident có được gom thành notification phù hợp không?
- **Deduplication:** cùng alert hoặc group có bị gửi lặp không cần thiết không?
- **Inhibition:** target bị ức chế có đúng là triệu chứng phụ thuộc, hay đang che mất cảnh báo độc lập?
- **Routing:** receiver có đúng service owner, team và severity không?
- **Silence:** có silence hợp lệ trong khoảng đánh giá không? Silence hết hạn đúng thời điểm chưa?
- **Notification delivery:** webhook/provider có nhận được và có phản hồi lỗi không?
- **Acknowledgement:** có người trực nhận và xác nhận đúng hạn không?

Nên tạo hai kết quả đánh giá riêng:

1. **Detection quality:** rule có phát hiện incident đúng hạn không?
2. **Operational delivery quality:** notification có tới đúng người và dẫn tới acknowledgement/hành động không?

Nếu rule firing đúng nhưng route sai, sửa Prometheus threshold sẽ không giải quyết vấn đề. Nếu target bị inhibition quá rộng, cần điều chỉnh source-target và labels. Nếu notification provider lỗi, cần kiểm tra tích hợp và kênh dự phòng.

## 16. Kiểm thử trước khi triển khai

Trước khi đưa rule đã tuning vào production, thực hiện các kiểm tra sau:

| Hạng mục | Kiểm tra | Điều kiện đạt |
| --- | --- | --- |
| Rule syntax | `promtool check rules` | Không có lỗi cú pháp hoặc cấu trúc |
| Rule behavior | `promtool test rules` | Pending/firing/resolved và labels đúng với sample đã định |
| Historical replay | Replay incident cohort và control windows | Có kết quả TP/FP/FN và latency với coverage rõ ràng |
| Data quality | Kiểm tra scrape gap, metric retention, label mapping | Không có khoảng trống chưa giải thích làm sai kết quả |
| Alertmanager config | `amtool check-config` theo phiên bản đang dùng | Cấu hình hợp lệ |
| Routing/grouping | Gửi alert mẫu vào Alertmanager cô lập | Đúng receiver, group key và notification content |
| Inhibition/silence | Test source-target, labels mismatch và expiry | Chỉ alert dự kiến bị ức chế hoặc silence |
| Delivery | Dùng receiver thử nghiệm | Notification tới đúng endpoint; lỗi được ghi nhận |
| Acknowledgement | Diễn tập người nhận không acknowledge và acknowledge đúng hạn | Escalation đúng chính sách và dừng khi có người nhận |
| Rollback | Khôi phục phiên bản rule trước | Có thể quay lại cấu hình ổn định nếu page burden tăng hoặc detection giảm |

Các lệnh kiểm tra cần chạy trong môi trường và phiên bản tool tương ứng. Cú pháp hợp lệ không đảm bảo alert logic đúng; backtest tốt cũng không đảm bảo receiver hoạt động. Giữ các lớp kiểm tra độc lập rồi tổng hợp kết quả.

### Shadow mode và canary

Nếu có thể, chạy rule mới ở chế độ quan sát hoặc route tới receiver thử nghiệm trong một khoảng thời gian. So sánh alert mới với rule hiện hành, nhưng không để hai rule cùng page người trực cho cùng một hành động. Sau khi đạt guardrail, triển khai canary cho một service/region hoặc một nhóm receiver trước khi mở rộng.

Theo dõi:

- Số page mới theo service và severity.
- Incident coverage và detection latency.
- Tỷ lệ page không có hành động.
- Notification trùng lặp và số group.
- Lỗi route, receiver và acknowledgement.

Đặt điều kiện rollback trước khi canary: ví dụ page burden tăng vượt giới hạn, false page tăng rõ, hoặc một incident nghiêm trọng không được phát hiện đúng hạn. Điều kiện cần gắn với số liệu và người có quyền quyết định.

## 17. Báo cáo kết quả để người vận hành ra quyết định

Một báo cáo backtest nên có:

1. **Phạm vi:** service, environment, region, rule version và khoảng thời gian.
2. **Dataset:** số incident theo severity, số control windows, nguồn dữ liệu và tỷ lệ record có timeline xác nhận.
3. **Giả định:** mốc bắt đầu incident, cửa sổ ghép alert, detection deadline và cách xử lý incident chồng lấn.
4. **Coverage:** tỷ lệ metric có dữ liệu đủ, scrape gap và giới hạn retention.
5. **Kết quả:** precision, recall, F1 nếu dùng được, detection latency p50/p95, page burden, duplicate rate và route correctness.
6. **Danh sách sai lệch:** từng FP, FN, late detection và notification failure có ví dụ cụ thể.
7. **So sánh:** baseline với cấu hình mới trên cùng tập validation và holdout.
8. **Quyết định:** giữ, chỉnh sửa, shadow mode, canary hoặc không triển khai; nêu owner và điều kiện tiếp theo.

Không chỉ đưa một điểm số tổng. Đội trực cần xem các incident bị bỏ sót và page không hành động để đánh giá rủi ro. Đính kèm timeline và query snapshot có thể tái tạo, đồng thời giữ quyền truy cập phù hợp với log/trace có dữ liệu nhạy cảm.

## 18. Ví dụ xuyên suốt: đánh giá cảnh báo lỗi thanh toán

Đội Commerce có rule `CheckoutHighErrorRatio` nhằm phát hiện lỗi thanh toán. Họ chọn 12 incident đã xác nhận và 30 ngày control windows, bao gồm giờ cao điểm và các đợt batch hợp lệ. Dữ liệu metric có scrape interval 15 giây; rule dùng cửa sổ rate 5 phút và `for: 2m`.

Quy trình:

1. Chuẩn hóa incident về `service=checkout`, environment và region. Xác nhận `impact_start_at` từ metric giao dịch và postmortem.
2. Kiểm tra metric có đủ sample trong các cửa sổ query trước, trong và sau mỗi incident. Loại các khoảng thiếu dữ liệu khỏi kết quả chấm điểm chính và báo cáo coverage.
3. Replay rule trong Prometheus cô lập với cùng query, labels, evaluation interval và `for`.
4. Ghi lại thời điểm pending, firing và resolved. Ghép alert với incident theo service, region, symptom và deadline.
5. Phát hiện 10/12 incident đúng hạn, hai incident bị bỏ sót vì traffic thấp và volume floor quá cao.
6. Có bốn page trong control windows do batch hợp lệ. Kiểm tra lịch batch và metric cho thấy tỷ lệ lỗi tăng thoáng qua nhưng không ảnh hưởng SLO.
7. Sáu page lặp cùng incident do alert identity khác nhau theo pod; grouping theo service/region giúp gom chúng mà vẫn giữ pod trong chi tiết.
8. Tạo rule thử với synthetic transaction và điều chỉnh volume floor; đánh giá lại trên validation, sau đó kiểm tra holdout chưa dùng để tuning.
9. Test Alertmanager route tới Commerce on-call trong staging, xác nhận acknowledgement và escalation.
10. Chạy shadow mode, rồi canary khi recall, latency và page burden đáp ứng guardrail.

Kết quả cuối cùng cần cho biết cả hai incident bị bỏ sót đã được giải quyết bằng metric mới hay điều kiện khác, bốn page false đã giảm ra sao, và sáu notification lặp đã được gom như thế nào. Nếu chỉ báo cáo precision tăng sau grouping, đội chưa biết rule có phát hiện sớm hơn hay không; nếu chỉ báo cáo recall, đội chưa biết người trực có bị quá tải bởi page trùng hay không.

## 19. Checklist đánh giá cảnh báo bằng incident đã biết

- [ ] Có incident record với `impact_start_at`, `detected_at`, `resolved_at`, service, region, severity và symptom.
- [ ] Timeline có nguồn bằng chứng và mức tin cậy; mốc ước lượng được đánh dấu rõ.
- [ ] Có control windows đại diện cho giờ cao điểm, batch, deploy và vận hành bình thường.
- [ ] Service, environment, region và symptom đã được chuẩn hóa bằng quy tắc có thể kiểm tra.
- [ ] Đã định nghĩa cửa sổ ghép alert với incident và detection deadline trước khi xem kết quả.
- [ ] Đã kiểm tra metric coverage, scrape gap, retention và độ phân giải dữ liệu.
- [ ] Replay tái tạo PromQL, labels, evaluation interval, `for` và recording rules tương đương.
- [ ] Không dùng dữ liệu tương lai hoặc postmortem fields làm input cho quyết định tại thời điểm quá khứ.
- [ ] Train/validation/holdout được chia theo thời gian hoặc incident family, tránh leakage.
- [ ] Precision, recall và latency được tính đúng đơn vị; incident-level và page-level báo cáo riêng.
- [ ] False positive, false negative, late detection, duplicate và unscorable đều có phân loại.
- [ ] Đã đánh giá Alertmanager grouping, inhibition, silence, routing, delivery và acknowledgement.
- [ ] Đã xác định guardrail theo severity, SLO, p95 detection latency và page burden.
- [ ] Có shadow/canary, điều kiện rollback, owner và báo cáo tái lập được.

Đánh giá cảnh báo bằng dữ liệu sự cố đã biết biến lịch sử vận hành thành bằng chứng để cải thiện độ tin cậy. Khi incident timeline được chuẩn hóa, replay giữ đúng semantics của rule, control windows đủ đại diện và kết quả được đo ở cả cấp incident lẫn notification, đội ngũ có thể biết cảnh báo nào phát hiện đúng, cảnh báo nào đến muộn, điều gì tạo nhiễu và nơi nào cần bổ sung telemetry. Quy trình đó giúp thay đổi alert có căn cứ và giảm rủi ro đưa một cấu hình chưa được kiểm chứng vào ca trực.
