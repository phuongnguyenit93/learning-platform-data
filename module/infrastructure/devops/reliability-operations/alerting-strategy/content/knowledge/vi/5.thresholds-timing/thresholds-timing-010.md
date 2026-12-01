# Xác nhận điều kiện kết thúc thay vì phục hồi quá sớm

Một cảnh báo chuyển sang trạng thái resolved khi điều kiện kích hoạt không còn đúng theo logic của hệ thống. Nhưng điều đó chưa chắc có nghĩa dịch vụ đã phục hồi ổn định. Metric có thể giảm dưới ngưỡng trong một vài lần scrape rồi tăng trở lại; một dependency có thể vừa đáp ứng tạm thời; dữ liệu có thể ngừng cập nhật khiến biểu thức không còn trả về chuỗi thời gian. Nếu đóng cảnh báo ngay ở thời điểm đầu tiên điều kiện biến mất, đội trực có thể bỏ lỡ một sự cố vẫn đang diễn ra.

Trong chiến lược cảnh báo vận hành DEVOPS_ALERTING_STRATEGY, điều kiện kết thúc cần được thiết kế có chủ đích như điều kiện kích hoạt. Cảnh báo nên chỉ được xem là phục hồi khi tín hiệu sức khỏe dịch vụ ổn định đủ lâu, dữ liệu quan sát còn mới, tác động tới người dùng đã giảm và những rủi ro quan trọng đã được kiểm tra. Điều này giúp hạn chế cảnh báo bật/tắt liên tục, tránh thông báo resolved sai thời điểm và giữ cho người trực có cùng cách hiểu về trạng thái dịch vụ.

Sau bài học này, bạn có thể:

- Phân biệt điều kiện hết kích hoạt với bằng chứng dịch vụ đã phục hồi.
- Thiết kế thời gian xác nhận phục hồi và vùng hysteresis.
- Hiểu vai trò khác nhau của for và keep_firing_for trong Prometheus.
- Xác minh dữ liệu mới, lưu lượng, SLI và tín hiệu tài nguyên trước khi kết thúc cảnh báo.
- Xử lý trường hợp phục hồi một phần, metric mất dữ liệu hoặc sự cố tái diễn.
- Viết checklist và kiểm thử cho cả thời điểm firing lẫn resolved.

## 1. Vì sao cảnh báo có thể resolved quá sớm?

Giả sử p95 latency của một API tăng trên 800 ms và rule phát cảnh báo. Đội trực khởi động lại một instance. Trong hai lần scrape tiếp theo, p95 giảm xuống 700 ms nên biểu thức không còn đúng. Cảnh báo được resolved. Nhưng traffic vẫn đang chuyển dần về instance vừa khởi động; sau một phút, p95 lại vượt 800 ms.

Một số nguyên nhân phổ biến khiến cảnh báo kết thúc trước khi dịch vụ phục hồi:

- **Metric dao động quanh ngưỡng:** giá trị giảm dưới ngưỡng trong thời gian ngắn rồi tăng trở lại.
- **Phục hồi chưa hoàn tất:** một số instance hoặc region đã khỏe, nhưng phần còn lại vẫn lỗi.
- **Chỉ triệu chứng được cải thiện tạm thời:** tỷ lệ lỗi giảm trong khi queue vẫn tăng hoặc dependency vẫn quá tải.
- **Mẫu dữ liệu quá nhỏ:** vài request thành công làm tỷ lệ lỗi có vẻ tốt hơn nhưng chưa đủ đại diện.
- **Telemetry bị gián đoạn:** exporter, scrape target hoặc pipeline metric ngừng gửi dữ liệu; biểu thức không còn thấy chuỗi thời gian và alert có thể biến mất.
- **Hành động giảm thiểu chỉ có tác dụng ngắn:** rollback hoặc failover làm dịch vụ tốt hơn tạm thời, nhưng nguyên nhân gốc vẫn còn.

Vì vậy, cần phân biệt hai câu hỏi:

1. Điều kiện từng kích hoạt cảnh báo còn đúng không?
2. Có đủ bằng chứng cho thấy dịch vụ đã phục hồi ổn định không?

Câu trả lời cho câu thứ nhất có thể là “không” trong khi câu thứ hai vẫn là “chưa xác nhận”.

## 2. Phân biệt trạng thái alert và trạng thái dịch vụ

Trong Prometheus, một alert rule thường có ba trạng thái:

- **Inactive:** biểu thức không trả về chuỗi thời gian thỏa điều kiện.
- **Pending:** điều kiện đã đúng nhưng chưa đủ thời gian for.
- **Firing:** điều kiện đúng đủ thời gian và alert đang hoạt động.

Khi biểu thức không còn đúng, alert thường trở về inactive. Hành vi này mô tả trạng thái của rule, không phải một xác nhận toàn diện về sức khỏe dịch vụ. Hệ thống định tuyến thông báo có thể tiếp tục giữ, nhóm hoặc gửi thông báo resolved theo cấu hình riêng.

Có thể mô hình hóa quy trình vận hành đầy đủ hơn:

    Bình thường
       |
       | Điều kiện sự cố xuất hiện
       v
    Đang xác nhận sự cố (pending)
       |
       | Điều kiện duy trì đủ lâu
       v
    Đang cảnh báo (firing)
       |
       | Chỉ số bắt đầu cải thiện
       v
    Đang xác nhận phục hồi
       |
       | SLI khỏe, dữ liệu mới và ổn định đủ lâu
       v
    Đã phục hồi (resolved)

Nếu điều kiện xấu quay lại trong giai đoạn xác nhận phục hồi, cảnh báo tiếp tục ở trạng thái firing hoặc được kích hoạt lại theo cơ chế của hệ thống. Mô hình này giúp đội trực hiểu rằng phục hồi cũng cần được kiểm chứng.

Cần phân biệt ba mốc:

- **Alert resolved:** điều kiện cảnh báo đã kết thúc theo rule và chính sách giữ trạng thái.
- **Service recovered:** dịch vụ đáp ứng lại kỳ vọng về trải nghiệm người dùng và vận hành.
- **Incident closed:** đội đã hoàn tất điều tra, ghi nhận tác động, nguyên nhân và các công việc theo sau.

Ba mốc này có thể xảy ra ở các thời điểm khác nhau. Một alert có thể resolved trong khi incident vẫn mở để theo dõi hoặc hoàn thành phân tích sau sự cố.

## 3. Xác định điều kiện phục hồi trước khi chọn thời gian

Mỗi alert cần có một định nghĩa rõ ràng về trạng thái khỏe. Không nên chỉ ghi “metric trở về bình thường”. Hãy trả lời:

1. **Tín hiệu nào phải phục hồi?** SLI về tỷ lệ thành công, độ trễ, tuổi message, hay một metric tài nguyên?
2. **Phạm vi nào phải phục hồi?** Toàn dịch vụ, từng region, endpoint, shard, instance hoặc tenant?
3. **Dữ liệu có đủ mới và đủ mẫu không?** Một khoảng thời gian không có request không chứng minh tỷ lệ thành công là 100%.
4. **Cần duy trì trạng thái khỏe bao lâu?** Vài phút, một chu kỳ batch hay một khoảng đủ bao phủ traffic pattern?
5. **Có điều kiện phụ thuộc nào cần kiểm tra?** Queue, database, connection pool hoặc downstream service có thể vẫn chịu áp lực.
6. **Ai xác nhận kết thúc?** Tự động theo rule, người trực xác nhận, hay kết hợp cả hai?

Ví dụ với cảnh báo API có error ratio cao, điều kiện phục hồi có thể gồm:

- Error ratio thấp hơn ngưỡng phục hồi trong 10 phút liên tục.
- Request rate đủ lớn để tỷ lệ có ý nghĩa, hoặc synthetic check thành công.
- p95 latency nằm trong mục tiêu.
- Không còn region hoặc route quan trọng nào bị lỗi.
- Dữ liệu scrape và metric nguồn vẫn mới.

Với cảnh báo queue backlog, điều kiện phục hồi nên xem cả độ sâu queue và tuổi message lâu nhất. Queue có thể giảm nhưng message cũ vẫn chưa được xử lý; chỉ nhìn số lượng tồn sẽ kết thúc cảnh báo quá sớm.

## 4. Hysteresis: tách ngưỡng kích hoạt và ngưỡng phục hồi

Hysteresis tạo một khoảng cách giữa ngưỡng bắt đầu cảnh báo và ngưỡng phục hồi. Cách này ngăn alert dao động khi metric lên xuống quanh một giá trị.

Ví dụ với p95 latency:

- Kích hoạt khi p95 lớn hơn 800 ms.
- Bắt đầu xem xét phục hồi khi p95 nhỏ hơn 600 ms.
- Chỉ xác nhận phục hồi nếu điều kiện dưới 600 ms duy trì liên tục trong 10 phút và telemetry còn mới.

Vùng từ 600 đến 800 ms là vùng đệm. Khi latency giảm từ 900 xuống 750 ms, dịch vụ đã cải thiện nhưng chưa đủ tốt để kết thúc cảnh báo. Khi latency giảm dưới 600 ms nhưng chỉ giữ được một phút, vẫn chưa đủ thời gian xác nhận.

Một ví dụ khác với dung lượng filesystem:

- Kích hoạt khi dung lượng trống nhỏ hơn 10 GB.
- Chỉ phục hồi khi dung lượng trống lớn hơn 12 GB.
- Xác nhận thêm rằng tốc độ tăng dung lượng không cho thấy volume sẽ chạm giới hạn trong thời gian ngắn.

Khoảng cách hysteresis cần dựa trên độ nhiễu, tốc độ biến động và mức rủi ro. Nếu khoảng cách quá nhỏ, cảnh báo vẫn dao động. Nếu quá lớn, cảnh báo có thể kéo dài dù dịch vụ đã ổn định ở mức chấp nhận được.

### Hysteresis khác với thời gian chờ

Hysteresis thay đổi điều kiện giá trị cần đạt để kích hoạt và phục hồi. Thời gian xác nhận yêu cầu điều kiện phải ổn định đủ lâu. Hai kỹ thuật giải quyết hai loại bất ổn khác nhau:

| Kỹ thuật | Kiểm soát điều gì? | Ví dụ |
|---|---|---|
| Hysteresis | Biên giá trị giữa xấu và khỏe | Kích hoạt trên 800 ms, phục hồi dưới 600 ms |
| Thời gian xác nhận | Độ bền của trạng thái | Phải khỏe liên tục 10 phút |
| Làm mượt theo cửa sổ | Dao động ngắn trong dữ liệu | Trung bình hoặc phân vị trong 5 phút |
| Kiểm tra freshness | Dữ liệu có còn được cập nhật? | Sample mới nhất không cũ hơn 2 phút |

Không nên dùng một kỹ thuật để thay thế hoàn toàn các kỹ thuật còn lại.

## 5. for và keep_firing_for trong Prometheus

Prometheus hỗ trợ thời gian chờ trước khi firing và thời gian tiếp tục firing sau khi biểu thức ngừng khớp. Hai thuộc tính có mục đích khác nhau.

- **for:** điều kiện phải đúng liên tục trong khoảng thời gian này trước khi alert chuyển từ pending sang firing.
- **keep_firing_for:** sau khi điều kiện không còn đúng, alert tiếp tục firing thêm khoảng thời gian cấu hình rồi mới kết thúc nếu điều kiện không xuất hiện lại.

Ví dụ:

    groups:
      - name: checkout-alerts
        rules:
          - alert: CheckoutHighLatency
            expr: |
              histogram_quantile(
                0.95,
                sum by (le, service) (
                  rate(http_server_request_duration_seconds_bucket{
                    service="checkout"
                  }[5m])
                )
              ) > 0.8
            for: 3m
            keep_firing_for: 10m
            labels:
              severity: page
              team: checkout-oncall
            annotations:
              summary: Checkout p95 latency is high
              description: Check the SLI, affected routes and downstream dependencies.

Trong ví dụ, p95 phải vượt 0,8 giây đủ 3 phút trước khi firing. Khi biểu thức không còn đúng, alert tiếp tục firing thêm 10 phút. Nếu điều kiện xuất hiện lại trong thời gian giữ, alert vẫn đang firing. Đây là cách giảm flapping và tránh gửi resolved ngay sau một lần cải thiện ngắn.

**Giới hạn cần hiểu:** keep_firing_for giữ alert thêm một khoảng thời gian sau khi biểu thức hết đúng. Nó không tự tạo ra một ngưỡng phục hồi thấp hơn ngưỡng kích hoạt. Nếu cần kích hoạt ở 800 ms nhưng chỉ phục hồi khi dưới 600 ms liên tục 10 phút, phải có logic phục hồi riêng hoặc cơ chế đánh giá trạng thái có khả năng giữ ngữ cảnh alert trước đó. Không nên diễn giải keep_firing_for: 10m thành “p95 phải dưới 600 ms trong 10 phút”.

for cũng không phải thời gian xác nhận phục hồi. Nó trì hoãn việc chuyển sang firing khi điều kiện xấu xuất hiện. keep_firing_for trì hoãn kết thúc sau khi biểu thức hết đúng. Cần chọn cả hai theo thời gian phát hiện và thời gian phục hồi mong muốn.

Hành vi và khả năng hỗ trợ keep_firing_for phụ thuộc phiên bản Prometheus đang triển khai. Hãy xác nhận phiên bản và kiểm thử rule trong môi trường tương ứng trước khi sử dụng.

## 6. Xác nhận phục hồi bằng cửa sổ khỏe liên tục

Để tránh kết thúc sau một lần scrape tốt, có thể yêu cầu các mẫu trong một cửa sổ gần đây đều nằm trong vùng khỏe. Với recording rule đã tính error ratio theo dịch vụ, ví dụ:

    max_over_time(checkout:error_ratio:rate5m[10m]) < 0.01

Điều kiện này có nghĩa giá trị lớn nhất của error ratio được ghi nhận trong 10 phút gần nhất vẫn nhỏ hơn 1%. Nếu có một mẫu vượt 1% trong cửa sổ, điều kiện không đạt. Cần bảo đảm recording rule được cập nhật đều và có đủ dữ liệu trong cửa sổ.

Tương tự, với p95 latency:

    max_over_time(checkout:p95_latency_seconds[10m]) < 0.6

Điều kiện này yêu cầu mọi mẫu p95 được ghi nhận trong 10 phút gần nhất thấp hơn 600 ms. Nó phù hợp để làm tín hiệu đầu vào cho một cơ chế xác nhận phục hồi.

Với queue, có thể kiểm tra cả backlog và tuổi message:

    max_over_time(queue_oldest_message_age_seconds{
      queue="orders"
    }[10m]) < 60

Tuy nhiên, max_over_time() chỉ đánh giá các mẫu hiện có. Nếu dữ liệu ngừng cập nhật, biểu thức có thể không phản ánh trạng thái mới. Phải kết hợp với freshness hoặc no-data check.

Các biểu thức cửa sổ khỏe liên tục trên đây là điều kiện đo lường. Chúng chưa tự biết alert nào trước đó đã firing. Để dùng làm ngưỡng phục hồi khác với ngưỡng kích hoạt, cần một thành phần có trạng thái hoặc một chính sách alert engine hỗ trợ recovery condition riêng. Ví dụ, một SLO evaluator có thể duy trì cờ recovery_ready sau khi alert đã bắt đầu và chỉ đặt cờ thành 1 khi SLI khỏe đủ 10 phút, dữ liệu mới và mẫu số đủ lớn. Alert manager hoặc bộ điều phối trạng thái dùng cờ này để cho phép kết thúc alert.

Khi không có bộ đánh giá trạng thái riêng, có thể dùng keep_firing_for như một khoảng giữ sau khi biểu thức hết đúng, nhưng phải hiểu rằng nó giữ theo thời gian chứ không xác nhận một ngưỡng phục hồi thấp hơn.

## 7. Không nhầm thiếu dữ liệu với phục hồi

Một trong những lỗi nguy hiểm nhất là xem việc metric biến mất như bằng chứng sự cố đã kết thúc. Trong Prometheus, alert expression có thể không trả về chuỗi thời gian khi series biến mất hoặc dữ liệu không còn được scrape. Alert dựa trên biểu thức đó có thể chuyển sang inactive sau khi cơ chế giữ trạng thái kết thúc.

Cần theo dõi ít nhất ba điều kiện độc lập:

- **Sức khỏe dịch vụ:** SLI, lỗi, độ trễ và tín hiệu nghiệp vụ.
- **Sức khỏe telemetry:** scrape target, exporter, pipeline và độ mới của sample.
- **Lưu lượng:** có request hoặc công việc đủ để kết luận metric chất lượng có ý nghĩa hay không.

Ví dụ, có thể cảnh báo scrape target không hoạt động:

    up{job="checkout"} == 0

Nếu target biến mất hoàn toàn khỏi service discovery, biểu thức trên có thể không có series. Có thể bổ sung kiểm tra absent cho job quan trọng:

    absent(up{job="checkout"})

Cần cân nhắc phạm vi label và cách service discovery hoạt động để tránh tạo cảnh báo giả khi job được tắt có chủ đích.

Một tín hiệu freshness minh họa cho metric có sample timestamp:

    time() - timestamp(checkout:error_ratio:rate5m) > 120

Điều kiện trên tìm sample có timestamp cũ hơn 120 giây. Tuy nhiên, nếu series hoàn toàn biến mất, biểu thức cũng có thể không trả về chuỗi thời gian; vì vậy cần thêm absent hoặc kiểm tra telemetry tương ứng. Với dịch vụ ít lưu lượng, freshness của counter và sự tồn tại của sample cần được hiểu theo chu kỳ cập nhật thực tế.

Không nên tự động kết thúc cảnh báo người dùng chỉ vì up trở lại 1. Exporter có thể hoạt động trong khi API vẫn lỗi. Ngược lại, API có thể đã phục hồi nhưng dashboard không có dữ liệu mới. Hai lớp sức khỏe phải được kiểm tra riêng.

## 8. Phục hồi một phần và phạm vi cảnh báo

Một dịch vụ có thể phục hồi ở một phần nhưng vẫn lỗi ở phần khác:

- Một region khỏe, region còn lại vẫn lỗi.
- Một route hoạt động, route thanh toán vẫn timeout.
- Một số instance đã ổn định, một instance vẫn bị throttling.
- API trả thành công nhưng queue cũ chưa được xử lý hết.
- Dependency chính đã hồi phục nhưng retry backlog vẫn gây tải lớn.

Nếu alert được tổng hợp quá rộng, tín hiệu tốt từ một phần có thể che mất phần còn lỗi. Hãy giữ nhãn phạm vi đủ chi tiết để đánh giá từng đối tượng cần phục hồi. Chỉ kết thúc alert cho đúng instance, route, region hoặc nhóm người dùng đã đạt điều kiện.

Ví dụ, nếu alert được nhóm theo service và region, hãy kiểm tra từng region. Nếu route thanh toán và route tra cứu có SLO khác nhau, đừng dùng một tỷ lệ tổng hợp làm bằng chứng cho cả hai.

Cũng cần phân biệt phục hồi kỹ thuật và phục hồi nghiệp vụ. API có thể trả HTTP 200 nhưng giao dịch chưa được ghi nhận, hoặc message đã rời queue nhưng chưa hoàn tất tác vụ downstream. Với hành trình quan trọng, hãy xác minh kết quả nghiệp vụ ở điểm cuối phù hợp.

## 9. Runbook xác nhận phục hồi

Runbook nên hướng dẫn người trực xác minh phục hồi theo thứ tự có thể thực hiện:

1. **Xác định phạm vi alert:** service, region, route, instance, dependency và thời điểm bắt đầu.
2. **Kiểm tra SLI chính:** error ratio, latency, availability hoặc chỉ số nghiệp vụ đã dùng để kích hoạt alert.
3. **Xác nhận đủ mẫu:** request rate, số giao dịch hoặc số message phải đủ để kết luận. Nếu không có lưu lượng, dùng synthetic check hoặc xác nhận riêng.
4. **Kiểm tra độ mới telemetry:** sample timestamp, scrape target, exporter và pipeline dữ liệu.
5. **Kiểm tra tín hiệu phụ:** queue depth, tuổi message, saturation, connection pool và dependency.
6. **Quan sát qua cửa sổ phục hồi:** giữ các chỉ số trong vùng khỏe liên tục đủ lâu theo chính sách.
7. **Xác nhận hành động giảm thiểu có hiệu lực:** rollback, failover, tăng capacity hoặc thay đổi cấu hình không tạo ra vấn đề mới.
8. **Để alert resolved theo rule hoặc xác nhận theo quy trình:** ghi lại thời điểm và bằng chứng phục hồi.
9. **Tiếp tục theo dõi incident:** ghi nhận tác động, nguyên nhân, công việc còn lại và quyết định khi nào incident được đóng.

Một thông báo resolved hữu ích nên cho biết alert nào kết thúc, phạm vi đã phục hồi, thời điểm kết thúc, các chỉ số đã đạt điều kiện và liên kết tới incident hoặc dashboard. Tránh gửi một thông báo “OK” không có ngữ cảnh.

## 10. Thiết kế chính sách theo loại cảnh báo

Không phải mọi cảnh báo đều cần cùng một thời gian phục hồi:

| Loại cảnh báo | Điều kiện phục hồi gợi ý | Lý do |
|---|---|---|
| Error ratio cao | Tỷ lệ thấp hơn recovery threshold trong nhiều phút, đủ request | Tránh một vài request thành công làm resolved |
| p95 latency cao | Phân vị trở lại vùng khỏe và ổn định qua cửa sổ | Tránh phục hồi tạm thời khi traffic thay đổi |
| Filesystem gần đầy | Dung lượng trống vượt ngưỡng phục hồi và tốc độ tăng đã ổn định | Xóa một file nhỏ có thể chỉ cải thiện tạm thời |
| Queue backlog cao | Backlog giảm dưới mức an toàn và oldest message age trở lại mục tiêu | Queue nhỏ hơn chưa chắc message cũ đã được xử lý |
| CPU saturation | Run queue hoặc throttling giảm, SLI khỏe ổn định | CPU giảm có thể do traffic ngừng thay vì dịch vụ tốt hơn |
| Dependency timeout | Tỷ lệ thành công và latency dependency ổn định, retry backlog được xử lý | Dependency vừa mở kết nối lại có thể chưa phục vụ ổn định |
| Telemetry unavailable | Scrape và sample mới trở lại, metric chính được xác minh | Exporter hoạt động không đồng nghĩa dịch vụ đã khỏe |

Các khoảng thời gian trong chính sách cần được hiệu chỉnh theo tốc độ biến động, lưu lượng và thời gian khắc phục. Dịch vụ xử lý giao dịch có thể cần xác nhận qua một số lượng giao dịch tối thiểu; hệ thống batch cần xác nhận chu kỳ job hoàn tất.

## 11. Kiểm thử điều kiện kết thúc

Kiểm thử chỉ chứng minh alert có thể firing là chưa đủ. Cần kiểm tra cả các trường hợp alert không nên resolved:

| Tình huống | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Metric giảm dưới ngưỡng trong một mẫu | Mô phỏng một lần scrape tốt rồi xấu trở lại | Alert tiếp tục firing hoặc không gửi resolved |
| Metric khỏe ổn định đủ lâu | Duy trì SLI dưới recovery threshold trong toàn cửa sổ | Alert được resolved sau thời gian xác nhận |
| Metric nằm giữa ngưỡng kích hoạt và phục hồi | Giữ giá trị trong vùng hysteresis | Alert tiếp tục mở |
| Telemetry ngừng cập nhật | Dừng exporter hoặc scrape target trong môi trường thử | Cảnh báo dữ liệu mất xuất hiện; không coi là service recovered |
| Một region vẫn lỗi | Khôi phục các region khác, giữ một region lỗi | Chỉ alert của phạm vi đã khỏe được resolved |
| Queue giảm nhưng message cũ còn tồn | Cho worker xử lý một phần backlog | Alert chỉ kết thúc khi backlog và oldest age đạt điều kiện |
| Dependency vừa hồi phục rồi lỗi lại | Tạo chuỗi healthy/unhealthy ngắn | Cảnh báo không dao động resolved/firing liên tục |
| Metric không đủ mẫu | Giảm lưu lượng thử | Không kết luận tỷ lệ lỗi thấp chỉ từ mẫu số nhỏ |
| Rule hoặc exporter khởi động lại | Restart thành phần trong môi trường thử | Trạng thái alert và dữ liệu được xử lý theo chính sách đã định |
| Notification resolved | Theo dõi receiver sau khi điều kiện kết thúc | Đúng người nhận được thông báo có phạm vi và thời điểm rõ |

Hãy kiểm tra cả thời gian thực tế từ lúc điều kiện phục hồi bắt đầu đến lúc resolved. Thời gian này chịu ảnh hưởng bởi scrape interval, evaluation interval, range window, pending hoặc keep-firing duration và notification grouping. Ghi lại các thành phần thời gian để đội vận hành hiểu vì sao thông báo đến tại thời điểm đó.

## 12. Những sai lầm thường gặp

- **Resolved ngay khi metric vừa xuống dưới ngưỡng.** Một mẫu tốt không chứng minh dịch vụ đã phục hồi ổn định.
- **Dùng for để xác nhận phục hồi.** for trì hoãn firing; nó không trì hoãn resolved.
- **Hiểu nhầm keep_firing_for là recovery threshold.** Thuộc tính này giữ alert sau khi biểu thức hết đúng, không tạo ra ngưỡng phục hồi thấp hơn.
- **Chỉ theo dõi một metric.** Error ratio có thể tốt hơn trong khi latency, backlog hoặc nghiệp vụ vẫn lỗi.
- **Coi thiếu dữ liệu là khỏe.** Series biến mất có thể làm expression không còn khớp.
- **Gộp nhiều region hoặc route.** Trung bình toàn dịch vụ có thể che một phần vẫn lỗi.
- **Đặt thời gian xác nhận quá ngắn.** Alert flapping và gửi resolved/firing liên tục.
- **Đặt thời gian xác nhận quá dài.** Người trực không nhận được trạng thái phục hồi đúng lúc; các alert mới có thể bị giữ chung với sự cố cũ.
- **Đóng incident ngay khi alert resolved.** Các việc điều tra, đánh giá tác động và theo dõi sau sự cố có thể vẫn còn.
- **Không kiểm thử thông báo resolved.** Người trực có thể không biết cảnh báo đã kết thúc hoặc phạm vi phục hồi chưa đầy đủ.

## 13. Tự kiểm tra

1. Vì sao điều kiện kích hoạt không còn đúng chưa đủ để kết luận dịch vụ đã phục hồi?
2. for và keep_firing_for có vai trò khác nhau như thế nào?
3. Với cảnh báo p95 kích hoạt trên 800 ms, vì sao có thể chọn recovery threshold 600 ms?
4. Vì sao cần kiểm tra freshness và no-data trước khi gửi resolved?
5. Một dịch vụ có ba region, hai region khỏe và một region còn lỗi. Nên xử lý alert như thế nào?
6. Queue depth đã giảm nhưng oldest message age vẫn cao. Có nên kết thúc cảnh báo không?
7. Alert resolved và incident closed khác nhau ở điểm nào?
8. Những tình huống nào cần có trong kiểm thử recovery?

**Gợi ý trả lời:** Điều kiện kích hoạt có thể biến mất do dao động hoặc mất dữ liệu, nên cần xác minh SLI, telemetry và trạng thái phụ thuộc qua một cửa sổ ổn định. for trì hoãn firing; keep_firing_for giữ alert sau khi biểu thức ngừng đúng. Recovery threshold thấp hơn tạo vùng hysteresis để tránh kết thúc khi metric mới cải thiện một phần. Freshness và no-data giúp phân biệt dịch vụ khỏe với pipeline quan sát bị gián đoạn. Với ba region, chỉ kết thúc phạm vi đã phục hồi và giữ alert cho region còn lỗi. Queue chưa phục hồi hoàn toàn nếu message cũ vẫn vượt mục tiêu. Alert resolved chỉ là trạng thái cảnh báo; incident có thể tiếp tục mở cho đến khi công việc sau sự cố hoàn tất.

Xác nhận điều kiện kết thúc là một phần của thiết kế cảnh báo, không phải thao tác phụ sau khi sự cố qua đi. Khi định nghĩa rõ ngưỡng phục hồi, thời gian ổn định, yêu cầu về dữ liệu mới và phạm vi cần khỏe, đội vận hành tránh được việc đóng cảnh báo quá sớm và có thể thông báo trạng thái dịch vụ một cách đáng tin cậy.
