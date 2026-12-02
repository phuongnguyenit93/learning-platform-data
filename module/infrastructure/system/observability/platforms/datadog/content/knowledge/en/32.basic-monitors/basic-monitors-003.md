# Ngưỡng warning, alert và recovery

Một monitor Datadog cần nói được khi nào người vận hành nên chú ý, khi nào cần xử lý và khi nào tín hiệu đã cải thiện đủ để rời trạng thái cảnh báo. Nếu chỉ đặt một mốc vào rồi dùng ngay mốc đó để hồi phục, dữ liệu dao động sát biên có thể làm trạng thái đổi liên tục.

Bài học thuộc chương **Monitor cơ bản**, tập trung vào warning, alert và recovery của metric threshold monitor. Các metric, ngưỡng và chuỗi số đều tự dựng cho lab, không phải khuyến nghị production. Bài viết không tạo monitor, gửi telemetry, thay chính sách cảnh báo hoặc gửi thông báo thật.

## 1. Đặt ngưỡng cho một giá trị được tính rõ ràng

Ngưỡng được so với kết quả query tại lần đánh giá, không nhất thiết với một mẫu raw mới nhất. Cần xác định nguồn, filter, grouping, phép tổng hợp và cửa sổ trước khi chọn số.

Ví dụ lab dùng `lab.worker.cpu_pct`, một GAUGE được quy ước giá trị 0–100, có tags `env`, `service`, `host`. Query tham khảo:

```text
avg(last_5m):avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host} > 85
```

Đọc mục đích của query: xét CPU theo từng host thuộc checkout lab và lấy average trong cửa sổ 5 phút, rồi so với mốc alert 85. Những phép tổng hợp cụ thể còn phụ thuộc dữ liệu khớp; cần xác nhận grouping thực và metric contract tại nơi dùng.

Datadog mô tả metric aggregation, evaluation window và phép so tại [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/). Một metric CPU khác có thể dùng fraction 0–1 hoặc đại lượng theo core; không dùng mốc 85 trước khi kiểm tra đơn vị và ý nghĩa.

Trong các bảng tiếp theo, ký hiệu **x** luôn là giá trị **sau query/tổng hợp** tại một lần đánh giá hợp lệ. Nó không mặc định là một phép đo CPU vừa đến ở cùng thời điểm.

## 2. Warning và alert cần gắn với hành động

Trong cấu hình threshold, alert là mốc chính, warning là mốc bổ sung nếu cần; recovery có thể thêm điều kiện cho việc hồi phục. Xem [Configure Monitors — Thresholds](https://docs.datadoghq.com/monitors/configuration/#thresholds).

Một thiết kế lab cho chỉ số tăng cao là điều cần chú ý:

| Mức | Ý nghĩa mong muốn của nhóm lab | Hành động dự kiến |
|---|---|---|
| Warning | Sắp thiếu dư địa vận hành hoặc cần kiểm tra sớm | Xem xu hướng, tải và phạm vi tác động |
| Alert | Tình trạng đã đạt mức cần xử lý theo quy trình | Điều tra và thực hiện hành động được giao |
| Recovery | Điều kiện rời trạng thái trước đã thỏa | Kiểm tra tác động, ghi nhận và tiếp tục theo dõi |

Warning không có hành động hoặc người quan tâm rõ có thể chỉ tạo thêm trạng thái khó diễn giải. Một monitor chỉ có alert vẫn có thể phù hợp nếu nhóm chưa có nhu cầu phân biệt mức sớm.

Mức warning/alert của điều kiện cũng khác với nhãn ưu tiên sự cố, danh sách người nhận hoặc quy trình escalation. Ngưỡng quyết định điều gì đang xảy ra với query; cơ chế vận hành quyết định ai làm gì khi trạng thái đổi.

Đối với một chỉ số giảm thấp là xấu, ý nghĩa mức độ vẫn tương tự nhưng thứ tự con số đổi. Ví dụ dung lượng trống 20 GiB có thể là vùng chú ý, 10 GiB là vùng nghiêm trọng hơn trong một hệ thống lab cụ thể. Không áp dụng máy móc quy tắc “alert phải là số lớn hơn” cho mọi metric.

## 3. Recovery threshold tạo một vùng hồi phục khác với vùng kích hoạt

Recovery threshold là mốc tùy chọn, thêm điều kiện để monitor hồi phục khỏi alert hoặc warning. Nếu không đặt, monitor hồi phục khi điều kiện kích hoạt không còn thỏa theo cơ chế đánh giá. Xem [Recovery thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/).

Với một cảnh báo cao:

```text
Kích hoạt alert: x > 85
Điều kiện recovery bổ sung: x <= 75
```

Khoảng giữa 75 và 85 cho phép cùng một giá trị mang kết quả khác nhau theo trạng thái trước. Nếu chưa alert, x = 80 chưa vượt mốc 85; nếu đang alert, x = 80 chưa đạt mốc hồi phục 75. Cách thiết kế có tính nhớ trạng thái này thường được gọi là hysteresis.

Vùng đó giúp tránh đổi trạng thái chỉ vì x đi qua lại sát 85. Nó cũng làm monitor giữ alert lâu hơn khi tín hiệu đã xuống dưới mốc kích hoạt nhưng chưa xuống đủ mốc recovery. Đây là lựa chọn có tác động cần được chấp nhận, không phải nút giảm nhiễu miễn phí.

Sơ đồ minh họa một monitor lab **chỉ có alert**, bỏ qua thiếu dữ liệu và các cơ chế khác để tập trung vào hai mốc:

```mermaid
stateDiagram-v2
    [*] --> OK
    OK --> ALERT: x > 85
    ALERT --> ALERT: x > 75
    ALERT --> OK: x <= 75
    OK --> OK: x <= 85
```

Sơ đồ không phải state machine đầy đủ cho mọi loại monitor. Khi thêm warning, grouping hoặc quy tắc missing data, cần xem các trạng thái và điều kiện tương ứng.

## 4. Toán tử ở ngưỡng vào quyết định cả biên hồi phục

Không gộp `>` với `>=`, hoặc `<` với `<=`. Tài liệu recovery mô tả các cặp sau:

| Điều kiện kích hoạt | Điều kiện recovery theo mốc R |
|---|---|
| x > A | x <= R |
| x >= A | x < R |
| x < A | x >= R |
| x <= A | x > R |

Nguồn: [Recovery thresholds — Behavior](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/).

Ví dụ tự dựng:

| Kích hoạt và mốc recovery | x đúng bằng mốc recovery | Đã đạt điều kiện recovery chưa? |
|---|---:|---|
| x > 85, R = 75 | 75 | Có |
| x >= 85, R = 75 | 75 | Chưa |
| x < 10, R = 12 | 12 | Có |
| x <= 10, R = 12 | 12 | Chưa |

Khi dùng số thập phân, kiểm tra giá trị chi tiết. Một số được làm tròn thành 75,0 trên graph có thể thực là 75,04 hoặc 74,96. Màu/trạng thái nhìn khác với số làm tròn chưa đủ để kết luận phép so sai.

Đặt bộ fixture dưới, bằng và trên mỗi mốc. Với một thay đổi operator, những điểm đúng bằng mốc là các ca thử quan trọng cần được xem lại.

## 5. Chuỗi tăng cao: đọc trạng thái từ cả x và trạng thái trước

Ví dụ dưới đây chỉ có alert `x > 85`, recovery `x <= 75`. Giả định mỗi hàng là một lần đánh giá có dữ liệu hợp lệ và không có warning hoặc thay đổi cấu hình chen vào.

| Lần đánh giá | x đã tính | Trạng thái trước | Kết quả theo thiết kế lab | Lý do |
|---|---:|---|---|---|
| 1 | 70 | OK | OK | Chưa vượt 85 |
| 2 | 86 | OK | ALERT | Đã vượt 85 |
| 3 | 84 | ALERT | ALERT | Chưa đạt recovery 75 |
| 4 | 76 | ALERT | ALERT | Vẫn cao hơn 75 |
| 5 | 75 | ALERT | OK | Đạt x <= 75 |
| 6 | 80 | OK | OK | Không vượt mốc vào 85 |
| 7 | 86 | OK | ALERT | Vượt mốc vào một lần nữa |

Nếu chỉ nhìn hàng 3 và hàng 6, cả hai đều dưới 85 nhưng trạng thái khác nhau. Điều này là kết quả mong muốn của vùng hysteresis đã chọn.

So với thiết kế không có recovery riêng, một chuỗi đi qua lại 84 và 86 có thể liên tục rời rồi vào điều kiện alert. Chọn R = 75 trong lab giữ alert qua các điểm 84, nhưng chỉ hồi phục khi x xuống đủ thấp.

Nếu mốc recovery đặt quá thấp so với mức nền thực tế, monitor có thể giữ alert lâu dù tác động chính đã giảm. Cần đo thời gian hồi phục có ý nghĩa với hệ thống và cách nhóm xử lý, thay vì chọn khoảng cách mốc bằng thói quen.

## 6. Chuỗi giảm thấp: đảo chiều vùng hồi phục

Giả sử metric `lab.worker.disk.available_gib` là GAUGE tự dựng, giá trị đã được quy ước bằng GiB. Ví dụ này cũng chỉ có một cấp alert để làm rõ cơ chế:

```text
Kích hoạt alert: x < 10 GiB
Recovery: x >= 12 GiB
```

| Lần đánh giá | x đã tính (GiB) | Trạng thái trước | Kết quả theo thiết kế lab |
|---|---:|---|---|
| 1 | 15 | OK | OK |
| 2 | 9 | OK | ALERT |
| 3 | 10 | ALERT | ALERT |
| 4 | 11,9 | ALERT | ALERT |
| 5 | 12 | ALERT | OK |
| 6 | 11 | OK | OK |
| 7 | 9 | OK | ALERT |

Ở lần 6, 11 GiB chưa thấp hơn 10 nên không kích hoạt lại. Ở lần 3, 10 GiB chưa đạt recovery 12 nên trạng thái trước vẫn được giữ trong ví dụ.

Với một thiết kế hai cấp cho dung lượng trống, có thể đặt warning ở mức còn nhiều dung lượng hơn alert. Mốc recovery của mỗi cấp được chọn về phía cải thiện, tức dung lượng trống cao hơn mốc vào tương ứng.

Các con số này không phải yêu cầu dung lượng của một hệ thống thật. Một ổ nhỏ, một ổ lớn và một workload ghi nhanh có nhu cầu khác nhau; ngưỡng phải được hiểu cùng tốc độ tiêu thụ và hành động có thể thực hiện.

## 7. Khi thêm warning, cần xét hồi phục của từng mức

Thiết kế CPU lab hai mức:

| Tham số | Giá trị lab | Ý định |
|---|---:|---|
| Warning | 70 | Chú ý khi x vượt 70 |
| Alert/Critical | 85 | Xử lý khi x vượt 85 |
| Warning recovery | 60 | Đòi hỏi x xuống đủ mốc hồi phục warning |
| Alert/Critical recovery | 75 | Đòi hỏi x xuống đủ mốc hồi phục alert |

Với chiều kích hoạt `>`, mốc warning thấp hơn mốc alert để có một vùng chú ý trước. Mốc recovery của từng mức nằm về phía cải thiện so với mốc vào tương ứng. Đây là thiết kế hysteresis của ví dụ, không phải khẳng định một bộ bất đẳng thức duy nhất bắt buộc cho mọi loại monitor.

Đọc các tình huống riêng:

- Từ OK, x = 72 đã vượt mốc warning nhưng chưa vượt alert.
- Từ WARNING, x = 68 chưa đạt recovery warning 60, dù đã thấp hơn mốc vào warning 70.
- Khi x tăng lên 90, điều kiện alert nghiêm trọng đã thỏa.
- Khi đang ALERT và x xuống 80, chưa đạt recovery alert 75.
- Sau khi điều kiện rời ALERT được đáp ứng, vẫn phải xét mức WARNING; “hết ALERT” không mặc định có nghĩa OK.

Datadog có chuyển trạng thái `ALERT → WARNING` và có biến thông báo riêng cho chuyển này, ngoài các trường hợp hồi phục về OK. Xem [Notification Variables](https://docs.datadoghq.com/monitors/notify/variables/).

Không biến bảng mốc thành phân loại thuần túy theo x. Với hysteresis, giá trị trong vùng giữa các mốc cần được đọc cùng trạng thái trước. Khi kiểm chứng một monitor hai mức, đi qua cả nhánh tăng, nhánh giảm, nhảy trực tiếp vào alert và giảm thẳng về vùng thấp; ghi trạng thái thực của từng group.

Mốc alert recovery 75 trong ví dụ vẫn cao hơn mốc warning 70. Do đó, việc đã đạt điều kiện rời alert không đủ để tuyên bố tín hiệu đã nằm dưới mọi điều kiện warning. Nội dung thông báo và quy trình vận hành phải giữ rõ sự khác biệt này.

## 8. Cửa sổ đánh giá ảnh hưởng cả kích hoạt lẫn hồi phục

Với query `avg(last_5m)`, một mẫu CPU mới thấp chưa chắc làm average 5 phút xuống đủ recovery. Với `max(last_5m)`, một giá trị cao còn trong cửa sổ có thể tiếp tục giữ max cao.

Ví dụ tính tay, giả định năm giá trị được xét có trọng số như nhau:

```text
100, 100, 100, 100, 20 → average = 84
100, 100, 100, 20, 20  → average = 68
```

Trong ví dụ chỉ alert ở mục 5, average 84 vẫn chưa đạt recovery 75; average 68 thì đã đạt. Đây là minh họa arithmetic, không phải mô tả mọi chi tiết bucketing và thời điểm nhận dữ liệu của Datadog.

Các phép tổng hợp phục vụ những câu hỏi khác:

| Phép tổng hợp cửa sổ | Điều cần hiểu khi đặt mốc |
|---|---|
| Average | Độ lớn trung bình, có thể làm đỉnh ngắn ít nổi bật |
| Max | Giá trị cao nhất trong chuỗi đã xét; một đỉnh còn trong cửa sổ có thể ảnh hưởng |
| Min | Giá trị thấp nhất trong chuỗi đã xét; phải diễn giải theo chiều cảnh báo |
| Sum | Lượng cộng dồn của các giá trị phù hợp, cần đúng ngữ nghĩa metric |

Đối chiếu [Metric Monitor — Define the metric](https://docs.datadoghq.com/monitors/types/metric/#define-the-metric). Không sao chép ngưỡng average sang max mà mặc định độ nhạy và thời gian hồi phục không đổi.

Cùng một chỉ số sau tổng hợp theo toàn bộ host có thể che một host lỗi. Nếu mục tiêu là theo từng host, grouping là một phần của thiết kế trước ngưỡng. Hồi phục của một group không chứng minh tất cả host đã hồi phục.

## 9. Recovery threshold khác thời gian chờ và các lựa chọn đánh giá

Phân biệt các cơ chế:

| Cơ chế | Đại lượng đang kiểm soát |
|---|---|
| Recovery threshold | Mốc số cần đạt để rời trạng thái tương ứng |
| Evaluation window | Khoảng dữ liệu được dùng để tính query |
| Evaluation delay | Lùi việc đánh giá dữ liệu để phù hợp nguồn đến trễ khi được hỗ trợ |
| Require full window | Điều kiện đủ dữ liệu để lần đánh giá diễn ra |
| Renotify | Nhắc lại thông báo theo cấu hình khi tình trạng chưa được giải quyết |

Các lựa chọn API được mô tả trong [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/). Chọn một recovery threshold không tự cấu hình thời gian phải ổn định liên tiếp.

Ví dụ `critical_recovery: 75` trong CPU lab nghĩa là mốc CPU theo đơn vị query, không phải 75 giây. Không thêm một field tên “recovery duration” tùy ý vào metric monitor rồi kỳ vọng nó được thực thi.

Tài liệu `threshold_windows.recovery_window` thuộc anomaly monitor, không phải cơ chế mặc định để thêm một recovery window riêng cho mọi metric threshold monitor. Khi cần yêu cầu thời gian ổn định cụ thể, phải chọn cấu hình/loại monitor thực hỗ trợ và kiểm chứng ý nghĩa của nó.

Require full window có thể làm một số lần đánh giá không diễn ra khi dữ liệu không đáp ứng điều kiện. Vì vậy, một bảng x lý thuyết không thể tự dự đoán trạng thái thật nếu chưa tính đến tình trạng dữ liệu. Ghi lại các lựa chọn này cùng ngưỡng để người khác có thể giải thích vì sao monitor chưa đổi trạng thái.

## 10. Ánh xạ tên trong UI và JSON của metric monitor

Trong metric monitor, tên alert/critical thường xuất hiện theo hai ngữ cảnh: UI hiển thị Alert, còn `options.thresholds` dùng khóa `critical`. Warning và hai recovery threshold có các khóa tương ứng; xem [Monitor API Options — Metric alert options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/#metric-alert-options).

| Ý nghĩa | Khóa trong `options.thresholds` |
|---|---|
| Mốc alert | `critical` |
| Mốc warning | `warning` |
| Mốc hồi phục alert | `critical_recovery` |
| Mốc hồi phục warning | `warning_recovery` |

JSON tham khảo cho thiết kế CPU lab:

```json
{
  "name": "Lab checkout — CPU theo host",
  "type": "metric alert",
  "query": "avg(last_5m):avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host} > 85",
  "message": "Ví dụ lab: kiểm tra trạng thái, phạm vi host và runbook được giao.",
  "tags": [
    "env:lab",
    "service:checkout"
  ],
  "options": {
    "thresholds": {
      "critical": 85,
      "warning": 70,
      "critical_recovery": 75,
      "warning_recovery": 60
    }
  }
}
```

Mẫu chưa được gửi tới API hoặc validate/create trong một tổ chức. Nó minh họa phần query và thresholds; người triển khai vẫn cần quyết định missing data, đánh giá, quyền, thông báo và các tùy chọn phù hợp khác.

Giữ mốc critical trong query và phần options nhất quán. Warning được khai báo qua thresholds options trong cách cấu hình metric monitor được tài liệu mô tả, không thêm một toán tử warning thứ hai tùy ý vào cuối query.

Tags trên monitor giúp tổ chức tài nguyên; scope của metric nằm trong query. Thêm tag `env:lab` vào monitor object không thay việc query phải lọc `env:lab` nếu đó là mục đích.

Khi dùng UI, đặt các mốc tại Set alert conditions và Advanced Options tương ứng. Đọc lại cấu hình đã lưu để biết con số thực, operator và group đúng thiết kế. Bài không thao tác trên UI hay API thật.

## 11. Đơn vị và mức nền quyết định con số ngưỡng

Với CPU lab 0–100, mốc 85 là 85 phần trăm theo contract giả định. Nếu một metric khác báo fraction, lượng tương đương có thể là 0,85. Đặt cùng con số 85 cho hai dạng đó sẽ tạo hai điều kiện khác nhau.

Tương tự, duration 500 ms tương đương 0,5 s hoặc 500000000 ns. Chọn mốc theo lượng số và đơn vị mà query/editor/API thực dùng; kiểm tra metadata và payload thay vì suy từ một nhãn đã được format trên dashboard.

Với ratio, xác nhận cả tử số và mẫu số. Tỷ lệ lỗi toàn cửa sổ là tổng errors chia tổng requests trong cùng tập; average các tỷ lệ theo khoảng có thể cho kết quả khác nếu lượng request mỗi khoảng khác nhau. Một threshold chính xác về con số vẫn có thể đánh giá sai mục đích nếu formula chưa đúng.

Chọn warning/alert dựa trên các yếu tố có thể giải thích:

- Tác động người dùng hoặc giới hạn vận hành cần phát hiện.
- Mức nền, độ biến động và chu kỳ tải trong phạm vi query.
- Thời gian đội cần để điều tra/can thiệp.
- Hành động còn có thể làm khi warning và khi alert xuất hiện.
- Dữ liệu thực được thu và mức độ bao phủ của nó.

Warning đặt sát alert có thể không tạo nhiều thời gian phản ứng; đặt quá xa mức có hành động có thể làm nhóm quen bỏ qua. Recovery đặt rất xa vùng bình thường có thể giữ cảnh báo kéo dài. Các trade-off cần được đo bằng lịch sử và ca thử phù hợp, không chỉ bằng số lượng thông báo giảm đi.

## 12. Thiếu dữ liệu, downtime và auto-resolve không chứng minh hồi phục do tín hiệu

Không có điểm mới không mặc định nghĩa là x = 0 hoặc hệ thống đã ổn. Hành vi missing data phụ thuộc loại monitor, query và cấu hình. Xem [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/) trước khi diễn giải trạng thái khi dữ liệu mất.

| Hiện tượng | Điều cần xác định |
|---|---|
| CPU ngừng gửi sau khi alert | Agent/host còn hoạt động không và monitor xử lý missing data thế nào? |
| Một group biến mất | Group còn được theo dõi hay đã đổi vòng đời? |
| Không nhận được thông báo | Trạng thái đã đổi hay chỉ đường thông báo bị ảnh hưởng? |
| Monitor được auto-resolve | Đã đạt recovery bằng dữ liệu hay do cơ chế khác? |

Auto-resolve là lựa chọn khác recovery threshold. Tài liệu cấu hình mô tả nó trong bối cảnh monitor không còn nhận dữ liệu; không dùng thời điểm auto-resolve làm bằng chứng metric đã xuống dưới mốc hồi phục.

Downtime dùng để im lặng cảnh báo/thông báo trong phạm vi cấu hình nhưng không ngăn monitor chuyển trạng thái. Xem [Downtimes](https://docs.datadoghq.com/monitors/downtimes/). Vì vậy, không thấy thông báo trong bảo trì không đủ để kết luận monitor đang OK.

Nếu mục tiêu là chứng minh hysteresis, dùng chuỗi dữ liệu giả liên tục và kiểm soát các cơ chế ngoài ngưỡng trong lab. Ghi trường hợp thiếu điểm hoặc bị skip riêng, thay vì đưa chúng vào bảng như một giá trị số đã được đánh giá.

## 13. Nội dung thông báo cần phản ánh đúng chuyển trạng thái

Một nhóm có thể cần hành động khác nhau khi bắt đầu warning, lên alert, hạ xuống warning và trở lại OK. Đừng dùng chung câu “đã hồi phục hoàn toàn” cho mọi chuyển ra khỏi ALERT.

Datadog có các nhánh điều kiện thông báo như `is_warning`, `is_alert`, `is_alert_to_warning`, `is_warning_recovery` và `is_alert_recovery`. Hai nhánh recovery cuối tương ứng WARNING → OK và ALERT → OK; xem [Notification Variables](https://docs.datadoghq.com/monitors/notify/variables/).

Ví dụ nội dung lab, không có địa chỉ nhận hay lệnh gửi:

```text
{{#is_warning}}
Warning lab: kiểm tra xu hướng CPU của group liên quan và dư địa vận hành.
{{/is_warning}}

{{#is_alert}}
Alert lab: điều tra CPU theo phạm vi query, đối chiếu tác động checkout.
{{/is_alert}}

{{#is_alert_to_warning}}
Đã giảm từ ALERT xuống WARNING; tiếp tục theo dõi, chưa coi là OK.
{{/is_alert_to_warning}}

{{#is_warning_recovery}}
Warning đã về OK theo điều kiện monitor; kiểm tra tác động trước khi kết thúc xử lý.
{{/is_warning_recovery}}

{{#is_alert_recovery}}
Alert đã về OK theo điều kiện monitor; ghi nhận kết quả và tín hiệu liên quan.
{{/is_alert_recovery}}
```

Khi cấu hình thật, kiểm tra nhánh nào xuất hiện cho từng transition và người nhận thực. Các điều kiện có thể liên quan nhau theo ngữ cảnh; không giả định chỉ cần viết template là mọi nội dung và routing đã đúng.

Thông báo nên giữ phạm vi cần thiết: group, query/window, đơn vị và đường dẫn điều tra/runbook được phép. Tránh đưa raw logs hoặc thông tin riêng vào thông báo nếu mục đích chỉ cần một chỉ số tổng hợp.

Renotify là việc nhắc lại theo cấu hình, không phải một lần kích hoạt mới do vượt mốc nữa. Số thông báo trong một khoảng vì vậy không tự bằng số lần trạng thái đi từ OK sang ALERT.

## 14. Kiểm chứng theo từng group và từng đường đi của trạng thái

Nếu query chia theo host, mỗi host có thể có một lịch sử khác. Cần theo dõi trạng thái group để giải thích kết quả, thay vì chỉ nhìn một trạng thái tổng ở đầu trang.

Ví dụ các điểm x giả đã được tính của hai host:

| Thời điểm lab | Host A | Host B | Câu hỏi cần kiểm chứng |
|---|---:|---:|---|
| T1 | 65 | 65 | Cả hai bắt đầu từ trạng thái nào? |
| T2 | 90 | 72 | A đi vào alert, B ở vùng warning theo thiết kế? |
| T3 | 80 | 68 | Hai group còn bị giữ bởi mốc recovery nào? |
| T4 | 74 | 59 | A có thể còn mức warning; B đã thỏa mốc hồi phục warning? |
| T5 | 59 | Không có điểm | Phân biệt hồi phục bằng x và xử lý thiếu dữ liệu |

Bảng là kế hoạch quan sát cho cấu hình hai mức ở mục 7, không phải kết quả chạy Datadog. Các câu hỏi giúp người học ghi transition thực và giải thích theo cấu hình đang dùng, nhất là tại vùng giao giữa hai mức.

Chuẩn bị ít nhất các nhánh:

- Từ OK tăng dần qua warning tới alert.
- Từ OK nhảy trực tiếp lên alert.
- Từ alert giảm vào vùng chưa đủ recovery.
- Từ alert giảm tới vùng có thể còn warning.
- Từ warning giảm dưới mốc vào nhưng chưa đạt recovery warning.
- Từ warning hoặc alert giảm sâu về vùng hồi phục.
- Giá trị đúng bằng mốc và hai phía sát mốc.
- Mất dữ liệu ở trạng thái OK, WARNING và ALERT theo phạm vi lab.

Không suy một group mới có cùng lịch sử với một group cũ chỉ vì tên gần giống nhau. Ghi tag và định danh group thực đang được đánh giá, cùng các delay hoặc lựa chọn vòng đời có liên quan.

## 15. Khi monitor chưa hồi phục, kiểm tra theo thứ tự bằng chứng

Câu “đồ thị đã thấp mà monitor vẫn đỏ” cần được làm rõ bằng nhiều điểm:

1. **Cùng query và scope:** graph đang xem có cùng metric, service, host và formula không?
2. **Cùng lượng số:** graph đọc phần trăm, fraction, milliseconds hay giá trị khác?
3. **Cùng thời gian:** một điểm cuối thấp có đang được so với average/max của cả cửa sổ không?
4. **Recovery đã chọn:** monitor có cần x đi xa hơn mốc vào để hồi phục không?
5. **Trạng thái trước và group:** đang ALERT hay WARNING, group nào còn giữ trạng thái?
6. **Lần đánh giá có diễn ra:** dữ liệu có đủ và có bị delay/skip không?
7. **Cơ chế khác:** thiếu dữ liệu, downtime hoặc đường thông báo có làm cách nhìn khác đi không?

Không hạ mốc recovery chỉ vì một ảnh graph trông đã ổn. Nếu mốc lab 75 không còn phù hợp, cần điều chỉnh có lý do và kiểm tra lại các đường chuyển trạng thái, không chỉ làm dashboard hết màu đỏ.

Ví dụ với `max(last_5m)`, một đỉnh vẫn còn trong cửa sổ có thể giữ x trên recovery. Ví dụ với average, những điểm cũ còn đóng góp vào average. Một giá trị raw mới thấp chưa thay thế được x mà monitor thực so.

Nếu thông báo không xuất hiện dù trạng thái đổi, kiểm tra cấu hình thông báo và các cơ chế im lặng. Nếu trạng thái còn alert nhưng người xử lý đã hoàn thành một hành động, hãy đối chiếu kết quả hành động bằng tín hiệu thực thay vì mặc định monitor phải đổi ngay.

## 16. Bài thực hành trên metric lab

Bài thực hành dưới đây dùng tài nguyên, dữ liệu giả và danh tính được giao trong lab. Không cần tạo tải thật hoặc gửi thông báo tới người khác để học các bất đẳng thức.

**Bước 1 — Viết contract.** Chọn một gauge có đơn vị rõ. Ghi scope, grouping, evaluation window và phép tổng hợp. Phân biệt số raw với x sau đánh giá.

**Bước 2 — Chọn hành động của từng mức.** Viết ai cần biết warning, alert cần làm gì và recovery chứng minh điều gì. Nếu warning chưa có mục đích rõ, ghi đó là phần thiết kế còn thiếu thay vì thêm một mốc cho đủ bốn số.

**Bước 3 — Tính bảng một cấp.** Dùng ví dụ alert >85/recovery <=75 hoặc alert <10/recovery >=12. Điền trạng thái từ cả x và trạng thái trước. Đổi operator sang dạng có dấu bằng rồi tính lại đúng điểm biên.

**Bước 4 — Chuẩn bị cấu hình hai cấp.** Dùng mốc ở mục 7 làm ví dụ hoặc bộ số riêng có lý do. Ghi warning/critical cùng hai recovery và đơn vị tương ứng. Giữ critical của query và options khớp.

**Bước 5 — Kiểm tra khi có phạm vi triển khai.** Nếu được giao tạo monitor lab, dùng cơ chế kiểm tra/preview và danh tính phù hợp. Nếu chỉ được giao thiết kế, giữ kết quả ở mức cấu hình và bảng kỳ vọng; không gọi API thật hoặc tạo monitor vận hành.

**Bước 6 — Quan sát transition.** Ghi thời điểm, group, x, trạng thái trước/sau và cơ chế ngoài ngưỡng. Với dữ liệu thử, bảo đảm giữ đủ thời gian/điểm để tác động tới evaluation window thay vì mong một mẫu đơn điều khiển cả kết quả.

**Bước 7 — Kiểm tra thông báo trong phạm vi riêng.** Đối chiếu message preview hoặc đường kiểm chứng được phép cho từng nhánh. Nếu chưa được phép gửi, nêu rõ routing/delivery chưa thử; không bấm gửi thử tới người hoặc kênh thật.

**Bước 8 — Ghi kết quả và giới hạn.** Phân biệt bảng tính tay, cấu hình đã chuẩn bị, monitor đã lưu và transition đã quan sát. Kết quả validate hoặc lưu thành công không tự chứng minh ngưỡng có ý nghĩa vận hành.

Bản ghi lab có thể là:

```text
Metric và đơn vị:
Query/window/group:
Operator và bốn mốc:
Trạng thái ban đầu:

Lần đánh giá:
Group:
Khoảng dữ liệu được xét:
x sau tổng hợp:
Trạng thái trước:
Kết quả kỳ vọng:
Trạng thái quan sát nếu đã thử:
Missing data/delay/downtime liên quan:
Thông báo đã preview hoặc đã kiểm chứng:
Giới hạn còn lại:
```

Bài soạn hiện tại chưa thực thi các bước này trên tài khoản Datadog. Các ca thực hành dành cho người học trong phạm vi lab của họ.

## 17. Thay đổi ngưỡng cần giữ được lý do và cách quay lại

Một thay đổi mốc có thể làm monitor đang ổn thành cảnh báo hoặc làm trạng thái đang cảnh báo đủ điều kiện rời đi ở lần đánh giá phù hợp. Vì vậy, đọc trạng thái hiện tại và mục đích trước khi sửa.

Ví dụ ghi nhận thay đổi tự dựng:

```text
Vấn đề:
  x dao động sát mốc vào gây nhiều lần đổi trạng thái trong lab.

Thiết kế trước:
  Alert >85, chưa có recovery threshold riêng.

Thay đổi đề xuất:
  Thêm critical_recovery = 75 cho cùng query/window.

Tác động mong muốn:
  Giữ alert khi x mới xuống 84; chỉ hồi phục khi đạt x <=75.

Điều cần theo dõi:
  Thời gian giữ alert, ca không hồi phục được về mức nền,
  transition của từng group và nội dung thông báo.

Khôi phục:
  Lưu cấu hình trước và lý do chọn lại mốc nếu kết quả không phù hợp.
```

Giảm số thông báo chưa đủ để kết luận monitor tốt hơn. Nếu đổi ngưỡng làm bỏ sót tác động thực hoặc giữ alert quá lâu, cần đánh giá lại theo mục tiêu vận hành.

Đọc lại query và thresholds sau khi lưu để tránh đổi nhầm đơn vị hoặc chỉ sửa một field. Nếu quản lý monitor bằng mã/API, đối chiếu nguồn quản lý với tài nguyên đang chạy; không để lần áp dụng sau âm thầm trả về bộ mốc cũ.

Các cơ chế có thể khác giữa loại monitor. Ví dụ Event monitor mới có giới hạn riêng với recovery thresholds theo [Migrating to the New Events Features](https://docs.datadoghq.com/events/guides/migrating_to_new_events_features/). Không chuyển nguyên JSON metric alert trong bài sang một loại monitor khác chỉ vì giao diện cũng dùng chữ Warning/Alert.

## 18. Những cách hiểu cần tránh khi đọc kết quả

| Cách hiểu | Cách kiểm tra chính xác hơn |
|---|---|
| x đã dưới alert nên chắc phải OK | Xem recovery threshold, warning còn hiệu lực và trạng thái trước |
| Recovery threshold là số giây phải chờ | Xem đơn vị lượng số và các lựa chọn đánh giá riêng |
| `>` và `>=` chỉ khác cách viết | Thử đúng điểm bằng mốc vào/recovery |
| Một mẫu mới thấp chứng minh monitor đã hồi phục | Đọc x của query/window thực được đánh giá |
| Cả monitor OK nghĩa mọi group đều có dữ liệu khỏe | Kiểm tra scope, group state và cách xử lý missing data |
| Không có thông báo nghĩa không có alert | Đối chiếu trạng thái với downtime/routing/delivery |
| ALERT → WARNING là hồi phục hoàn toàn | Giữ nội dung và hành động tiếp cho mức warning |
| Mốc 85 dùng được cho mọi CPU metric | Kiểm tra fraction, percent hoặc kiểu lượng khác |
| Tăng khoảng hysteresis luôn làm monitor tốt hơn | Xem khả năng giữ cảnh báo lâu và bỏ qua tín hiệu thay đổi |
| Sửa màu dashboard đã sửa ngưỡng monitor | Đối chiếu cấu hình monitor độc lập |

Các câu hỏi này phục vụ việc học cách đọc và thiết kế monitor. Chúng không thay thế việc kiểm chứng một hệ thống thật hoặc ghi nhận Content QA chuyên môn đã được chạy.

## 19. Mẫu bàn giao bộ ngưỡng

```text
Mục đích phát hiện / tác động cần biết:
Người sở hữu và hành động theo mức:

Loại monitor:
Metric/data source và contract:
Filter / group keys:
Query, formula và lượng x thực được so:
Đơn vị của x:
Evaluation window / aggregation:
Delay, full-window và missing-data behavior:

Operator:
Warning:
Alert/Critical:
Warning recovery:
Alert/Critical recovery:
Điều kiện tại điểm bằng mốc:
Lý do chọn khoảng hysteresis:

Transition cần kiểm chứng:
Message cho warning/alert/alert-to-warning/recovery:
Routing và delivery đã kiểm tra hay chưa:
Downtime/auto-resolve liên quan:

Bảng fixture và kết quả mong đợi:
Kết quả thực đã quan sát:
Giới hạn chưa kiểm chứng:
Cấu hình trước / cách khôi phục / mốc rà soát:
```

Warning và alert cho biết mức cần chú ý từ kết quả query; recovery xác định khi nào tín hiệu đã cải thiện đủ để rời trạng thái tương ứng. Giữ rõ đơn vị, operator, cửa sổ và lịch sử trạng thái, rồi kiểm chứng cả chiều tăng lẫn chiều giảm. Bộ ngưỡng có thể giải thích được sẽ giúp nhóm vận hành phản ứng nhất quán hơn với dữ liệu và các thông báo họ nhận.
