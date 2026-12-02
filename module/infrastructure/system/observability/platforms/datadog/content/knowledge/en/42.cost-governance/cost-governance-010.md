# Đặt cảnh báo tăng trưởng và rà soát dữ liệu không còn cần thiết

Chi phí observability thay đổi theo cách hệ thống tạo, thu thập và sử dụng dữ liệu. Một đợt tăng trưởng khách hàng có thể làm usage tăng hợp lý; một cấu hình debug bị bỏ quên cũng có thể tạo đường tăng tương tự. Cảnh báo tốt giúp đội vận hành nhận ra thay đổi sớm, xác định ai chịu trách nhiệm và quyết định cần điều chỉnh điều gì.

Trong Datadog, việc này gắn với metrics, logs, APM traces, hạ tầng và các phép kiểm tra đang chạy. Mục tiêu của quản trị là duy trì lượng dữ liệu đủ để phát hiện sự cố, điều tra lỗi và độ trễ, đồng thời tránh trả tiền cho các tín hiệu không còn phục vụ nhu cầu cụ thể. Bài học xây dựng một vòng làm việc: đo đúng đại lượng, cảnh báo có ngữ cảnh, rà soát giá trị sử dụng, thay đổi trong phạm vi nhỏ và kiểm chứng kết quả.

## 1. Hai câu hỏi cần trả lời cùng nhau

Theo dõi tăng trưởng trả lời: “Dữ liệu hoặc chi phí nào đang tăng, tăng từ khi nào và có nằm trong dự kiến không?”

Rà soát dữ liệu trả lời: “Tín hiệu này còn giúp ai đưa ra quyết định nào, với mức chi tiết và thời gian lưu hiện tại?”

Chỉ có câu hỏi đầu sẽ tạo nhiều thông báo nhưng ít hành động. Chỉ có câu hỏi thứ hai sẽ bỏ sót sự tăng trưởng đột ngột giữa hai kỳ rà soát. Hai việc cần dùng chung thông tin về sản phẩm, phạm vi, owner và mục đích sử dụng.

Ví dụ, logs tăng gấp đôi sau một lần triển khai. Đội cần phân biệt ít nhất ba khả năng:

- Lưu lượng nghiệp vụ tăng gấp đôi, lượng log trên mỗi request ổn định.
- Lưu lượng giữ nguyên nhưng ứng dụng ghi thêm payload hoặc thông báo debug.
- Cùng một nguồn bị hai đường thu thập gửi trùng.

Ba nguyên nhân có thể tạo cùng một mức usage tổng, nhưng dẫn tới ba quyết định khác nhau: điều chỉnh kế hoạch, sửa cấu hình tạo dữ liệu, hoặc bỏ đường thu thập trùng.

## 2. Xác định chính xác đối tượng của cảnh báo

Trước khi mở trình tạo monitor, viết một mô tả đủ để người khác dựng lại phép đo:

| Thành phần | Câu hỏi cần trả lời | Ví dụ minh họa |
| --- | --- | --- |
| Sản phẩm và chiều sử dụng | Đang đo ingestion, indexing, tài nguyên hay lượt chạy? | Logs ingested bytes |
| Đơn vị | Byte, GB, host, span, lượt chạy hay tiền tệ? | GB theo quy ước thập phân |
| Phạm vi | Organization, môi trường, service hoặc team nào? | Organization thử nghiệm của đội Payments |
| Cửa sổ | Lượng trong một giờ, tốc độ hiện tại hay lũy kế tháng? | Lượng của từng giờ hoàn chỉnh |
| Mốc so sánh | Giới hạn kế hoạch, cùng giờ tuần trước hay lịch sử? | Các giờ tương đương trước thay đổi |
| Owner | Ai kiểm tra và ai có thể sửa nguồn phát sinh? | Nhóm sở hữu dịch vụ checkout |
| Phản ứng | Khi vượt ngưỡng phải làm gì? | Xác minh deploy và log level |

Các nhãn trong bảng là một thiết kế vận hành. Chỉ đưa tag vào query khi metric nguồn thực sự có tag đó; không suy rằng mọi estimated usage metric đều có đủ `service`, `env` hay `team`.

Một câu như “cảnh báo Datadog tăng 30%” còn thiếu đối tượng đo. Câu đầy đủ hơn là: “Theo dõi lượng logs ingested trong phạm vi đã chọn; đánh giá các cửa sổ giờ đã hoàn chỉnh; mở việc điều tra khi tăng đáng kể so với giờ tương đương và phần tăng tuyệt đối đủ lớn để cần xử lý.”

## 3. Dùng hai lớp tín hiệu có tốc độ cập nhật khác nhau

Estimated usage metrics của Datadog hỗ trợ theo dõi gần thời gian thực và phát hiện thay đổi sau deploy. Chúng là số ước tính, có thể khác billable usage. Khi truy vấn nhóm metric này, Datadog hướng dẫn dùng `sum` cho phép gộp theo không gian vì dữ liệu có thể tách thành nhiều timeseries. Ví dụ `datadog.estimated_usage.hosts` phản ánh số host duy nhất được thấy trong giờ gần nhất. [Estimated Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/)

Từ đó, nên tổ chức hai lớp:

| Lớp | Mục đích vận hành | Quyết định phù hợp |
| --- | --- | --- |
| Usage cập nhật nhanh | Phát hiện nguồn dữ liệu tăng hoặc giảm bất thường | Kiểm tra deploy, collector, tag, sampling, log level |
| Usage tính phí và dữ liệu chi phí | Đối chiếu kết quả theo chiều tính phí và kỳ thanh toán | Kiểm tra kế hoạch, phân bổ và tác động thực tế |

Không gán cho lớp thứ nhất độ chính xác của hóa đơn. Không chờ lớp thứ hai mới điều tra một nguồn đang phát sinh nhanh.

Bill Overview phân biệt estimated cost to date với projected total cuối tháng, đồng thời cho phép xem theo billing dimension và kỳ thanh toán. Khi dùng trang này, giữ nguyên chiều sử dụng và kỳ so sánh để nối kết kết quả với cảnh báo. [Bill Overview](https://docs.datadoghq.com/account_management/plan_and_usage/bill_overview/)

Cloud Cost monitors cần Cloud Cost Management được thiết lập. Các loại monitor dựa trên dữ liệu billing hoàn chỉnh có cửa sổ đánh giá trễ 48 giờ theo tài liệu hiện hành. Các khả năng real-time riêng cho nguồn chi phí ước tính không có nghĩa mọi dữ liệu chi phí Datadog đều cập nhật tức thời. [Cloud Cost Monitor](https://docs.datadoghq.com/monitors/types/cloud_cost/)

Trong runbook, ghi thời điểm mới nhất mà từng nguồn dữ liệu đã bao phủ. Nếu một thay đổi xảy ra sáng nay, biểu đồ chi phí chưa thể hiện thay đổi đó có thể chỉ phản ánh độ trễ dữ liệu.

## 4. Chọn loại phát hiện theo câu hỏi cần trả lời

Datadog có threshold để so với ngưỡng cố định và change để so thay đổi tuyệt đối hoặc phần trăm. Phép tổng hợp theo thời gian trong monitor có thể là trung bình, nhỏ nhất, lớn nhất hoặc tổng; lựa chọn này quyết định giá trị được đem so ngưỡng. [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/)

Bảng sau là hướng thiết kế cho quản trị usage, không phải bộ thông số mặc định:

| Nhu cầu | Cách tiếp cận | Điều cần kiểm tra |
| --- | --- | --- |
| Giới hạn kế hoạch đã rõ | Threshold | Ngưỡng có đúng đơn vị và cửa sổ không? |
| Phát hiện bước nhảy sau thay đổi | Change | Mốc trước đó có đại diện không? |
| Usage có nhịp ngày hoặc tuần | Anomaly | Có lịch sử và chu kỳ ổn định không? |
| Cần thời gian chuẩn bị trước mức dự kiến | Forecast | Xu hướng có đủ bền để dự báo không? |
| Nguồn mới chưa có lịch sử | Ngưỡng ban đầu và review thủ công | Ai hiệu chỉnh sau giai đoạn quan sát? |

Không cần tạo đủ mọi loại monitor cho mỗi sản phẩm. Bắt đầu từ câu hỏi quan trọng nhất và bổ sung khi xuất hiện một khoảng trống quan sát cụ thể.

Một ngưỡng tổng giúp nhận biết quy mô; một tín hiệu thay đổi giúp nhận biết tốc độ tăng. Nếu cả hai cùng gửi tới một nơi, ghi rõ chúng có thể cùng mô tả một sự kiện để tránh mở hai cuộc điều tra riêng.

## 5. Phân biệt phép gộp theo không gian và theo thời gian

Giả sử tại cùng một thời điểm, usage được tách thành ba series độc lập thuộc ba phạm vi con. Cộng các series là câu hỏi: “Tổng của các phạm vi tại thời điểm này là bao nhiêu?”

Sau đó, tính trung bình các điểm tổng trong một giờ lại là câu hỏi khác: “Trong giờ đó, quy mô trung bình là bao nhiêu?”

Ví dụ cấu hình dự kiến cho một metric kiểu gauge:

```text
Metric nguồn: datadog.estimated_usage.hosts
Query hiển thị: sum:datadog.estimated_usage.hosts{*}
Phạm vi: organization được chọn, đã xác minh phạm vi dữ liệu
Tổng hợp không gian: sum
Tổng hợp thời gian: average
Cửa sổ đánh giá minh họa: 1 giờ
Ngưỡng minh họa: lớn hơn 120 host
```

Ngưỡng 120 chỉ dùng để giải thích cách đọc. Trong ví dụ này, vượt ngưỡng có nghĩa trung bình của giá trị query trong cửa sổ vượt 120. Nó không có nghĩa mọi điểm đều vượt 120, không phải tổng host-hour và không phải billable host cuối kỳ.

Với dữ liệu thể hiện tốc độ, muốn có lượng trong cửa sổ phải quy đổi đúng theo thời gian và kiểu metric. Với dữ liệu đã là lượng theo khoảng, cộng thêm một lần không đúng có thể làm kết quả sai. Trước khi dùng `sum`, rollup hay chuyển đổi count/rate, kiểm tra metadata và mô tả nguồn.

Một kiểm tra thực tế là lấy một cửa sổ ngắn đã biết lượng dữ liệu, tính tay một giá trị đối chứng và so với query. Nếu 10 phút phát sinh khoảng 1 GB mà query cho 60 GB, cần giải quyết cách tổng hợp trước khi chọn ngưỡng.

## 6. Kết hợp mức tăng tương đối và tác động tuyệt đối

Với hai cửa sổ tương đương, đặt:

```text
U_now  = lượng sử dụng ở cửa sổ hiện tại
U_base = lượng sử dụng ở cửa sổ tham chiếu
Delta  = U_now - U_base

Growth_percent = 100 × Delta / U_base, khi U_base > 0
```

Ví dụ:

| Mức nền | Hiện tại | Phần tăng | Tăng trưởng | Nhận xét vận hành |
| --- | --- | --- | --- | --- |
| 0,01 GB/giờ | 0,03 GB/giờ | 0,02 GB/giờ | 200% | Tỷ lệ cao nhưng quy mô còn nhỏ |
| 100 GB/giờ | 130 GB/giờ | 30 GB/giờ | 30% | Phần tăng tuyệt đối đáng điều tra |
| 0 GB/giờ | 2 GB/giờ | 2 GB/giờ | Không xác định | Nguồn mới, cần kiểm tra riêng |

Một chính sách minh họa có thể yêu cầu cả phần tăng tương đối lẫn phần tăng tuyệt đối đạt mức cần xử lý. Đây là logic nghiệp vụ cần được ánh xạ vào khả năng query hoặc phối hợp monitor đang dùng; không giả định một ô nhập ngưỡng phần trăm tự áp thêm điều kiện tuyệt đối.

Nếu chưa thể triển khai điều kiện kết hợp một cách rõ ràng, có thể dùng một cảnh báo dễ giải thích và đặt điều kiện còn lại trong bước phân loại của runbook. Ghi rõ cách đó để người nhận hiểu vì sao một cảnh báo được hạ mức ưu tiên.

Không thay mẫu số bằng một số rất nhỏ tùy tiện để làm phép chia chạy được. Khi mức nền bằng không, xử lý như nguồn mới; khi mức nền thiếu dữ liệu, xử lý như thiếu dữ liệu.

## 7. So sánh các cửa sổ tương đương

Một cửa sổ phù hợp cần tương đương về độ dài, thời điểm, phạm vi và trạng thái dữ liệu. So 10 phút đầu giờ hiện tại với cả giờ trước sẽ tạo ra mức giảm giả. So giờ cao điểm thứ Hai với rạng sáng Chủ nhật có thể tạo ra mức tăng không cần hành động.

Trong thực hành:

1. Chọn cửa sổ đã hoàn chỉnh theo nguồn đang đo.
2. Dùng cùng múi giờ và cùng quy ước thời gian.
3. Giữ nguyên scope và cách group.
4. Xem deploy, chiến dịch, lịch batch và ngày nghỉ có làm mốc tham chiếu khác thường không.
5. Ghi chú ngoại lệ đã biết cùng ngày kết thúc.

Một chiến dịch chỉ kéo dài hai ngày không nên trở thành lý do tắt cảnh báo vô thời hạn. Có thể điều chỉnh tạm kế hoạch hoặc phạm vi xử lý, nhưng phải biết lúc nào quay về quy tắc thông thường.

Với tổng lũy kế tháng, giá trị vốn tăng theo thời gian và thường đổi chu kỳ khi sang tháng mới. So trực tiếp giá trị cuối tháng trước với đầu tháng sau sẽ trả lời sai câu hỏi. Hãy tách lượng từng ngày, tổng từ đầu kỳ và dự phóng; mỗi biểu đồ cần nhãn riêng.

## 8. Dùng anomaly và forecast khi có nền dữ liệu phù hợp

Anomaly monitor sử dụng lịch sử, có thể xét xu hướng và chu kỳ ngày hoặc tuần. Metric mới có thể cho kết quả kém vì chưa có nền lịch sử. Trình soạn thảo cung cấp Historical View và Evaluation Preview để quan sát hành vi mô hình trước khi chọn điều kiện kích hoạt. [Anomaly Monitor](https://docs.datadoghq.com/monitors/types/anomaly/)

Với usage có nhịp rõ, hãy xem lại các giai đoạn mà đội đã biết nguyên nhân: một ngày bình thường, một lần deploy lỗi và một đợt tải tăng được lên kế hoạch. Câu hỏi cần trả lời là cấu hình dự kiến có giúp người nhận phân biệt ba trường hợp này hay không. Nếu tuần nào cũng báo cùng một đợt batch hợp lệ, hãy xem lại scope và nhịp tham chiếu.

Forecast monitor dự đoán giá trị tương lai cùng khoảng sai lệch; nó phù hợp hơn với xu hướng hoặc mẫu lặp lại. Evaluation Preview hiển thị cả dữ liệu lịch sử và phần dự báo, giúp xem điểm vượt ngưỡng dự kiến. [Forecast Monitor](https://docs.datadoghq.com/monitors/types/forecasts/)

Một dự báo usage chạm mức kế hoạch sau một tuần tạo thời gian để điều tra. Dự báo đó vẫn phụ thuộc vào việc hành vi tiếp tục tương tự. Một lần thay đổi sampling, lịch chạy hoặc giá trị tag có thể làm giả định trước đó không còn phù hợp.

Không diễn giải mọi đường dự báo là dự báo hóa đơn. Muốn bàn về chi phí, cần biết đơn vị tính phí, phần cam kết, các khoản bao gồm và dữ liệu chi phí đang dùng. Với bài toán kỹ thuật, có thể bắt đầu bằng dự báo đại lượng usage và ghi rõ giới hạn đó.

## 9. Chừa thời gian xử lý trước khi chạm mức kế hoạch

Ngưỡng chỉ hữu ích khi đội còn thời gian hành động. Một cách lập kế hoạch đơn giản là:

```text
Thời gian cần chừa =
  độ trễ dữ liệu
  + thời gian phát hiện và nhận việc
  + thời gian điều tra
  + thời gian triển khai thay đổi
  + thời gian kiểm chứng
```

Các thành phần trên cần dựa vào cách đội thực sự vận hành. Một cấu hình có thể đổi trong vài phút khác với một thay đổi instrumentation cần qua pipeline phát hành.

Nếu dữ liệu tăng 10 đơn vị mỗi ngày và cần ba ngày để xử lý, cảnh báo đúng lúc chạm giới hạn sẽ đến quá muộn. Đặt mức cảnh báo sớm hơn hoặc bổ sung theo dõi xu hướng để có khoảng xử lý. Đây là phép lập kế hoạch theo giả định tốc độ tăng, không bảo đảm tốc độ ấy sẽ giữ nguyên.

Tách cảnh báo cần xem xét trong giờ làm việc với trường hợp cần phản ứng ngay. Usage tăng hợp lệ nhưng cần cập nhật dự toán có thể đi vào hàng đợi review. Một vòng lặp tạo dữ liệu không giới hạn kèm ảnh hưởng vận hành có thể cần xử lý sớm hơn. Người nhận phải biết tiêu chí nâng mức.

## 10. Thiết kế freshness, no-data và recovery

Usage giảm có thể do tối ưu thành công, nhưng cũng có thể do collector ngừng gửi. Vì vậy, cùng một biểu đồ giảm cần kiểm tra thêm dữ liệu có còn đến đúng kỳ và chức năng quan sát có còn hoạt động.

Đối với mỗi nguồn, xác định:

| Tình trạng | Cách đọc | Hành động |
| --- | --- | --- |
| Có dữ liệu mới, lượng giảm như dự kiến | Có thể là kết quả thay đổi | Kiểm tra các tiêu chí chất lượng |
| Điểm mới nhất quá cũ | Chưa biết usage hiện tại | Điều tra đường thu thập hoặc nguồn báo cáo |
| Query không có series sau khi đổi filter | Có thể sai scope hoặc tag | Kiểm tra query và phạm vi |
| Nguồn bị ngừng theo kế hoạch | Thay đổi có chủ đích | Đóng việc sau khi xác minh phụ thuộc |
| Chi phí chưa đổi, usage đã giảm | Có thể đang chờ cập nhật hoặc có cách tính khác | Đối chiếu đúng kỳ và chiều tính phí |

Datadog cho phép trì hoãn đánh giá bằng evaluation delay; khoảng đánh giá được dịch về quá khứ theo độ trễ đã cấu hình. Dùng tùy chọn này khi nguồn tới chậm có căn cứ, và xem lại ý nghĩa cửa sổ sau khi đặt. [Monitor Configuration](https://docs.datadoghq.com/monitors/configuration/)

Đừng bù dữ liệu thiếu thành số không chỉ để biểu đồ trông liên tục. Chỉ coi thiếu là không khi ngữ nghĩa nguồn cho phép và đã xác minh đường báo cáo vẫn khỏe.

Recovery cũng cần rõ nghĩa. Với threshold, có thể chọn mức phục hồi thấp hơn mức kích hoạt khi loại monitor hỗ trợ, sau đó kiểm tra preview và cấu hình thực tế. Về quy trình, yêu cầu thêm một khoảng quan sát phù hợp trước khi đóng công việc. Một monitor đã phục hồi không tự chứng minh nguyên nhân đã được sửa hoặc chất lượng tín hiệu còn đầy đủ.

## 11. Group theo phạm vi có thể giao trách nhiệm

Một cảnh báo toàn organization có thể phát hiện tổng tăng nhưng khó chỉ ra người xử lý. Một cảnh báo cho từng pod hoặc request lại có thể tạo quá nhiều nhóm ngắn hạn.

Chọn scope dựa trên quyền thay đổi thực tế:

- Nhóm sở hữu service có thể sửa log level hoặc instrumentation của service đó.
- Nhóm nền tảng có thể sửa đường thu thập và chuẩn tag dùng chung.
- Người quản trị organization có thể điều tra chiều tính phí và phân bổ tổng.
- Nhóm sở hữu phép kiểm tra có thể đánh giá lịch chạy và độ bao phủ của test.

Nếu dữ liệu nguồn có các dimension phù hợp, dùng chúng để chia phạm vi. Nếu không có, giữ monitor ở mức mà nguồn hỗ trợ rồi thêm liên kết drill-down tới dữ liệu khác. Đừng tạo filter có vẻ hợp lý nhưng không khớp metric: query rỗng sẽ che mất tín hiệu thay vì phân bổ được trách nhiệm.

Mỗi monitor cần một owner chính và một tuyến tiếp nhận khi owner chưa xác định. Một giá trị “unallocated” hoặc thiếu team nên tạo việc làm rõ trách nhiệm; không tự diễn giải phần đó là usage bằng không.

## 12. Thông báo phải chứa quyết định tiếp theo

Một thông báo chỉ ghi “usage cao” buộc người nhận dựng lại toàn bộ ngữ cảnh. Nội dung hữu ích hơn gồm đại lượng, scope, cửa sổ, mốc so sánh, thời điểm bắt đầu và bước đầu tiên.

Mẫu dưới đây là nội dung minh họa; các chỗ trong ngoặc vuông cần được thay bằng giá trị hoặc biến thực sự hỗ trợ bởi loại monitor đang dùng:

```text
Tên: Tăng trưởng ingestion cần kiểm tra — [phạm vi]

Đại lượng: [đơn vị sử dụng, nguồn dữ liệu]
Cửa sổ đánh giá: [thời gian, múi giờ, độ trễ]
Hiện tại: [giá trị và đơn vị]
Mốc so sánh: [giá trị, cửa sổ tham chiếu]
Phần tăng: [giá trị tuyệt đối và phần trăm nếu xác định]
Dữ liệu bao phủ đến: [timestamp hoặc liên kết nguồn]

Owner xử lý: [nhóm]
Bối cảnh đã biết: [deploy, batch, chiến dịch nếu có]
Bước đầu: xác minh scope, freshness và thay đổi gần thời điểm tăng.
Điều tra: [dashboard usage] [runbook] [lịch sử thay đổi]
Tiêu chí hoàn tất: nguyên nhân rõ, biện pháp có owner,
usage ổn định và các kiểm tra chất lượng đạt.
```

Không đưa payload log, thông tin xác thực hoặc dữ liệu người dùng vào thông báo chi phí. Một liên kết tới truy vấn đã giới hạn scope thường đủ cho người có quyền xem tiếp.

Quy tắc nhắc lại phải gắn với hành động chưa hoàn tất. Nếu một vấn đề được nhận xử lý rồi, cập nhật tiến độ và thời điểm kiểm tra tiếp theo. Tránh để nhiều cảnh báo trùng nguyên nhân khiến các đội cùng thay đổi sampling hoặc filter mà không biết nhau.

## 13. Runbook điều tra tăng trưởng trong sáu bước

### Bước 1: Xác minh phép đo

Kiểm tra metric hoặc bảng chi phí, đơn vị, scope, thời điểm mới nhất, cách tổng hợp và cửa sổ. So với một nguồn đối chứng phù hợp, chẳng hạn số event tại nguồn hoặc biểu đồ cùng đại lượng ở góc nhìn khác.

Nếu query sai, sửa phép đo và ghi lại nguyên nhân. Đừng bắt đầu bằng giảm dữ liệu để làm giá trị sai xuống dưới ngưỡng.

### Bước 2: Xác định phần đóng góp

Tách tổng theo dimension có sẵn để tìm phạm vi đóng góp phần tăng lớn nhất. Xem cả quy mô hiện tại và phần chênh lệch. Một service lớn nhưng ổn định có thể ít liên quan hơn một service nhỏ vừa tăng đột ngột.

Giữ một dòng tổng không group làm đối chứng. Khi thay cách group hoặc filter, kiểm tra các phần có khớp với tổng trong cùng điều kiện không. Chênh lệch có thể cho thấy thiếu tag, sai scope hoặc thay đổi cách đo.

### Bước 3: Đặt cạnh nhu cầu nghiệp vụ

Đối chiếu với request, job, giao dịch hoặc tài nguyên đang hoạt động. Chọn mẫu số cùng scope và cửa sổ:

```text
Cường độ dữ liệu =
  lượng dữ liệu trong cửa sổ
  / số đơn vị công việc trong cùng cửa sổ
```

Đây là chỉ báo chẩn đoán. Nó không thay thế usage tính phí. Khi mẫu số bằng không hoặc thiếu, không xuất một tỷ lệ giả; điều tra nguồn nền, job không gắn request hoặc vấn đề dữ liệu.

Nếu request tăng 80% còn logs tăng 85%, nguồn tăng có thể chủ yếu do nhu cầu. Nếu request giữ nguyên còn logs tăng 200%, kiểm tra lượng log trên mỗi công việc trước.

### Bước 4: Ghép mốc thời gian với thay đổi

Tìm deploy, thay đổi cấu hình, collector mới, tag mới, lịch chạy mới hoặc phạm vi môi trường được mở rộng. Một sự trùng thời điểm là giả thuyết để kiểm tra, chưa đủ chứng minh nguyên nhân.

Ví dụ, tag mới có thể xuất hiện đúng lúc custom metrics tăng nhưng không có nhiều giá trị khác nhau. Cần xem cardinality hoặc đơn vị tương ứng của mô hình usage và đường tạo dữ liệu thực tế.

### Bước 5: Chọn thay đổi nhỏ có thể đo

Ghi rõ đối tượng, cấu hình trước và sau, kết quả mong đợi, điều kiện dừng và cách khôi phục. Ưu tiên bỏ một nguồn trùng đã chứng minh hoặc tắt debug của một service trước khi áp dụng chính sách rộng.

Đừng sửa nhiều lớp cùng lúc nếu không cần thiết: vừa giảm log tại ứng dụng, vừa đổi index, vừa đổi retention sẽ khiến việc quy kết tác động khó hơn.

### Bước 6: Xác minh và đóng vòng

Quan sát usage sau khi đủ cửa sổ và đủ độ trễ; chạy các kiểm tra chất lượng đã đặt trước. Sau đó đối chiếu dữ liệu tính phí khi nguồn đó đã cập nhật.

Đóng việc với nguyên nhân, thay đổi đã làm, phạm vi tác động, owner và bằng chứng. Nếu nguyên nhân là tăng trưởng hợp lệ, quyết định hoàn tất có thể là cập nhật kế hoạch và ngưỡng, kèm lý do và ngày rà soát tiếp theo.

## 14. Tạo danh sách dữ liệu cần rà soát

Không phải mọi dữ liệu đáng tối ưu đều tạo spike. Một nguồn dư thừa có thể giữ mức cao ổn định nhiều tháng. Vì thế, cần một đợt rà soát định kỳ ngoài cơ chế cảnh báo.

Metrics Catalog hỗ trợ xem metadata, tags, source và related assets; có thể tìm metric lớn hoặc tăng mạnh. Query Activity đánh dấu việc không được truy vấn trong các khoảng 30, 60 hoặc 90 ngày. Tuy nhiên, metric vẫn được coi là used nếu tồn tại trong một asset dù asset chưa được truy vấn gần đây. [Metrics Catalog](https://docs.datadoghq.com/metrics/catalog/)

Dùng các thông tin đó để tạo ứng viên, sau đó tìm thêm bằng chứng:

| Dấu hiệu ứng viên | Giả thuyết cần xác minh | Người cần tham gia |
| --- | --- | --- |
| Không có truy vấn gần đây | Nhu cầu đã hết hoặc chu kỳ dùng dài | Owner và người trực vận hành |
| Metric có nhiều giá trị tag mới | Có dimension quá chi tiết | Nhóm instrumentation |
| Logs debug tăng đều | Cấu hình tạm thời chưa hết hạn | Nhóm ứng dụng |
| Cùng event xuất hiện qua hai tuyến | Thu thập trùng | Nhóm nền tảng |
| Môi trường thử nghiệm đã ngừng dùng | Collector hoặc lịch test còn chạy | Owner môi trường |
| Trace hoặc log chỉ phục vụ điều tra cũ | Nhu cầu tạm thời đã kết thúc | Người phụ trách điều tra |
| Kiểm tra định kỳ theo đường dẫn cũ | Test không còn đại diện luồng hiện tại | Owner trải nghiệm cần bảo vệ |

Một metric không được truy vấn 90 ngày vẫn có thể dùng cho xử lý sự cố hiếm, báo cáo theo quý hoặc runbook chưa cần kích hoạt. Ngược lại, một dashboard chứa metric không có nghĩa mọi tag của metric đều cần giữ. Rà soát phải đi xuống mức nhu cầu thực tế.

## 15. Đọc dependency trước khi đề xuất ngừng thu thập

Với mỗi ứng viên, trả lời bốn nhóm câu hỏi.

**Ai dùng và dùng khi nào?** Xác định owner, người trực, người điều tra sự cố và các công việc định kỳ. Xem các consumer ngoài giao diện như API hoặc hệ thống báo cáo riêng nếu tổ chức có sử dụng.

**Dữ liệu tham gia quyết định nào?** Có monitor, SLO, notebook, dashboard, phép đối soát hoặc runbook nào phụ thuộc không? Dữ liệu có phải mẫu duy nhất giúp tìm lỗi hiếm hay đường gọi chậm không?

**Mức chi tiết nào cần giữ?** Có thật sự cần phân tích theo từng request, từng instance hoặc một tag thay đổi liên tục không? Có thể giữ mức service, route đã chuẩn hóa hoặc vùng triển khai mà vẫn trả lời câu hỏi không?

**Có điều kiện giữ lại nào đã được thống nhất không?** Kiểm tra chính sách lưu dữ liệu và cam kết nội bộ đang áp dụng. Nếu chưa rõ, ghi ứng viên là chờ làm rõ thay vì tự kết luận có thể xóa.

Phân biệt ba hành động: ngừng tạo dữ liệu mới, thay đổi cách index dữ liệu mới và xử lý dữ liệu đã tồn tại. Chúng có thể có hiệu lực, quyền thao tác và hệ quả khác nhau. Một thay đổi cấu hình hôm nay không tự động làm biến mất mọi bản sao hoặc khôi phục những gì trước đó chưa được giữ.

## 16. Chọn đúng lớp điều chỉnh

Không phải biện pháp nào cũng tác động vào đại lượng đang cảnh báo. Trước khi sửa, viết câu: “Thay đổi này dự kiến làm giảm đại lượng nào, ở lớp nào?”

### Giảm dữ liệu phát sinh hoặc gửi trùng

Nếu cùng một event đang được gửi hai lần, xác minh một tuyến có đủ phạm vi và độ tin cậy rồi loại tuyến trùng. Nếu ứng dụng ghi debug không còn cần, thu hẹp ở nguồn sẽ tác động khác với chỉ thay đổi khả năng tìm kiếm về sau.

Bằng chứng cần có gồm một số event đối chiếu, đường đi của từng tuyến và các trường quan trọng còn được giữ. Hai event có nội dung giống nhau chưa chắc trùng nếu chúng mô tả hai bước nghiệp vụ riêng.

### Thu hẹp tag được index cho custom metrics

Metrics without Limits tách việc ingest và index, cho phép chọn tag còn query được. Tag bị loại khỏi indexing không còn dùng để lọc hoặc group trong các truy vấn tương ứng. Vì vậy, rà soát các truy vấn phụ thuộc trước khi lưu cấu hình; đối chiếu đơn vị của mô hình tính phí đang áp dụng. [Metrics without Limits](https://docs.datadoghq.com/metrics/metrics-without-limits/)

Ví dụ, owner xác nhận metric độ trễ chỉ cần phân tích theo service và vùng, còn tag định danh bản chạy không phục vụ consumer nào. Đây là ứng viên thử thu hẹp dimension. Kết quả cần đo gồm usage mục tiêu và khả năng trả lời các truy vấn đã thống nhất, thay vì chỉ nhìn tổng giảm.

### Điều chỉnh log indexing

Exclusion filter loại log khỏi index; log đã bị exclude vẫn có thể đi qua Live Tail, sinh metric hoặc được archive theo cấu hình. Vì vậy, giảm indexed logs không đồng nghĩa chặn log trước ingestion. Thứ tự index và exclusion filter cũng ảnh hưởng log nào được xử lý. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/)

Nếu cảnh báo nằm ở ingestion, cần đánh giá nơi giảm trước khi dữ liệu vào Datadog. Nếu vấn đề là indexing, có thể xem lớp index phù hợp. Trong cả hai trường hợp, xác định loại event cần bảo vệ và cách kiểm tra sau thay đổi; không dùng một filter rộng chỉ vì nó làm biểu đồ giảm nhanh.

### Điều chỉnh APM retention hoặc ingestion

Retention filters xử lý spans sau ingestion và không thay đổi dữ liệu Agent đã gửi vào Datadog. Muốn giảm ingestion cần dùng điều khiển ingestion phù hợp. [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/)

Trước khi giảm, chọn các lỗi hiếm, trace chậm và luồng nghiệp vụ cần còn điều tra được. Theo dõi riêng đại lượng ingestion và indexing để biết thay đổi có tác động đúng mục tiêu hay không.

### Rà soát lịch và phạm vi phép kiểm tra

Với các phép kiểm tra được đội cấu hình chạy định kỳ hoặc trong CI, xem lại mục đích của tần suất, vị trí chạy và môi trường đích. Một đường dẫn đã ngừng sử dụng có thể là ứng viên bỏ; một luồng thanh toán vẫn cần bảo vệ có thể chỉ cần điều chỉnh một phần lịch.

Đánh giá tác động tới thời gian phát hiện lỗi và độ bao phủ. Giảm số lần chạy có thể giúp usage thấp hơn nhưng cũng kéo dài thời gian chờ phát hiện một lỗi. Ghi sự đánh đổi này vào quyết định thay vì chỉ ghi phần giảm.

## 17. Ưu tiên theo lợi ích có thể chứng minh

Có thể phân loại ứng viên bằng bốn yếu tố:

| Yếu tố | Bằng chứng nên thu thập |
| --- | --- |
| Quy mô tránh được | Usage của đúng tập dữ liệu và cửa sổ |
| Giá trị còn lại | Consumer, quyết định và tình huống cần dữ liệu |
| Mức chắc chắn | Nguyên nhân đã xác minh hay mới là phỏng đoán |
| Chi phí thực hiện | Thời gian thay đổi, phối hợp, kiểm chứng và khôi phục |

Một nguồn trùng có owner rõ, chiếm phần lớn ingestion và không bổ sung dữ liệu riêng thường là ứng viên tốt để làm trước. Một tập nhỏ dùng cho lỗi hiếm, owner chưa xác định và chưa có phương án thay thế cần được điều tra thêm.

Không lấy phần trăm giảm một đại lượng rồi áp trực tiếp lên toàn bộ hóa đơn. Phần giảm usage có thể nằm trong mức đã cam kết hoặc chỉ tác động một chiều tính phí. Trong báo cáo kỹ thuật, tách “giảm lượng phát sinh”, “giảm usage ghi nhận” và “thay đổi chi phí quan sát được”.

Nếu muốn ước lượng chi phí trước khi làm, dùng thông tin hiện hành của chính organization và ghi các giả định. Khi chưa có dữ liệu đó, vẫn có thể ưu tiên theo lượng dữ liệu tránh được và giá trị quan sát; không cần tự đặt đơn giá.

## 18. Lập hồ sơ thay đổi đủ để đối chiếu

Mỗi quyết định nên có một bản ghi ngắn, ví dụ:

```text
Ứng viên: checkout debug payload
Owner: nhóm Payments
Lý do xem xét: usage tăng sau deploy; nhu cầu debug đã kết thúc
Phạm vi: một service và môi trường đã xác minh
Đại lượng mục tiêu: logs ingestion, GB/giờ
Mức nền: các giờ hoàn chỉnh có tải tương đương trước thay đổi

Phụ thuộc đã kiểm tra:
- monitor/SLO liên quan
- dashboard, notebook và truy vấn thường dùng
- runbook điều tra lỗi và consumer khác
- chính sách giữ dữ liệu áp dụng cho phạm vi

Thay đổi: khôi phục log level và tắt payload debug tại nguồn
Kỳ vọng: giảm phần dữ liệu debug; giữ các event nghiệp vụ cần thiết
Thử trước: phạm vi nhỏ, có khả năng so với nhóm đối chứng phù hợp
Điều kiện dừng: mất event quan trọng hoặc phá vỡ điều tra/cảnh báo
Khôi phục: phục hồi cấu hình nguồn trước thay đổi
Lịch kiểm chứng: sau đủ cửa sổ usage và sau khi dữ liệu chi phí cập nhật
```

Khôi phục cấu hình giúp giữ lại dữ liệu phát sinh tiếp theo; nó không tạo lại được event đã không thu thập trong thời gian thay đổi. Vì vậy, “có rollback” không đủ để bỏ qua bước xác định loại dữ liệu cần bảo vệ.

Đừng để ghi chú “tạm thời” đứng một mình. Ghi ngày hết hạn, owner và hành động khi hết hạn. Cấu hình tạm sẽ dễ trở thành cấu hình lâu dài nếu không ai chịu trách nhiệm kết thúc.

## 19. Kiểm chứng cả lượng dữ liệu và chất lượng quan sát

Bảng kiểm chứng nên được thống nhất trước khi thay đổi:

| Trục kiểm chứng | Ví dụ bằng chứng |
| --- | --- |
| Usage mục tiêu | Lượng của đúng scope giảm sau đủ độ trễ |
| Nhu cầu nghiệp vụ | Request hoặc job không giảm tương ứng ngoài dự kiến |
| Tín hiệu quan trọng | Các loại lỗi và luồng chậm đã chọn vẫn quan sát được |
| Truy vấn phụ thuộc | Filter/group cần thiết vẫn trả kết quả đúng |
| Phát hiện sự cố | Monitor và SLO liên quan vẫn có dữ liệu đúng nghĩa |
| Điều tra liên tín hiệu | Các ví dụ cần nối log với trace vẫn thực hiện được |
| Sức khỏe thu thập | Không có khoảng trống hoặc nguồn gửi bị lỗi |
| Chi phí | Đối chiếu đúng billing dimension khi dữ liệu đã cập nhật |

Với lỗi hiếm, không thấy lỗi trong vài giờ bình thường không chứng minh dữ liệu còn đủ. Dùng các tình huống kiểm thử đã được phép trong môi trường phù hợp hoặc các ví dụ lỗi đã biết còn nằm trong thời gian truy vấn. Không tạo lỗi lên hệ thống thật chỉ để hoàn thành một việc tối ưu chi phí.

Một tiêu chí hoàn tất hợp lý có dạng: “Usage mục tiêu giảm ở các cửa sổ tương đương; không có consumer đã xác định bị hỏng; các tình huống quan sát cần bảo vệ đạt; owner chấp nhận kết quả; bước đối chiếu chi phí có lịch và người phụ trách.”

Nếu giảm usage nhưng mất một phân đoạn điều tra quan trọng, ghi kết quả là chưa đạt và xử lý theo điều kiện dừng. Không đổi tiêu chí sau khi thấy biểu đồ chỉ để kết luận thay đổi thành công.

## 20. Tình huống minh họa: logs tăng sau deploy

Các số dưới đây là dữ liệu giả định để luyện cách phân tích. Quy ước 1 GB bằng một tỷ byte.

Một service có khoảng 100.000 request mỗi giờ. Trước deploy, lượng log là 0,8 GB mỗi giờ; sau deploy là 1,6 GB mỗi giờ, kéo dài trong nhiều cửa sổ hoàn chỉnh. Request và số instance giữ gần mức trước.

Tính phần tăng:

```text
Delta = 1,6 - 0,8 = 0,8 GB/giờ
Growth = 100 × 0,8 / 0,8 = 100%

Trước: 0,8 × 1.000.000.000 / 100.000 = 8.000 byte/request
Sau:   1,6 × 1.000.000.000 / 100.000 = 16.000 byte/request
```

Cường độ log tăng gấp đôi trong khi nhu cầu chính gần như ổn định. Đây là lý do ưu tiên kiểm tra cách tạo log và đường thu thập.

Đội có một quy tắc cảnh báo minh họa: xem xét khi lượng theo cửa sổ vượt 1,2 GB/giờ và mức tăng so với cửa sổ tham chiếu đạt mức cần xử lý. Các giá trị được xác nhận qua biểu đồ usage và đối chiếu nguồn, không suy từ số event tìm thấy trong index.

Quá trình điều tra:

1. Xác nhận timestamp nguồn, scope và các cửa sổ đã hoàn chỉnh.
2. Tách phần tăng tới service liên quan bằng dữ liệu hỗ trợ scope đó.
3. Đối chiếu mốc deploy và thay đổi cấu hình.
4. Tìm thấy debug payload được bật để xử lý một vấn đề trước đó.
5. Owner xác nhận nhu cầu debug đã hết; event nghiệp vụ và thông báo lỗi có đường ghi riêng cần giữ.
6. Thử khôi phục cấu hình trên phạm vi nhỏ, kiểm tra các event bảo vệ và các truy vấn phụ thuộc.
7. Mở rộng sau khi bằng chứng đạt, rồi theo dõi usage ở tải tương đương.

Sau thay đổi, lượng log về khoảng 0,85 GB mỗi giờ. Đội không hứa hóa đơn giảm đúng tỷ lệ 46,875% chỉ từ hai con số 1,6 và 0,85. Họ ghi phần usage tránh được, chờ nguồn chi phí đủ cập nhật và đối chiếu riêng với chiều tính phí.

Nếu thay đổi được thực hiện chỉ bằng exclusion ở index, ingestion có thể vẫn giữ mức cao. Ví dụ này cho thấy việc xác định đúng lớp cần giảm phải đi trước việc lựa chọn nút cấu hình.

Sau khi đóng điều tra, đội thêm owner và ngày hết hạn cho các cấu hình debug tương tự. Ngưỡng được giữ để bắt một lần tái diễn; mốc tham chiếu được rà soát sau khi hệ thống có nền ổn định mới.

## 21. Tổ chức một phiên rà soát định kỳ

Tần suất rà soát tùy tốc độ thay đổi của đội. Một lịch minh họa có thể gồm kiểm tra xu hướng hàng tuần và xem sâu các ứng viên hàng tháng. Đội có ít thay đổi có thể dùng nhịp khác, miễn đủ sớm để phát hiện nguồn tạm bị bỏ quên.

Chuẩn bị một danh sách ngắn theo thứ tự tác động dự kiến. Với mỗi dòng, cuộc họp cần kết thúc bằng một trạng thái rõ:

| Trạng thái | Ý nghĩa | Việc tiếp theo |
| --- | --- | --- |
| Giữ | Có nhu cầu và owner rõ | Ghi lý do, xem lại khi nhu cầu thay đổi |
| Điều chỉnh | Có phần dư thừa đã xác minh | Tạo thay đổi có phạm vi và kiểm chứng |
| Ngừng tạo/gửi | Nhu cầu đã kết thúc, phụ thuộc đã xử lý | Thực hiện theo kế hoạch đã thống nhất |
| Chờ làm rõ | Thiếu owner hoặc bằng chứng | Giao người và hạn bổ sung |
| Ngoại lệ có hạn | Nhu cầu tạm thời vẫn còn | Ghi ngày hết hạn và điều kiện kết thúc |

Danh sách review không nên chỉ có các nguồn tăng mạnh. Thêm nguồn lớn nhưng ổn định, dữ liệu không rõ owner và cấu hình tạm sắp hết hạn. Ngược lại, không cần rà soát mọi metric trong cùng một phiên nếu các mục lớn chưa được xử lý.

Theo dõi số việc hoàn tất và bằng chứng usage/chất lượng sau thay đổi. Một danh sách ứng viên dài nhưng không có owner thực hiện chưa tạo ra cải thiện.

## 22. Giữ dashboard phục vụ quyết định

Một dashboard quản trị nhỏ có thể gồm:

- Usage tổng theo từng chiều sử dụng quan trọng, mỗi ô ghi rõ đơn vị và cửa sổ.
- Các phạm vi đóng góp phần tăng lớn nhất, cùng một dòng tổng để đối chứng.
- Mốc deploy, thay đổi thu thập hoặc cấu hình tạm liên quan.
- Chỉ báo freshness và tình trạng đường thu thập.
- Một chỉ báo nhu cầu phù hợp để giải thích tăng trưởng.
- Kết quả các kiểm tra chất lượng sau thay đổi.
- Liên kết tới dữ liệu chi phí cùng trạng thái cập nhật của nguồn.

Không cộng byte, host và lượt chạy thành một tổng usage. Nếu cần một góc nhìn chung, trình bày chúng trong các ô riêng hoặc dùng dữ liệu chi phí đã có cùng đơn vị tiền tệ và cùng kỳ.

Đặt ngay cạnh biểu đồ những thông tin cần tránh đọc nhầm: “ước tính”, “theo giờ”, “lũy kế kỳ”, “đã hoàn chỉnh đến ngày…” hoặc “phạm vi đang lọc”. Nhãn đúng giúp người xem không lấy một điểm hiện tại so với tổng cả tháng.

## 23. Bài thực hành với một bộ dữ liệu nhỏ

Có thể hoàn thành bài tập này trên giấy hoặc trong công cụ tính toán sẵn có, không cần thay đổi cấu hình Datadog thật.

Giả sử có ba nguồn:

| Nguồn | Usage nền | Hiện tại | Nhu cầu nghiệp vụ | Bằng chứng ban đầu |
| --- | --- | --- | --- | --- |
| A | 2 GB/giờ | 4 GB/giờ | Request tăng gấp đôi | Chiến dịch đã lên kế hoạch |
| B | 0,5 GB/giờ | 2 GB/giờ | Request ổn định | Deploy thay log level |
| C | 10.000 đơn vị custom metrics | 10.500 đơn vị | Tải ổn định | Một metric lớn không được query gần đây |

Thực hiện:

1. Tính phần tăng tuyệt đối và tương đối của A, B; không trộn đơn vị của C vào tổng logs.
2. Chọn nguồn cần điều tra tăng trưởng trước và nêu căn cứ.
3. Với C, liệt kê bằng chứng còn thiếu trước khi đề xuất bỏ metric hoặc tag.
4. Viết cấu hình monitor dự kiến bằng ngôn ngữ rõ: nguồn, scope, đơn vị, cách gộp, cửa sổ, ngưỡng, owner, no-data và recovery.
5. Viết một thông báo và ba bước đầu của runbook.
6. Đề xuất thay đổi nhỏ nhất cho B, cùng tiêu chí giữ chất lượng và điều kiện dừng.
7. Xác định nguồn nào cần kiểm tra thêm dữ liệu chi phí và khi nào dữ liệu đó đủ cập nhật.

Một cách phân tích hợp lý là ưu tiên B để tìm nguyên nhân tăng cường độ dữ liệu; A cần đối chiếu với kế hoạch và theo dõi sau chiến dịch; C là ứng viên review dependency, chưa đủ căn cứ để ngừng thu thập.

Sản phẩm của bài tập là một quyết định có thể giải thích và kiểm chứng. Các ngưỡng trong ví dụ không phải khuyến nghị áp dụng nguyên xi cho organization khác.

## 24. Những lỗi thiết kế dễ gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Cảnh báo phần trăm trên mức nền rất nhỏ | Nhiều thông báo ít tác động | Xem thêm phần tăng tuyệt đối và trường hợp nguồn mới |
| Dùng tổng tháng như tốc độ giờ | Ngưỡng sai nghĩa, reset gây nhiễu | Tách lượng theo cửa sổ và lũy kế kỳ |
| Cộng gauge theo thời gian rồi gọi là tài nguyên | Tăng kết quả chỉ vì nhiều điểm dữ liệu | Xác minh kiểu metric và đơn vị đầu ra |
| Filter theo tag không có ở nguồn | Query rỗng hoặc thiếu scope | Kiểm tra dimension thực tế |
| Chỉ nhìn usage giảm | Có thể bỏ sót đường thu thập hỏng | Kiểm tra freshness và chất lượng |
| Xem “unqueried” là đủ để bỏ | Mất dữ liệu cho consumer hoặc sự cố hiếm | Xác minh owner và dependency |
| Đổi index để xử lý ingestion | Đại lượng mục tiêu vẫn cao | Chọn đúng lớp điều khiển |
| Giảm nhiều lớp trong một lần | Khó xác định nguyên nhân kết quả | Chia thay đổi và có đối chứng |
| Dùng dự báo như số tiền chắc chắn | Quyết định dựa trên giả định sai | Ghi mô hình, kỳ, phạm vi và độ trễ |
| Không có ngày hết hạn cấu hình tạm | Dữ liệu dư thừa tiếp tục phát sinh | Gắn owner và lịch kết thúc |
| Đóng việc khi monitor xanh | Nguyên nhân hoặc phụ thuộc chưa xử lý | Dùng tiêu chí hoàn tất đã thống nhất |

Cảnh báo tăng trưởng có giá trị khi nó dẫn tới một cuộc điều tra có owner và bằng chứng. Rà soát dữ liệu có giá trị khi nó loại được phần dư thừa mà vẫn giữ khả năng phát hiện, điều tra và vận hành. Mỗi thay đổi cần nối được từ đại lượng quan sát tới nguyên nhân, biện pháp và kết quả kiểm chứng.
