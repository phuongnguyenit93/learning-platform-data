# Kết hợp ngưỡng thích nghi với giới hạn tác động cố định

Một chỉ số vượt xa mức bình thường chưa chắc là sự cố cần page. Lưu lượng tăng gấp ba lần có thể hoàn toàn bình thường trong giờ cao điểm; ngược lại, độ trễ chỉ tăng nhẹ so với baseline nhưng đã vượt giới hạn SLO vẫn có thể làm người dùng gặp lỗi. Ngưỡng thích nghi giúp nhận ra hành vi bất thường theo bối cảnh, còn giới hạn cố định bảo vệ các mục tiêu và ranh giới tác động mà hệ thống không được phép vượt qua.

Trong **DEVOPS_ALERTING_STRATEGY**, hai loại ngưỡng cần phối hợp để tạo cảnh báo có thể hành động dựa trên sức khỏe dịch vụ, SLO và tác động người dùng. Bài này hướng dẫn xây baseline thích nghi, giới hạn mô hình bằng guardrail cố định, kết hợp điều kiện bất thường với mức ảnh hưởng tối thiểu, bảo vệ baseline khỏi bị sự cố làm sai lệch và kiểm thử chính sách trước khi đưa vào production.

## 1. Vì sao cần kết hợp hai loại ngưỡng

Ngưỡng cố định là một giá trị được cấu hình trước, ví dụ p95 latency lớn hơn 800 ms, error ratio vượt 2% hoặc disk usage vượt 90%. Nó dễ giải thích và phù hợp với SLO, SLA, capacity limit hoặc ranh giới an toàn. Tuy nhiên, một giá trị cố định có thể quá nhạy trong bối cảnh này và quá lỏng trong bối cảnh khác.

Ngưỡng thích nghi được tính từ hành vi quan sát được của hệ thống, chẳng hạn baseline theo giờ trong ngày, ngày trong tuần hoặc xu hướng gần đây. Nó giúp nhận ra thay đổi bất thường mà một ngưỡng cố định khó mô tả. Nhưng nếu chỉ dựa vào baseline, mô hình có thể học theo một giai đoạn bất thường, tạo cảnh báo khi thay đổi vô hại hoặc bỏ lỡ suy giảm kéo dài.

| Loại ngưỡng | Điểm mạnh | Rủi ro nếu dùng riêng |
|---|---|---|
| Cố định | Rõ ràng, ổn định, gắn trực tiếp với SLO hoặc giới hạn kỹ thuật | Không thích ứng với mùa vụ, traffic và khác biệt giữa dịch vụ |
| Thích nghi | Phản ánh hành vi theo thời gian và bối cảnh | Có thể bị nhiễu, học theo incident hoặc trôi xa mức chấp nhận |
| Kết hợp | Vừa phát hiện bất thường vừa bảo vệ giới hạn tác động | Cần định nghĩa rõ logic kết hợp và kiểm thử các trường hợp biên |

Mục tiêu không phải thay thế một loại ngưỡng bằng loại kia. Ngưỡng thích nghi phát hiện sự lệch khỏi hành vi dự kiến; giới hạn cố định xác định mức tác động hoặc ranh giới không được vượt qua.

## 2. Phân biệt baseline, threshold và guardrail

Ba khái niệm cần được tách rõ:

- **Baseline:** mô tả mức hoặc phạm vi hành vi bình thường của metric trong một bối cảnh xác định.
- **Adaptive threshold:** ranh giới được tính từ baseline và độ biến động, dùng để phát hiện một quan sát bất thường.
- **Fixed guardrail:** giới hạn được đặt theo SLO, SLA, capacity, an toàn hoặc mức tác động tối thiểu.

Ví dụ với p95 latency:

- Baseline p95 vào giờ thấp điểm có thể là 120 ms.
- Adaptive upper threshold có thể là 220 ms dựa trên biến động lịch sử.
- Fixed SLO limit có thể là 500 ms.
- Fixed impact floor có thể yêu cầu error ratio lớn hơn 1% hoặc số request lỗi vượt một mức tối thiểu trước khi page.

Một metric vượt adaptive threshold nhưng vẫn thấp hơn SLO limit có thể là bất thường cần theo dõi hoặc ticket. Nếu metric vượt fixed SLO limit, đây là một điều kiện độc lập cần xử lý theo chính sách dịch vụ, ngay cả khi baseline gần đây đã tăng.

Không dùng baseline như định nghĩa của “khỏe mạnh”. Baseline chỉ mô tả những gì đã quan sát; SLO và guardrail thể hiện điều gì được chấp nhận.

## 3. Xác định metric nào phù hợp với ngưỡng thích nghi

Ngưỡng thích nghi hữu ích khi metric có mẫu hành vi lặp lại hoặc có mức nền thay đổi theo tải. Một số ví dụ:

- Request rate thay đổi theo giờ trong ngày và ngày trong tuần.
- Queue depth tăng vào các khung giờ xử lý batch.
- CPU utilization tăng theo lịch tải.
- Latency có chu kỳ theo traffic hoặc thời điểm đồng bộ dữ liệu.
- Số kết nối đồng thời biến động theo hoạt động người dùng.

Một số metric thường cần giới hạn cố định hoặc policy trực tiếp:

- SLO latency/error/availability.
- Disk hoặc memory gần giới hạn tài nguyên.
- Certificate sắp hết hạn.
- Backup age vượt RPO.
- RTO bị vượt trong restore test.
- Số replica healthy thấp hơn mức tối thiểu.
- Mức tiêu thụ error budget vượt giới hạn đã thống nhất.

Không phải mọi metric đều cần mô hình thích nghi. Với một ranh giới có ý nghĩa an toàn hoặc hợp đồng, giữ ngưỡng cố định làm điều kiện chính. Có thể dùng baseline để cảnh báo sớm trước khi chạm giới hạn.

## 4. Chọn baseline có xét mùa vụ

Một baseline tốt phải so sánh những khoảng thời gian tương đồng. So sánh traffic lúc 02:00 với 14:00 có thể tạo anomaly giả nếu hệ thống có chu kỳ ngày đêm.

| Chiều | Ví dụ | Cách so sánh |
|---|---|---|
| Giờ trong ngày | Traffic tăng vào giờ làm việc | So với cùng khung giờ ở các ngày tương đương |
| Ngày trong tuần | Ngày làm việc khác cuối tuần | Dùng baseline riêng theo thứ trong tuần |
| Ngày trong tháng | Batch hoặc đối soát cuối tháng | Đánh dấu lịch nghiệp vụ hoặc mùa vụ định kỳ |
| Sự kiện đã biết | Flash sale, campaign, kỳ chốt dữ liệu | Dùng lịch sự kiện đã phê duyệt hoặc policy riêng |
| Region | Múi giờ và hành vi traffic khác nhau | Tính baseline theo region khi đủ dữ liệu |

Không nên chia baseline theo quá nhiều nhãn. Nếu mỗi pod, customer hoặc request có một baseline riêng, dữ liệu có thể quá ít và cardinality tăng cao. Hãy chọn chiều có ý nghĩa vận hành như service, environment, region hoặc route đã chuẩn hóa.

Khi chưa có đủ lịch sử, dùng fixed threshold hoặc baseline đơn giản có kiểm soát. Không để mô hình đưa ra ngưỡng có vẻ chính xác nhưng dựa trên vài điểm dữ liệu.

## 5. Tính ngưỡng thích nghi từ dữ liệu lịch sử

Có nhiều cách xây adaptive threshold. Lựa chọn phụ thuộc phân phối metric, mùa vụ và mức độ giải thích cần thiết.

### Trung vị và độ lệch tuyệt đối trung vị

Với dữ liệu ít bị ảnh hưởng bởi outlier, có thể dùng median và MAD (Median Absolute Deviation):

\[
MAD = median(|x_i - median(x)|)
\]

Một upper threshold có thể được xây từ:

\[
T_{adaptive} = median(x) + k \times 1.4826 \times MAD
\]

Hệ số 1.4826 thường dùng để quy đổi MAD thành ước lượng độ lệch chuẩn tương đương khi dữ liệu gần phân phối chuẩn. Hệ số \(k\) phải được chọn và hiệu chỉnh theo false positive, false negative và mức độ rủi ro; không có một giá trị đúng cho mọi metric.

### Phân vị (quantile)

Có thể dùng phân vị cao của lịch sử tương đồng, chẳng hạn p95 hoặc p99. Cách này phù hợp khi phân phối lệch và không gần chuẩn. Cần đủ số mẫu và tránh dùng cửa sổ lịch sử chứa nhiều incident.

### Dự báo theo chuỗi thời gian

Một mô hình dự báo có thể tạo khoảng dự đoán theo giờ/ngày và so sánh quan sát hiện tại với khoảng đó. Cần theo dõi prediction error, độ mới của mô hình và độ phủ của khoảng dự đoán.

Dù chọn phương pháp nào, hãy lưu cả baseline, threshold, model version và thời điểm tính. Điều đó giúp người trực hiểu tại sao alert firing và cho phép tái hiện quyết định.

## 6. Giới hạn ngưỡng thích nghi bằng min/max cố định

Một mô hình có thể đưa ra ngưỡng quá thấp trong giai đoạn ít traffic hoặc quá cao sau một giai đoạn suy giảm kéo dài. Có thể giới hạn giá trị threshold được phép dùng bằng một sàn và một trần cố định.

Với metric có ranh giới trên:

\[
T_{effective} = min(max(T_{adaptive}, T_{floor}), T_{ceiling})
\]

Trong đó:

- \(T_{floor}\) là ngưỡng tối thiểu, tránh threshold quá nhạy khi baseline rất thấp.
- \(T_{ceiling}\) là ngưỡng tối đa, ngăn threshold trôi lên cao đến mức che giấu sự cố.
- \(T_{adaptive}\) là giá trị mô hình đề xuất.
- \(T_{floor}\) phải nhỏ hơn hoặc bằng \(T_{ceiling}\).

Ví dụ, mô hình dự báo CPU threshold là 96%, nhưng policy không cho phép threshold vượt 85%. Ngưỡng hiệu lực sẽ bị giới hạn ở 85%. Nếu mô hình đề xuất 12% trong giờ rất yên tĩnh nhưng policy không muốn alert dưới 30%, ngưỡng hiệu lực sẽ là 30%.

Guardrail này giới hạn quyết định của mô hình. Nó không thay thế fixed impact limit như SLO latency hoặc error budget; hai loại giới hạn có thể cùng tồn tại.

## 7. Kết hợp anomaly với mức tác động tối thiểu

Một anomaly không nhất thiết gây tác động cho người dùng. Ví dụ request rate tăng gấp đôi có thể là campaign hợp lệ, còn latency tăng 20% ở một route ít traffic có thể chưa cần page.

Một mẫu kết hợp hữu ích là:

\[
Alert = Anomaly \land ImpactFloor
\]

Trong đó:

- Anomaly cho biết metric lệch đáng kể khỏi baseline thích nghi.
- ImpactFloor yêu cầu có bằng chứng tác động tối thiểu, như error ratio, số request lỗi, latency hoặc SLO burn.

Ví dụ: page khi error ratio vượt 2%, request volume lớn hơn 10 request/giây và metric vượt adaptive error baseline. Các giá trị này chỉ minh họa; cần chọn theo traffic và SLO của dịch vụ.

Cách này giảm page do biến động vô hại nhưng vẫn phát hiện suy giảm có tác động. Cần cẩn thận với dịch vụ ít traffic: một số nghiệp vụ hiếm nhưng quan trọng có thể bị bỏ sót nếu volume floor quá cao. Với các hành trình đó, dùng synthetic transaction hoặc điều kiện nghiệp vụ riêng.

## 8. Kết hợp anomaly với hard limit cố định

Một hard limit có thể cần kích hoạt độc lập với baseline. Nếu p95 latency vượt giới hạn SLO hoặc disk usage chạm mức có nguy cơ làm hệ thống ngừng ghi, không nên chờ anomaly detector xác nhận.

Một chính sách tổng quát:

\[
Alert = HardLimit \lor (AdaptiveAnomaly \land ImpactFloor)
\]

- HardLimit bảo vệ ranh giới cố định có ý nghĩa rõ ràng.
- AdaptiveAnomaly phát hiện thay đổi bất thường theo baseline.
- ImpactFloor lọc các anomaly chưa có tác động đủ lớn.

Ví dụ:
- Page nếu p95 latency vượt 1 giây liên tục 3 phút.
- Page nếu latency vượt adaptive threshold và error ratio vượt 2% với traffic đủ lớn.
- Tạo ticket nếu chỉ adaptive threshold bị vượt nhưng SLO và người dùng chưa bị ảnh hưởng.

Nên dùng alert rule riêng cho hard limit và anomaly để giữ severity, summary và runbook khác nhau. Nếu gộp trong một rule OR, cần đảm bảo người nhận biết nhánh điều kiện nào đã kích hoạt.

## 9. Ví dụ chính sách cho latency

Giả sử một API có:
- Adaptive upper threshold được tính từ baseline theo cùng giờ và region.
- Fixed latency SLO limit là 800 ms.
- Error ratio impact floor là 2%.
- Minimum request rate là 10 request/giây.

Chính sách có thể là:

| Điều kiện | Phản ứng |
|---|---|
| p95 vượt adaptive threshold, error ratio thấp và traffic bình thường | Ghi nhận anomaly hoặc tạo ticket |
| p95 vượt adaptive threshold, error ratio trên 2%, traffic đủ lớn | Page owner theo SLO impact policy |
| p95 vượt 800 ms trong cửa sổ xác nhận | Page theo hard SLO limit |
| p95 tăng nhưng synthetic user journey vẫn đạt và error ratio ổn định | Điều tra/ticket, chưa page |
| Adaptive threshold vượt trần cấu hình | Kiểm tra model drift và cảnh báo chất lượng mô hình |

Không nên coi một ngưỡng latency cố định giống nhau cho mọi endpoint. Một API đồng bộ người dùng có thể cần giới hạn chặt hơn một tác vụ batch. Dùng SLO theo route hoặc service tier khi có ý nghĩa, nhưng giữ số chiều baseline ở mức đủ dữ liệu.

## 10. Ví dụ chính sách cho error rate và traffic

Error ratio thường không ổn định khi request volume thấp. Một lỗi trên hai request tạo tỷ lệ 50%, nhưng chưa chắc là sự cố diện rộng. Ngược lại, một tỷ lệ lỗi 1% trên hàng chục nghìn request có thể tạo lượng request lỗi rất lớn.

Nên kết hợp:

- Adaptive threshold của error ratio hoặc error count.
- Fixed error ratio limit theo SLO.
- Minimum sample volume để tỷ lệ có ý nghĩa.
- Absolute error count hoặc số người dùng/transaction bị ảnh hưởng khi cần.
- Error budget burn để đánh giá tốc độ tiêu thụ budget.

Ví dụ bảng quyết định:

| Tín hiệu | Điều kiện bổ sung | Hành động |
|---|---|---|
| Error ratio anomaly | Volume rất thấp | Theo dõi hoặc synthetic check |
| Error ratio anomaly | Volume đủ lớn và error count tăng | Ticket hoặc page theo mức tác động |
| Error ratio vượt SLO limit | Duy trì qua cửa sổ xác nhận | Page |
| Traffic tăng bất thường | SLI vẫn khỏe, không có saturation | Ghi nhận anomaly, không tự động page |
| Traffic tăng và saturation/error tăng | Capacity hoặc SLO bị ảnh hưởng | Page đội sở hữu |

Đối với giao dịch hiếm nhưng có ý nghĩa cao, volume floor có thể không phù hợp. Hãy dùng điều kiện nghiệp vụ như một giao dịch quan trọng thất bại, synthetic probe hoặc cảnh báo theo event thay vì dựa vào tỷ lệ thống kê trên mẫu quá nhỏ.

## 11. Ví dụ PromQL với threshold đã được tính sẵn

Prometheus không tự tạo một baseline mùa vụ phức tạp chỉ bằng một biểu thức đơn giản. Trong triển khai thực tế, mô hình hoặc pipeline phân tích có thể xuất các recording metric như:

~~~text
service:latency_p95_seconds:adaptive_upper
service:latency_p95_seconds:hard_limit
service:request_error_ratio:rate5m
service:request_rate:rate5m
service:latency_p95_seconds:observed
~~~

Các metric này cần cùng bộ nhãn ổn định, ví dụ service, environment, region và route. Tên metric là quy ước minh họa; phải xác nhận metric thực tế trước khi triển khai.

Ví dụ alert khi latency bất thường và có tác động:

~~~yaml
groups:
  - name: adaptive-latency-alerts
    rules:
      - alert: LatencyAdaptiveAnomalyWithImpact
        expr: |
          (
            service:latency_p95_seconds:observed
            >
            on (service, environment, region, route)
            service:latency_p95_seconds:adaptive_upper
          )
          and on (service, environment, region, route)
          (
            service:request_error_ratio:rate5m > 0.02
          )
          and on (service, environment, region, route)
          (
            service:request_rate:rate5m > 10
          )
        for: 5m
        labels:
          severity: page
          team: api-platform
        annotations:
          summary: "Latency bất thường kèm tác động người dùng"
          description: "p95 vượt baseline thích nghi, error ratio trên 2% và traffic đủ lớn."
          runbook_url: "https://runbooks.example/api/latency"
~~~

Alert riêng cho hard limit:

~~~yaml
- alert: LatencyFixedSloLimitBreached
  expr: |
    service:latency_p95_seconds:observed
    >
    on (service, environment, region, route)
    service:latency_p95_seconds:hard_limit
  for: 3m
  labels:
    severity: page
    team: api-platform
  annotations:
    summary: "Latency vượt giới hạn SLO cố định"
    description: "Kiểm tra route, dependency và saturation."
    runbook_url: "https://runbooks.example/api/latency"
~~~

Các biểu thức minh họa giả định metric đã được chuẩn hóa và có label set tương thích. Nếu label không khớp, phép toán vector có thể không trả kết quả. Kiểm tra expression browser và recording rule trước khi đưa vào production. Cần xác định rõ metric observed là p95 của cùng cửa sổ với metric threshold; không so sánh hai đại lượng có đơn vị hoặc phạm vi khác nhau.

## 12. Bảo vệ baseline khỏi bị incident làm nhiễm bẩn

Một rủi ro quan trọng của ngưỡng thích nghi là mô hình tiếp tục học dữ liệu trong lúc dịch vụ đang suy giảm. Nếu latency tăng dần trong nhiều ngày, baseline cũng tăng theo; ngưỡng thích nghi có thể dần chấp nhận tình trạng xấu như bình thường.

Đây là baseline contamination. Một số biện pháp bảo vệ:

- Không đưa khoảng thời gian alert đang firing vào tập huấn luyện.
- Loại trừ incident, maintenance và deployment bất thường đã được đánh dấu.
- Đặt độ trễ cập nhật để mô hình không học ngay các quan sát mới.
- Dùng robust statistics hoặc giới hạn tốc độ thay đổi threshold.
- Đóng băng baseline khi fixed guardrail bị vi phạm.
- Dùng dữ liệu đã được kiểm duyệt hoặc baseline phiên bản trước khi có incident.
- Theo dõi model drift và thay đổi threshold bất thường.
- Lưu phiên bản baseline để có thể rollback.

Không nên tự động coi mọi dữ liệu mới là hành vi bình thường. Mô hình cần có cơ chế xác nhận và giám sát chất lượng riêng.

## 13. Xử lý cold start và dữ liệu thiếu

Một dịch vụ mới, route mới hoặc region mới có thể chưa có đủ lịch sử để xây baseline. Khi đó không nên tạo adaptive threshold từ quá ít mẫu.

Chính sách cold start có thể là:

1. Dùng fixed threshold theo SLO hoặc policy dịch vụ.
2. Thu thập dữ liệu trong một khoảng thời gian đủ đại diện.
3. Kiểm tra mùa vụ và các sự kiện định kỳ.
4. Chạy adaptive threshold ở chế độ shadow để quan sát mà chưa page.
5. So sánh kết quả với incident thực tế và fixed guardrail.
6. Chỉ bật routing khi baseline có độ tin cậy phù hợp.

Nếu telemetry bị thiếu, không coi đó là metric bình thường hoặc tự động giảm threshold. Tạo alert riêng cho missing data, stale model output hoặc baseline không được cập nhật.

Với service ít traffic, synthetic monitoring có thể cung cấp tín hiệu ổn định hơn. Không ép một mô hình thống kê vào metric không có đủ mẫu.

## 14. Chọn cửa sổ đánh giá và thời gian xác nhận

Ngưỡng thích nghi phụ thuộc vào cửa sổ lịch sử và cửa sổ đánh giá hiện tại. Nếu cửa sổ quá ngắn, threshold dễ phản ứng với noise; nếu quá dài, mô hình chậm nhận ra thay đổi thật.

Cần phân biệt:

- **Training window:** khoảng dữ liệu lịch sử dùng để tính baseline.
- **Evaluation window:** khoảng dữ liệu dùng để tính metric hiện tại.
- **Seasonal window:** các điểm lịch sử tương đồng theo giờ/ngày/tuần.
- **For duration:** thời gian điều kiện phải liên tục đúng trước khi alert firing.
- **Refresh interval:** tần suất cập nhật baseline/threshold.

Ví dụ, latency có thể được tính p95 trên 5 phút, baseline so sánh với cùng khung giờ trong vài tuần gần nhất, threshold cập nhật mỗi giờ và alert yêu cầu điều kiện tồn tại 5 phút. Các giá trị này chỉ minh họa; cần cân bằng độ trễ phát hiện với độ nhiễu.

Không để training window tự bao gồm cả khoảng thời gian hiện tại theo cách khiến anomaly bị hấp thụ ngay lập tức. Cần có khoảng trễ hoặc loại trừ các mẫu mới nhất theo thiết kế mô hình.

## 15. Kết hợp ngưỡng thích nghi với SLO và error budget

SLO là một guardrail cố định theo mục tiêu chất lượng dịch vụ. Adaptive threshold có thể phát hiện sự thay đổi sớm hơn, nhưng không được phép làm thay đổi SLO.

Ví dụ:
- SLO availability là 99,9%.
- Error budget được tính từ mục tiêu và cửa sổ SLO.
- Adaptive anomaly phát hiện error ratio tăng cao so với baseline giờ tương ứng.
- Fixed burn-rate policy xác định khi nào error budget đang bị tiêu thụ quá nhanh.

Có thể thiết kế hai nhánh:
- Page khi burn rate vượt ngưỡng SLO đã quy định, bất kể baseline thích nghi.
- Ticket hoặc cảnh báo sớm khi anomaly xuất hiện nhưng burn rate chưa đến mức cần page.

Không dùng baseline thích nghi để nới SLO hoặc tự động thay đổi mục tiêu reliability. Nếu muốn thay đổi SLO, đó là quyết định sản phẩm/vận hành có review, không phải hành vi tự học của alert model.

## 16. Phân loại severity theo cách kết hợp ngưỡng

Cùng một anomaly có thể dẫn đến mức phản hồi khác nhau tùy fixed guardrail và tác động.

| Điều kiện | Severity gợi ý | Hành động |
|---|---|---|
| Adaptive anomaly đơn lẻ, chưa có tác động | Info hoặc ticket | Theo dõi và xác minh baseline |
| Adaptive anomaly kèm impact floor | Ticket hoặc page theo SLO | Điều tra theo owner |
| Fixed SLO limit bị vượt | Page theo chính sách dịch vụ | Khắc phục tác động |
| Hard safety/capacity limit bị vượt | Page/incident | Giảm thiểu ngay |
| Baseline drift hoặc model output bất thường | Ticket cho owner của alert model | Kiểm tra chất lượng mô hình |
| Metric hoặc baseline mất dữ liệu | Alert telemetry | Khôi phục khả năng giám sát |

Không nên để một metric severity thay đổi liên tục theo mỗi lần baseline refresh. Dùng các mức phản hồi có quy tắc rõ ràng, có hysteresis hoặc thời gian xác nhận khi cần.

## 17. Runbook khi ngưỡng thích nghi và giới hạn cố định bất đồng

Có thể xảy ra các tình huống:

- Adaptive threshold bị vượt nhưng fixed SLO vẫn đạt.
- Fixed SLO bị vượt dù adaptive threshold chưa bị vượt.
- Adaptive threshold tăng dần trong khi fixed ceiling giữ nguyên.
- Baseline không có dữ liệu hoặc model stale.
- Metric hiện tại nằm dưới ngưỡng nhưng error budget burn đang tăng.

Runbook nên hướng dẫn:

1. Xác định alert được kích hoạt từ adaptive branch hay fixed guardrail.
2. Kiểm tra metric observed, baseline, threshold, model version và thời điểm refresh.
3. Đối chiếu SLI, error budget, traffic volume và synthetic probe.
4. Kiểm tra deployment, maintenance, campaign hoặc sự kiện nghiệp vụ gần đây.
5. Xác minh baseline có chứa dữ liệu incident hoặc dữ liệu bất thường không.
6. Nếu fixed guardrail bị vượt, xử lý theo SLO/runbook ngay cả khi model không báo anomaly.
7. Nếu chỉ adaptive anomaly firing, xác minh tác động và tạo ticket/điều tra theo policy.
8. Nếu model stale hoặc drift, chuyển sang fixed threshold đã phê duyệt và báo owner của pipeline.
9. Sau khi khắc phục, kiểm tra baseline có cần rebuild hoặc loại trừ giai đoạn incident không.
10. Ghi lại quyết định, bằng chứng và thay đổi threshold để review.

Không tăng ngưỡng chỉ để làm alert im lặng khi chưa xác định nguyên nhân. Mọi thay đổi fixed limit hoặc baseline policy cần có owner, review và khả năng rollback.

## 18. Kiểm thử chính sách kết hợp trước khi triển khai

Kiểm thử cần bao gồm cả dữ liệu bình thường theo mùa vụ, anomaly không gây tác động và sự cố vượt fixed limit.

| Kịch bản | Adaptive threshold | Fixed guardrail | Kết quả mong đợi |
|---|---|---|---|
| Traffic tăng theo giờ cao điểm bình thường | Baseline cũng tăng theo | SLO vẫn đạt | Không page |
| Latency tăng bất thường nhưng error ratio thấp | Bị vượt | Impact floor chưa đạt | Theo dõi hoặc ticket |
| Latency anomaly và error ratio/volume vượt floor | Bị vượt | Impact floor đạt | Page theo policy |
| Latency vượt hard SLO limit nhưng baseline cao | Chưa bị vượt | Hard limit bị vượt | Page độc lập |
| Baseline đề xuất threshold cao hơn ceiling | Bị giới hạn ở ceiling | Ceiling được giữ | Không che suy giảm vượt ceiling |
| Baseline đề xuất threshold quá thấp | Được nâng lên floor | Floor được giữ | Tránh noise do baseline thấp |
| Service mới chưa đủ lịch sử | Không đáng tin cậy | Fixed fallback hoạt động | Không dùng adaptive để page |
| Incident kéo dài làm baseline tăng | Baseline bị đóng băng/loại trừ dữ liệu | Hard limit vẫn hoạt động | Không học theo incident |
| Telemetry hoặc model output mất | Không có threshold hợp lệ | Fixed fallback vẫn có | Alert missing data/model |
| Metric bất thường nhưng traffic quá thấp | Có anomaly | Volume floor không đạt | Không page trừ synthetic/business rule |
| Error budget burn nhanh dù baseline bình thường | Có thể không anomaly | SLO burn guardrail đạt | Page theo SLO |
| Threshold model thay đổi đột ngột | Drift được phát hiện | Guardrail không đổi | Ticket model owner |

Nên dùng dữ liệu lịch sử đã gắn nhãn incident và khoảng thời gian bình thường để đánh giá false positive/false negative. Chạy shadow mode trước khi bật page; so sánh alert dự kiến với sự cố thật và quyết định của người trực.

## 19. Theo dõi chất lượng của ngưỡng thích nghi

Ngưỡng thích nghi cũng cần được giám sát như một thành phần production. Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Threshold value | Giá trị ngưỡng được mô hình xuất ra |
| Baseline freshness | Thời gian kể từ lần cập nhật baseline gần nhất |
| Prediction error | Mức sai lệch giữa dự báo và quan sát |
| Threshold drift | Tốc độ thay đổi threshold theo thời gian |
| Model coverage | Tỷ lệ service/route có baseline đủ dữ liệu |
| Anomaly rate | Tần suất metric vượt adaptive threshold |
| Actionable anomaly ratio | Tỷ lệ anomaly dẫn đến điều tra/hành động có ích |
| Guardrail breach count | Số lần fixed SLO/capacity limit bị vượt |
| False positive/negative review | Kết quả review theo incident và phản hồi người trực |

Nếu threshold tăng liên tục, cần xem liệu baseline đang học theo suy giảm hay workload thực sự thay đổi. Nếu anomaly rate tăng mạnh sau khi đổi model, cần kiểm tra version, dữ liệu và seasonal features.

Không để chính metric threshold tự tạo một vòng lặp điều chỉnh không có kiểm soát. Mọi thay đổi model và guardrail nên có version, audit trail và rollback.

## 20. Checklist trước khi đưa ngưỡng kết hợp vào vận hành

- [ ] Đã phân biệt baseline, adaptive threshold và fixed guardrail.
- [ ] Metric được chọn có đủ dữ liệu và có hành vi mùa vụ phù hợp.
- [ ] Baseline so sánh các khoảng thời gian tương đồng.
- [ ] Phương pháp thống kê, training window và refresh interval được ghi rõ.
- [ ] Adaptive threshold có floor/ceiling cố định nếu cần.
- [ ] SLO, SLA và hard safety limit vẫn có nhánh cảnh báo độc lập.
- [ ] Impact floor có volume guard phù hợp và không bỏ sót nghiệp vụ ít traffic.
- [ ] Logic AND/OR giữa anomaly và impact được tài liệu hóa.
- [ ] Baseline loại trừ incident, maintenance và dữ liệu bất thường đã biết.
- [ ] Có cold-start fallback và cảnh báo missing/stale model.
- [ ] Alert có owner, severity, runbook và bằng chứng metric.
- [ ] Đã kiểm tra vector matching, label set và đơn vị metric.
- [ ] Đã chạy shadow mode và đánh giá false positive/false negative.
- [ ] Có giám sát threshold drift, prediction error và model coverage.
- [ ] Có version, review và rollback cho model cùng guardrail.
- [ ] Đã kiểm thử các trường hợp anomaly-only, hard-limit-only, cả hai cùng đúng và telemetry thiếu.

Kết hợp ngưỡng thích nghi với giới hạn tác động cố định giúp cảnh báo vừa nhạy với thay đổi theo bối cảnh vừa giữ nguyên các mục tiêu reliability đã cam kết. Baseline giúp nhận ra điều bất thường; SLO, hard limit và impact floor quyết định khi nào sự bất thường cần hành động. Khi mô hình được giới hạn, bảo vệ khỏi dữ liệu incident và kiểm thử cùng các tình huống biên, cảnh báo sẽ ít nhiễu hơn mà không làm suy yếu khả năng phát hiện sự cố nghiêm trọng.
