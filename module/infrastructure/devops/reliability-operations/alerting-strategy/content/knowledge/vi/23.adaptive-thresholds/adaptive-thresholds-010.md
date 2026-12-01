# Xác định trường hợp quy tắc đơn giản phù hợp hơn mô hình phức tạp

Trong thiết kế cảnh báo, mô hình phức tạp không tự động tạo ra tín hiệu tốt hơn. Một quy tắc ngưỡng rõ ràng có thể phát hiện sự cố nhanh, giải thích được và dễ vận hành hơn mô hình học máy hoặc mô hình dự báo. Ngược lại, một ngưỡng cố định có thể tạo nhiều cảnh báo giả nếu tải thay đổi theo giờ, ngày trong tuần hoặc mùa vụ. Cần chọn phương pháp dựa trên đặc tính dịch vụ, dữ liệu quan sát, chi phí bỏ sót và chi phí báo động nhầm.

Trong `DEVOPS_ALERTING_STRATEGY`, mục tiêu là tạo cảnh báo có thể hành động từ sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Vì thế, câu hỏi không phải là phương pháp nào hiện đại hơn, mà là phương pháp nào phát hiện đúng điều kiện cần phản ứng với độ trễ, độ nhiễu và chi phí vận hành chấp nhận được. Một quy tắc đơn giản phù hợp khi hành vi cần theo dõi có định nghĩa rõ, biến động có giới hạn và ngưỡng có ý nghĩa vận hành. Chỉ tăng độ phức tạp khi dữ liệu cho thấy quy tắc đơn giản không còn đáp ứng được.

Sau bài học này, người học có thể:

- Nhận diện đặc điểm của tín hiệu phù hợp với ngưỡng cố định, ngưỡng theo SLO hoặc baseline đơn giản.
- Xác định khi nào cần baseline theo mùa vụ, forecast hoặc mô hình phát hiện bất thường.
- So sánh chi phí false positive, false negative, độ trễ phát hiện và chi phí bảo trì.
- Thiết kế quy tắc đơn giản có cửa sổ đánh giá, thời gian duy trì, volume guard và hysteresis phù hợp.
- Đánh giá mô hình phức tạp bằng dữ liệu thực tế, shadow mode và tiêu chí vận hành.
- Chọn mức độ phức tạp tối thiểu vẫn đáp ứng yêu cầu phát hiện sự cố.

## 1. Bắt đầu từ hành động cần kích hoạt

Trước khi chọn thuật toán, xác định cảnh báo cần giúp ai làm gì. Một alert chỉ có giá trị khi điều kiện firing gắn với hành động hoặc quyết định cụ thể. Ví dụ:

- Đội trực cần xử lý ngay khi error budget của dịch vụ bị tiêu thụ quá nhanh.
- Đội nền tảng cần mở rộng capacity khi dung lượng filesystem sắp chạm giới hạn trước khi có nguy cơ ngừng ghi.
- Đội ứng dụng cần điều tra khi tỷ lệ giao dịch thất bại vượt mức có thể chấp nhận.
- Người phụ trách capacity cần xem xu hướng tải tăng để lên kế hoạch, dù chưa cần page.

Các mục tiêu này có mức khẩn cấp khác nhau. Một ngưỡng page cho sự cố đang ảnh hưởng khách hàng cần ưu tiên độ tin cậy và độ trễ phát hiện. Một cảnh báo dự báo capacity có thể chấp nhận sai số lớn hơn vì nó tạo ticket hoặc báo cáo để con người xem xét. Không dùng cùng tiêu chí đánh giá cho tất cả.

Hãy viết rõ bốn điều trước khi chọn phương pháp:

1. **Đại lượng cần theo dõi:** metric, SLI, event hay kết quả nghiệp vụ nào phản ánh rủi ro?
2. **Hành động mong đợi:** page, tạo ticket, tự động giảm tải, hay chỉ hiển thị xu hướng?
3. **Thời gian phản ứng:** cần phát hiện trong vài phút, trong một cửa sổ SLO, hay trước khi capacity cạn nhiều giờ?
4. **Chi phí sai lệch:** bỏ sót sự cố gây hậu quả gì, và một cảnh báo nhầm làm mất bao nhiêu thời gian của đội trực?

Nếu chưa trả lời được các câu hỏi này, việc thêm mô hình dự báo hoặc anomaly detection thường chỉ làm cho một mục tiêu chưa rõ trở nên khó kiểm chứng hơn.

## 2. Khi nào quy tắc đơn giản là lựa chọn tốt

Ngưỡng cố định hoặc quy tắc logic dễ hiểu thường phù hợp khi có một hay nhiều đặc điểm sau:

- **Giới hạn có ý nghĩa kỹ thuật rõ:** ví dụ disk gần đầy, số worker tối đa, connection pool đạt giới hạn hoặc chứng thư sắp hết hạn.
- **Mục tiêu dịch vụ đã được định nghĩa:** SLO quy định tỷ lệ lỗi hoặc latency tối đa, nên có thể cảnh báo theo error budget burn rate.
- **Hành vi tương đối ổn định:** metric không có mùa vụ mạnh hoặc biên độ biến động bình thường đã biết.
- **Dữ liệu ít nhưng đáng tin:** chưa đủ lịch sử để huấn luyện mô hình, trong khi quy tắc dựa trên giới hạn vận hành vẫn dùng được.
- **Tín hiệu có thể giải thích trực tiếp:** người trực cần biết vì sao alert firing và cần làm gì mà không phải tra cứu một điểm anomaly khó hiểu.
- **Chi phí cảnh báo nhầm thấp hoặc có bước xác nhận:** cảnh báo chỉ tạo ticket, hoặc được kết hợp với một điều kiện độc lập trước khi page.
- **Cần hành vi ổn định, dễ kiểm thử:** thay đổi ngưỡng có thể review, version control và kiểm thử trước khi triển khai.

Ví dụ, cảnh báo filesystem trên 90% dung lượng sử dụng có thể là quy tắc phù hợp nếu volume filesystem và tốc độ tăng trưởng tương đối ổn định. Với filesystem tăng nhanh theo batch, ngưỡng 90% có thể quá muộn; quy tắc dự báo tuyến tính đơn giản về thời gian tới khi đầy có thể hữu ích hơn. Không cần đưa mô hình học máy vào một vấn đề mà một phép tính thời gian tới ngưỡng đã giải quyết được.

Một quy tắc đơn giản cũng không đồng nghĩa chỉ so sánh một mẫu metric với một con số. Có thể kết hợp ngưỡng, cửa sổ thời gian, mức tải tối thiểu, trạng thái dịch vụ và điều kiện SLO mà vẫn giữ được logic dễ đọc.

## 3. Chọn đúng loại quy tắc trước khi tăng độ phức tạp

Có nhiều mức phương pháp nằm giữa ngưỡng tĩnh và mô hình phức tạp. Hãy thử mức đơn giản phù hợp với dữ liệu trước.

| Phương pháp | Phù hợp khi | Ví dụ | Hạn chế chính |
|---|---|---|---|
| Ngưỡng tĩnh | Có giới hạn hoặc mục tiêu rõ, ít thay đổi theo thời gian | Disk usage > 90%, cert còn dưới 14 ngày | Có thể không phù hợp khi tải hoặc baseline thay đổi mạnh |
| Ngưỡng + thời gian duy trì | Muốn loại bỏ spike ngắn, chỉ phản ứng khi vi phạm kéo dài | CPU > 85% trong 10 phút | Có thể làm chậm phát hiện nếu thời gian duy trì quá dài |
| Nhiều điều kiện logic | Cần volume guard hoặc kết hợp triệu chứng với impact | Error ratio cao và request volume đủ lớn | Rule dài có thể khó bảo trì nếu ghép quá nhiều điều kiện |
| Hysteresis | Metric dao động quanh ngưỡng gây firing/resolved liên tục | Firing khi queue > 1.000, chỉ clear khi queue < 700 | Cần hệ thống hỗ trợ ngưỡng mở/đóng hoặc trạng thái rõ ràng |
| Baseline thống kê đơn giản | Có chu kỳ hoặc mức nền thay đổi nhưng có thể mô tả bằng trung bình/median và độ phân tán | Latency cao hơn median theo cùng giờ trong các tuần gần đây | Baseline dễ sai khi có drift hoặc dữ liệu lịch sử bị nhiễm sự cố |
| Forecast đơn giản | Cần biết khi nào một tài nguyên sẽ chạm giới hạn | Dự báo filesystem đầy trong 6 giờ tới | Giả định xu hướng gần đây tiếp tục; không phù hợp khi tải biến động đột ngột |
| Anomaly detection hoặc mô hình đa biến | Nhiều yếu tố tương tác, mùa vụ phức tạp hoặc không có một ngưỡng nghiệp vụ duy nhất | Phát hiện bất thường latency theo giờ, vùng, loại request và tải dependency | Cần dữ liệu, giám sát drift, giải thích và vận hành mô hình |

Đừng nhảy từ ngưỡng tĩnh thẳng sang mô hình phức tạp. Ví dụ, nếu CPU tạo nhiều alert ngắn, thêm `for` hoặc điều kiện request volume có thể xử lý được. Nếu metric có chu kỳ theo giờ, baseline theo cùng giờ trong tuần có thể đủ. Chỉ cần mô hình phức tạp hơn khi các bước này vẫn bỏ sót hoặc tạo nhiễu mà có bằng chứng đo được.

## 4. Dùng SLO làm ngưỡng khi mục tiêu dịch vụ đã rõ

Nếu đã có SLO, cảnh báo theo error budget burn rate thường có ý nghĩa hơn một ngưỡng metric tùy ý. Burn rate đo tốc độ tiêu thụ error budget so với tốc độ tương ứng với mục tiêu SLO. Nó giúp trả lời câu hỏi: nếu mức lỗi hiện tại tiếp tục, dịch vụ sẽ tiêu hết ngân sách lỗi nhanh đến đâu?

Ví dụ minh họa: một dịch vụ có SLO availability 99,9% trong cửa sổ 30 ngày. Error budget là 0,1% số request đủ điều kiện. Burn rate bằng 1 nghĩa là tiêu thụ ngân sách đúng tốc độ tương ứng với SLO; burn rate lớn hơn 1 cho biết ngân sách đang bị tiêu thụ nhanh hơn kế hoạch. Ngưỡng page cần gắn với phần ngân sách có thể chấp nhận mất trong khoảng thời gian phản ứng, không lấy một con số chung cho mọi dịch vụ.

Một chiến lược multi-window có thể dùng cửa sổ ngắn để phát hiện sự cố cấp tính và cửa sổ dài hơn để xác nhận mức ảnh hưởng kéo dài. Cách này thường đơn giản và dễ giải thích hơn việc huấn luyện một mô hình riêng chỉ để nhận biết một SLO burn rõ ràng.

```yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutAvailabilityBurnFast
        expr: checkout_slo_burn_rate{service="checkout"} > 14.4
          and checkout_slo_burn_rate_1h{service="checkout"} > 14.4
        for: 2m
        labels:
          severity: page
          owner_team: team-checkout
        annotations:
          summary: Checkout đang tiêu thụ error budget rất nhanh
          runbook_url: https://runbooks.example/checkout/slo-burn
```

Đây là ví dụ minh họa; tên metric, cửa sổ và ngưỡng phải được tính từ SLO, thời gian phản ứng và chính sách error budget thực tế. Không sao chép trực tiếp `14.4` nếu chưa xác định cửa sổ và phần ngân sách mà đội chấp nhận tiêu thụ. Với dịch vụ ít request, cần xem xét số lượng mẫu tối thiểu hoặc synthetic signal để tỷ lệ lỗi không bị chi phối bởi vài request.

## 5. Thiết kế quy tắc đơn giản nhưng đủ bền

Quy tắc đơn giản vẫn cần xử lý nhiễu, volume thấp và trạng thái dao động. Một alert có thể có các thành phần sau:

1. **Điều kiện:** đại lượng và ngưỡng có đơn vị rõ ràng.
2. **Cửa sổ đánh giá:** khoảng thời gian tính rate, quantile hoặc mức sử dụng.
3. **Thời gian duy trì (`for`):** chỉ firing khi điều kiện tồn tại đủ lâu.
4. **Volume guard:** bảo đảm mẫu đủ lớn để tỷ lệ có ý nghĩa.
5. **Phạm vi:** dịch vụ, môi trường, vùng hoặc dependency cụ thể.
6. **Severity và owner:** xác định hành động và người nhận.
7. **Runbook và dashboard:** giúp người trực kiểm chứng và xử lý.

Ví dụ một quy tắc Prometheus đơn giản cho tỷ lệ lỗi HTTP 5xx, có điều kiện request volume tối thiểu:

```yaml
groups:
  - name: checkout-availability
    rules:
      - alert: CheckoutHighHttp5xxRatio
        expr: |
          (
            sum by (service, region) (
              rate(http_requests_total{service="checkout", code=~"5.."}[5m])
            )
            /
            sum by (service, region) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.05
          and
          sum by (service, region) (
            rate(http_requests_total{service="checkout"}[5m])
          ) > 1
        for: 10m
        labels:
          severity: page
          owner_team: team-checkout
        annotations:
          summary: Tỷ lệ HTTP 5xx của checkout vượt 5% trong 10 phút
          runbook_url: https://runbooks.example/checkout/http-errors
```

Ví dụ giả định metric có label `service`, `region`, `code`, bộ đếm tăng đơn điệu và có đủ series cho cả request thành công lẫn lỗi. Trong môi trường thật, kiểm tra metric name, label, xử lý trường hợp không có mẫu, và cách biểu diễn mã trạng thái. Nếu mẫu thấp hơn guard, rule này không firing; cần một synthetic check hoặc tín hiệu khác để phát hiện dịch vụ hoàn toàn không nhận được request.

Không đặt `for` quá dài chỉ để giảm alert. Thời gian duy trì làm giảm spike giả nhưng cũng tăng detection delay. Chọn nó theo ngân sách thời gian phát hiện của SLO. Với điều kiện nghiêm trọng như endpoint không thể phục vụ request nào, có thể cần một rule riêng có ngưỡng và cửa sổ ngắn hơn.

### Hysteresis và chống chattering

Nếu metric dao động quanh một ngưỡng, alert có thể liên tục firing rồi resolved. Hysteresis dùng hai ngưỡng khác nhau: ngưỡng mở cảnh báo cao hơn ngưỡng đóng. Ví dụ queue depth mở alert trên 1.000 message và chỉ clear khi xuống dưới 700. Cách này tạo vùng đệm và tránh lặp notification khi metric nằm sát ranh giới.

Không phải mọi alert engine đều hỗ trợ hai ngưỡng firing/clear trực tiếp trong một rule. Nếu hệ thống chỉ đánh giá biểu thức PromQL để xác định firing, hãy triển khai trạng thái hoặc logic clear ở lớp hỗ trợ phù hợp; không mô tả hai ngưỡng như thể Prometheus tự lưu trạng thái clear tùy ý. Có thể dùng `for`, `keep_firing_for` nếu phiên bản và semantics của hệ thống hỗ trợ, hoặc state machine của hệ thống điều phối. Kiểm tra hành vi khi metric mất mẫu và khi alert evaluator khởi động lại.

## 6. Khi nào cần baseline, forecast hoặc mô hình phức tạp

Mô hình phức tạp đáng xem xét khi có bằng chứng rằng một quy tắc dễ hiểu không thể mô tả đủ hành vi bình thường hoặc không thể phát hiện các dạng bất thường quan trọng. Các dấu hiệu thường gặp:

- **Mùa vụ nhiều chu kỳ:** tải thay đổi theo giờ, ngày trong tuần, ngày lễ và chiến dịch; một ngưỡng tĩnh tạo alert giả vào giờ cao điểm hoặc bỏ sót bất thường vào giờ thấp điểm.
- **Quan hệ phi tuyến:** latency chỉ tăng mạnh khi nhiều dependency đồng thời gần bão hòa; từng metric riêng lẻ chưa vượt ngưỡng.
- **Nhiều yếu tố tương tác:** trạng thái bình thường phụ thuộc vào region, loại request, phiên bản, tải và trạng thái dependency.
- **Không có ngưỡng nghiệp vụ đơn nhất:** phân phối metric thay đổi theo cohort hoặc chế độ vận hành nhưng vẫn cần phát hiện lệch đáng kể so với baseline tương ứng.
- **Dự báo cần thiết:** đội cần dự đoán thời điểm cạn capacity hoặc nguy cơ vi phạm SLO trước khi sự cố xảy ra.
- **Lợi ích đo được:** mô hình cải thiện phát hiện hoặc giảm false page đủ lớn để bù chi phí dữ liệu, triển khai và bảo trì.

Không dùng “mô hình phức tạp” như một nhãn chung. Hãy chọn đúng công cụ:

| Nhu cầu | Phương pháp có thể phù hợp |
|---|---|
| So sánh metric với hành vi bình thường theo cùng giờ/ngày | Seasonal baseline hoặc decomposition |
| Ước lượng thời gian tới khi chạm giới hạn tài nguyên | Forecast theo xu hướng, kèm điều kiện chất lượng dữ liệu |
| Phát hiện bất thường đồng thời trên nhiều metric | Mô hình đa biến hoặc detector theo trạng thái dịch vụ |
| Phân loại sự kiện thành lỗi có khả năng ảnh hưởng hay không | Mô hình phân loại nếu có nhãn lịch sử đáng tin và quy trình đánh giá |
| Nhận diện thay đổi trong phân phối theo thời gian | Change-point detection hoặc drift detection |

Một baseline median theo cùng khung giờ trong các tuần gần đây có thể giải quyết phần lớn mùa vụ mà không cần mô hình học sâu. Một forecast tuyến tính có thể đủ để cảnh báo disk sắp đầy nếu tốc độ tăng gần đây ổn định. Chỉ dùng mô hình nhiều biến khi quan hệ giữa các tín hiệu mang lại thông tin mà baseline đơn giản không nắm bắt được.

## 7. Kiểm tra dữ liệu trước khi tin vào mô hình

Mô hình chỉ đáng tin khi dữ liệu đầu vào đại diện cho trạng thái bình thường và được thu thập nhất quán. Trước khi huấn luyện hoặc bật anomaly alert, kiểm tra:

- **Độ đầy đủ:** missing samples, scrape failure, metric reset và khoảng thời gian mất telemetry.
- **Độ nhất quán:** đơn vị, label, sampling interval, timezone và định nghĩa metric có ổn định không.
- **Lịch sử đủ dài:** dữ liệu có bao phủ chu kỳ theo ngày/tuần/mùa vụ cần mô hình hóa không.
- **Nhãn sự kiện:** có biết thời điểm incident, deploy, maintenance, failover và chiến dịch lớn không.
- **Rò rỉ dữ liệu:** feature có vô tình chứa kết quả sau thời điểm cần dự báo hoặc thông tin chỉ xuất hiện khi sự cố đã xảy ra không.
- **Thay đổi kiến trúc:** model có được cập nhật khi service, traffic mix, region hoặc dependency thay đổi không.

Không huấn luyện baseline bình thường bằng các giai đoạn sự cố kéo dài rồi coi chúng là hành vi chuẩn. Ngược lại, không loại bỏ mọi đỉnh metric: một số đỉnh là tải hợp lệ trong mùa cao điểm và mô hình cần học được tính mùa vụ đó. Ghi lại cách loại trừ hoặc gắn nhãn dữ liệu để có thể giải thích quyết định.

Mất telemetry cũng phải có cảnh báo riêng. Nếu detector không nhận được dữ liệu, “không phát hiện bất thường” không có nghĩa dịch vụ khỏe. Tách alert về pipeline metrics, freshness và missing samples khỏi kết quả anomaly của dịch vụ.

## 8. So sánh phương pháp bằng tiêu chí vận hành

Không chọn mô hình chỉ bằng độ chính xác tổng thể trên tập dữ liệu. Cần đánh giá theo những gì đội trực thực sự trải nghiệm:

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Precision của alert | Trong các lần cảnh báo, bao nhiêu lần thực sự cần hành động? |
| Recall sự cố | Bao nhiêu sự cố có ảnh hưởng đã được phát hiện? |
| Detection delay | Từ lúc tác động bắt đầu đến lúc notification tới owner mất bao lâu? |
| False pages | Có bao nhiêu page nhầm trên mỗi dịch vụ/tuần hoặc mỗi ca trực? |
| Suppression/missed impact | Có trường hợp nào mô hình hoặc rule làm mất tín hiệu cần page không? |
| Explainability | Người trực có thể hiểu vì sao alert firing và bước kiểm chứng đầu tiên là gì không? |
| Stability | Ngưỡng hoặc score có dao động mạnh khi dữ liệu thay đổi nhỏ không? |
| Maintenance cost | Cần bao nhiêu công sức cập nhật rule, dữ liệu, model, dependency và runbook? |
| Operational failure mode | Điều gì xảy ra khi detector chậm, mất dữ liệu, lỗi hoặc trả kết quả không hợp lệ? |

Với cảnh báo page, một false negative có thể gây tác động lớn hơn false positive. Với cảnh báo capacity dài hạn, false positive có thể chấp nhận nếu ticket được review trước khi hành động. Trọng số đánh giá phải phản ánh mức độ nghiêm trọng và kênh thông báo. Không gộp page, ticket và dashboard warning thành một tỷ lệ lỗi duy nhất.

Đặt mô hình mới cạnh rule hiện tại và phát kết quả ở shadow mode trong một khoảng thời gian đủ đại diện. So sánh những sự cố đã biết, các giai đoạn tải bình thường, deploy, failover và thời gian cao điểm. Ghi nhận trường hợp mô hình phát hiện sớm hơn, cảnh báo nhầm, bỏ sót hoặc khó giải thích. Chỉ chuyển sang gửi notification khi có bằng chứng cải thiện và có cách quay lại rule đã kiểm chứng.

## 9. Quy trình quyết định mức độ phức tạp

Có thể áp dụng quy trình sau cho mỗi alert mới hoặc alert đang gây nhiễu:

```mermaid
flowchart TD
    A[Xác định hành động và impact cần phát hiện] --> B{Có giới hạn/SLO rõ ràng?}
    B -->|Có| C[Thử ngưỡng tĩnh hoặc SLO burn-rate]
    B -->|Không| D{Có baseline ổn định, đủ dữ liệu?}
    D -->|Có| E[Thử baseline hoặc forecast đơn giản]
    D -->|Không| F[Thu thập dữ liệu và dùng tín hiệu an toàn thay thế]
    C --> G[Đo false page, recall và detection delay]
    E --> G
    F --> G
    G --> H{Quy tắc đáp ứng yêu cầu?}
    H -->|Có| I[Giữ phương pháp đơn giản và vận hành]
    H -->|Không| J[Phân tích nguyên nhân thất bại]
    J --> K{Độ phức tạp bổ sung giải quyết được vấn đề?}
    K -->|Có| L[Thử mô hình trong shadow mode]
    K -->|Chưa rõ| M[Sửa chất lượng dữ liệu hoặc định nghĩa alert]
    L --> N[So sánh, review và đặt rollback]
    M --> G
    N --> G
```

Quy trình này tránh nâng cấp mô hình trước khi biết nguyên nhân của alert kém chất lượng. Nhiều vấn đề xuất phát từ label không chuẩn, cửa sổ đánh giá sai, thiếu volume guard, scrape interval không phù hợp hoặc runbook không rõ; thay detector không sửa được những lỗi đó.

## 10. Ví dụ: chọn ngưỡng đơn giản cho API và mô hình cho tải mùa vụ

### Trường hợp A: API có SLO rõ

API checkout có SLO availability 99,9%, traffic đủ lớn và metric request được thu thập ổn định. Đội muốn page khi error budget bị tiêu thụ quá nhanh. Một rule multi-window burn-rate cùng `for` ngắn, owner và runbook rõ ràng là đủ. Mô hình anomaly trên hàng chục metric không đem lại lợi ích rõ nếu SLO đã định nghĩa chính xác điều kiện cần phản ứng.

Đội kiểm thử rule với traffic bình thường, lỗi tăng ngắn, sự cố kéo dài và trường hợp request volume thấp. Nếu alert firing đúng và detection delay đáp ứng mục tiêu, giữ rule đó. Theo dõi lại khi SLO, traffic mix hoặc kiến trúc thay đổi.

### Trường hợp B: capacity thay đổi theo mùa vụ

Một hệ thống xử lý batch có tải tăng theo ngày trong tuần và chiến dịch cuối tháng. Ngưỡng CPU cố định tạo nhiều warning trong các đợt batch hợp lệ, nhưng đôi khi không phát hiện bất thường khi tải ngày thường tăng bất ngờ. Đội có đủ lịch sử metric sạch và lịch batch đã biết.

Trước hết, có thể thử baseline theo cùng giờ/ngày trong tuần, so sánh median và độ phân tán. Nếu lịch sử cho thấy nhiều mùa vụ tương tác hoặc tải phụ thuộc nhiều yếu tố, thử mô hình seasonal/anomaly trong shadow mode. Kết quả anomaly nên tạo cảnh báo điều tra hoặc ticket lúc đầu; chỉ nâng thành page khi đã chứng minh nó dự báo được nguy cơ ảnh hưởng SLO với false page ở mức chấp nhận được.

### Trường hợp C: dự báo filesystem sắp đầy

Filesystem tăng dung lượng khá đều do log. Một rule `predict_linear` hoặc phép tính thời gian tới khi chạm ngưỡng có thể dự báo sớm mà không cần model riêng. Cần lọc filesystem tạm thời, mount point không liên quan, xử lý metric reset và chỉ cảnh báo khi có đủ mẫu. Nếu workload thay đổi đột ngột theo batch, dự báo phải được coi là tín hiệu sớm để kiểm tra chứ không phải cam kết chính xác về thời điểm đầy.

Ba trường hợp trên cho thấy phương pháp phù hợp phụ thuộc vào mục tiêu: phát hiện vi phạm SLO, hiểu mùa vụ hay dự báo thời gian tới giới hạn. Không có một detector tốt nhất cho mọi loại tín hiệu.

## 11. Đưa mô hình phức tạp vào vận hành có kiểm soát

Khi bằng chứng cho thấy cần mô hình phức tạp, hãy triển khai theo từng bước:

1. **Giữ rule hiện tại làm mốc so sánh.** Ghi lại false page, sự cố bị bỏ sót và detection delay.
2. **Xác định phạm vi model.** Nêu rõ metric, service, region, tần suất dự đoán, output và hành động được phép.
3. **Kiểm tra dữ liệu và phiên bản.** Theo dõi freshness, missing data, feature version, model version và chất lượng đầu vào.
4. **Chạy shadow mode.** Tính score nhưng chưa gửi page; so sánh với incident thật và rule hiện tại.
5. **Đặt ngưỡng score có ý nghĩa.** Xác định score nào tạo warning, ticket hay page; dùng thời gian duy trì hoặc nhiều tín hiệu xác nhận khi phù hợp.
6. **Giám sát chính detector.** Cảnh báo khi pipeline dữ liệu trễ, model lỗi, score không được cập nhật hoặc phân phối đầu vào drift.
7. **Chuẩn bị fallback và rollback.** Nếu model không có dữ liệu hoặc kết quả không hợp lệ, chuyển về rule an toàn đã kiểm chứng hoặc báo lỗi telemetry rõ ràng.
8. **Review định kỳ.** Đánh giá lại sau thay đổi traffic, deploy, dependency, vùng, mùa vụ và SLO.

Không để model tự động thực hiện hành động phá hủy hoặc thay đổi capacity lớn chỉ dựa trên một score chưa được xác minh. Tự động hóa cần có giới hạn, điều kiện bảo vệ và đường rollback tương xứng với mức rủi ro.

## 12. Checklist chọn phương pháp cho một alert

- [ ] Hành động, owner và mức độ ảnh hưởng cần phát hiện đã được xác định.
- [ ] Đã kiểm tra có giới hạn kỹ thuật hoặc SLO rõ ràng để dùng ngưỡng đơn giản.
- [ ] Đã xem xét `for`, volume guard, cửa sổ đánh giá và hysteresis trước khi thêm model.
- [ ] Nếu cần baseline/forecast, đã có dữ liệu đủ dài, nhất quán và đại diện.
- [ ] Nếu dùng model phức tạp, đã nêu vấn đề cụ thể mà rule đơn giản không giải quyết được.
- [ ] Đã so sánh precision, recall, false pages, detection delay và chi phí bảo trì.
- [ ] Có shadow mode, fallback, giám sát chất lượng dữ liệu và rollback.
- [ ] Alert có severity, owner, dashboard, runbook và tiêu chí resolve rõ ràng.
- [ ] Đã kiểm thử với tải bình thường, sự cố, deploy, failover, volume thấp và mất telemetry.

## 13. Tiêu chí hoàn thành

Một quyết định chọn phương pháp cảnh báo đạt yêu cầu khi:

- Có lý do rõ ràng vì sao ngưỡng, baseline, forecast hoặc model được chọn.
- Độ phức tạp phù hợp với dữ liệu, mức ổn định của tín hiệu và chi phí sai lệch.
- Ngưỡng và điều kiện firing/resolved có thể giải thích, kiểm thử và review.
- Chất lượng được đo bằng tác động tới người trực và khả năng phát hiện sự cố, không chỉ bằng điểm số offline.
- Mô hình phức tạp có giám sát dữ liệu, drift, fallback và rollback.
- Cảnh báo tiếp tục gắn với SLO, owner và hành động vận hành cụ thể.

Quy tắc đơn giản là lựa chọn đúng khi nó phát hiện điều cần biết một cách đáng tin cậy và dễ vận hành. Mô hình phức tạp chỉ đáng dùng khi giải quyết được một giới hạn đã quan sát, với lợi ích lớn hơn chi phí dữ liệu và bảo trì. Chọn mức độ phức tạp tối thiểu đáp ứng yêu cầu giúp hệ thống cảnh báo dễ hiểu, dễ kiểm chứng và đáng tin hơn trong lúc sự cố xảy ra.
