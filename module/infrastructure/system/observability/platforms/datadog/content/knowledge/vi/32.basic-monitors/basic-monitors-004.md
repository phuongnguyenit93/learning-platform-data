# Evaluation window, aggregation và tần suất đánh giá

Một monitor có ngưỡng đúng vẫn có thể phản ứng không đúng mong đợi nếu chọn sai khoảng thời gian hoặc phép tổng hợp. Cùng một metric, “có một đỉnh cao”, “trung bình cao trong mười phút” và “tổng số sự kiện từ đầu ngày” là ba điều kiện khác nhau.

Trong Datadog, cần thiết kế đồng thời ba thành phần:

- **Evaluation window**: khoảng dữ liệu dùng cho mỗi lần đánh giá.
- **Aggregation**: cách biến dữ liệu trong phạm vi đó thành giá trị để so sánh.
- **Evaluation frequency**: lịch hoặc tần suất hệ thống thực hiện đánh giá.

Bài học giải thích cách ba thành phần phối hợp, ảnh hưởng đến thời gian phát hiện và phục hồi, cùng cách kiểm chứng cấu hình bằng dữ liệu nhỏ. Trọng tâm là metric threshold monitor; các ví dụ dùng tên metric và số liệu giả định. Không áp dụng nguyên xi các phép tính này cho service check, anomaly hoặc Synthetic monitor vì những loại đó có quy tắc riêng.

## 1. Mô tả một lần đánh giá trước khi chọn cấu hình

Giả sử bạn cần theo dõi tuổi của công việc cũ nhất trong một hàng đợi. Metric GAUGE minh họa `lab.queue.oldest_age` có đơn vị giây. Một đầu thu có trách nhiệm gửi giá trị đại diện cho mỗi hàng đợi, kèm tag env, service và queue.

Câu hỏi ban đầu “Queue có bị chậm không?” cần được cụ thể hóa:

> Với từng queue của dịch vụ xử lý báo cáo ở prod, tuổi job cũ nhất trung bình trong mười phút gần đây có vượt 300 giây không?

Từ câu này có thể xác định:

| Quyết định | Lựa chọn minh họa |
| --- | --- |
| Đối tượng | Mỗi queue |
| Dữ liệu | Tuổi job cũ nhất, đơn vị giây |
| Scope | env:prod, service:reporting |
| Tổng hợp theo thời gian | Average |
| Cửa sổ | Mười phút trượt |
| Điều kiện | Lớn hơn 300 giây |
| Lịch đánh giá | Lịch mặc định phù hợp với loại cửa sổ |
| Dữ liệu thiếu | Quy định riêng theo hợp đồng thu thập |

Các con số chỉ để minh họa. Tuổi job 300 giây có thể bình thường với một tác vụ nền và không thể chấp nhận với tác vụ khác. Ngưỡng cần dựa trên yêu cầu xử lý và tác động thực tế.

Một mô hình khái niệm cho gauge đơn giản:

```text
Dữ liệu nguồn của nhóm g
→ chọn khoảng dữ liệu của lần đánh giá
→ tổng hợp theo cách đã định
→ nhận giá trị E_g
→ so với ngưỡng
→ áp dụng quy tắc trạng thái
```

Công thức có count hoặc tỷ lệ có thể dùng thứ tự thao tác riêng. Vì vậy, mô hình trên giúp đặt câu hỏi, nhưng không thay thế việc đọc đúng query và evaluation path.

## 2. Phân biệt các mốc thời gian

### 2.1. Thời điểm dữ liệu, thời điểm đến và thời điểm đánh giá

Có ít nhất ba mốc khác nhau:

| Mốc | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Thời điểm dữ liệu | Thời gian mà giá trị đo đại diện | Queue được đo lúc 10:00 |
| Thời điểm dữ liệu đến | Khi nền tảng đã nhận được điểm đó | Điểm đến lúc 10:02 |
| Thời điểm đánh giá | Khi monitor chạy truy vấn | Monitor đánh giá lúc 10:03 |

Nếu dữ liệu đến muộn, lần đánh giá lúc 10:01 chưa chắc đã thấy điểm có timestamp 10:00. Khi xem lại lịch sử sau đó, bạn có thể thấy điểm đã được gửi bù. Điều đó không chứng minh điểm này đã có sẵn ở mọi lần đánh giá trước.

Khi điều tra một cảnh báo, cần hỏi dữ liệu có sẵn lúc nào, thay vì chỉ nhìn trạng thái dữ liệu hiện tại.

### 2.2. Cửa sổ không phải tần suất

“Last 10 minutes” nghĩa là mỗi lần lấy một khoảng mười phút. Nó không có nghĩa monitor chỉ chạy mỗi mười phút.

Một cấu hình có thể đánh giá mỗi phút và mỗi lần nhìn lại mười phút. Các cửa sổ sẽ chồng lên nhau. Đây là hành vi mong muốn của cửa sổ trượt, giúp một điều kiện có thể được phát hiện giữa các mốc mười phút.

### 2.3. Cửa sổ không phải khoảng hiển thị

Dashboard đang hiển thị bảy ngày không làm monitor đánh giá bảy ngày. Ngược lại, monitor last_10m có thể được xem trên biểu đồ lịch sử một ngày để đối chiếu nhiều lần đánh giá.

Khi tái tạo một lần đánh giá, cần xác định khoảng nguồn của chính lần đó. Khoảng toàn màn hình chỉ là phạm vi trình bày.

## 3. Rolling window: cửa sổ có độ dài cố định và trượt theo thời gian

Datadog hỗ trợ rolling window và cumulative window. Với rolling window, độ dài giữ cố định, còn điểm bắt đầu dịch theo thời điểm đánh giá. [Configure Monitors — Evaluation Window](https://docs.datadoghq.com/monitors/configuration/#evaluation-window)

Giả sử cửa sổ mười phút, không có evaluation delay, lịch minh họa mỗi phút:

| Lần đánh giá | Khoảng dữ liệu xấp xỉ |
| --- | --- |
| 10:20 | 10:10–10:20 |
| 10:21 | 10:11–10:21 |
| 10:22 | 10:12–10:22 |

Từ “xấp xỉ” ở đây tránh đồng nhất sơ đồ với quy tắc bao gồm điểm ở biên hoặc cách căn bucket. Khi kiểm tra thật, dùng mốc và dữ liệu trong màn hình đánh giá.

```text
Thời gian:  10:10  10:11  10:12              10:20  10:21  10:22

Lần 10:20: [-------------------------------]
Lần 10:21:        [-------------------------------]
Lần 10:22:               [-------------------------------]
```

### 3.1. Một điểm tham gia nhiều lần đánh giá

Một đỉnh ở 10:18 có thể nằm trong nhiều cửa sổ liên tiếp. Vì vậy:

- Các lần đánh giá không phải các mẫu sự cố độc lập.
- Max có thể tiếp tục cao sau khi điểm mới nhất đã giảm.
- Average thay đổi dần khi điểm cũ ra khỏi cửa sổ và điểm mới đi vào.
- Số lần monitor đánh giá điều kiện đúng không đồng nghĩa số sự cố khác nhau.

Đừng dùng số cửa sổ vượt ngưỡng như một số đếm sự kiện mà không định nghĩa cách gom sự cố.

### 3.2. Rolling window phù hợp với câu hỏi gần hiện tại

Ví dụ:

- Mức sử dụng trung bình trong mười phút gần đây.
- Số lỗi trong năm phút gần đây.
- Độ trễ hoặc tuổi job trong một khoảng gần hiện tại.
- Tỷ lệ request thất bại của một cửa sổ vận hành.

Rolling window không tự biểu thị “từ đầu ca”, “hôm nay” hoặc “tháng hiện tại”. Một cửa sổ 24 giờ luôn có thể chứa phần của hai ngày lịch.

## 4. Cumulative window: bắt đầu tại một mốc và mở rộng trong chu kỳ

Cumulative window trả lời câu hỏi từ một mốc đầu chu kỳ đến thời điểm đang xét. Nó hữu ích khi quan tâm tổng đã tích lũy, chẳng hạn số tác vụ hoàn thành từ đầu ngày.

Các dạng được Datadog mô tả gồm Current hour, Current day và Current month; Current month dành cho metric monitor. Mốc bắt đầu có thể cấu hình theo dạng cửa sổ. [Configure Monitors — Cumulative Windows](https://docs.datadoghq.com/monitors/configuration/#cumulative-time-windows)

### 4.1. So sánh với một rolling window

Giả sử ngày nghiệp vụ bắt đầu lúc 06:00 và hiện tại là 14:00:

| Cửa sổ | Phạm vi dữ liệu dự kiến |
| --- | --- |
| Last 8 hours | Tám giờ trước 14:00 |
| Current day bắt đầu 06:00 | Từ 06:00 của chu kỳ hiện tại đến 14:00 |

Ở đúng 14:00, hai khoảng có thể giống nhau. Đến 16:00:

| Cửa sổ | Phạm vi dữ liệu dự kiến |
| --- | --- |
| Last 8 hours | 08:00–16:00 |
| Current day bắt đầu 06:00 | 06:00–16:00 |

Cumulative giữ điểm đầu trong chu kỳ, còn rolling tiếp tục bỏ dữ liệu cũ khi thời gian trôi.

### 4.2. Cửa sổ mở rộng rồi bắt đầu chu kỳ mới

Một tổng tích lũy có thể tăng suốt chu kỳ, rồi bắt đầu lại khi chuyển sang chu kỳ tiếp theo. Do đó, giá trị giảm mạnh ở đầu chu kỳ không nhất thiết là mất dữ liệu.

Ví dụ, tổng số báo cáo đã xuất hôm nay:

```text
08:00 → 2.000
12:00 → 7.000
17:00 → 12.000
Đầu chu kỳ kế tiếp → bắt đầu tích lũy lại
```

Nếu monitor cảnh báo “tổng thấp hơn 10.000” ngay từ đầu ngày, nó sẽ có điều kiện xấu trong nhiều giờ dù tiến độ hoàn toàn bình thường. Cumulative window chưa đủ để diễn tả hạn hoàn thành; cần thiết kế thời điểm kiểm tra hoặc điều kiện tiến độ phù hợp.

### 4.3. Múi giờ và ngày nghiệp vụ

Ngày nghiệp vụ cần một mốc có tên và múi giờ rõ ràng. Ví dụ “06:00 Asia/Ho_Chi_Minh” dễ kiểm tra hơn “đầu ngày” khi người vận hành ở nhiều khu vực.

API Datadog có các cấu hình mốc cửa sổ tích lũy như hour_starts, day_starts, month_starts và timezone, với ràng buộc kết hợp trường theo schema. [Monitor API — scheduling_options](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/)

Không sao một đoạn JSON rời rạc vào môi trường thực mà chưa kiểm tra schema và lựa chọn trong giao diện. Múi giờ của lịch đánh giá và mốc cửa sổ cần được xác nhận riêng; không suy từ múi giờ đang hiển thị trên máy người xem.

Nếu tổ chức có khu vực dùng daylight saving time, cần kiểm tra hành vi ở ngày đổi giờ. Một “ngày lịch địa phương” và “24 giờ gần nhất” không phải cùng một khái niệm.

### 4.4. Không dùng cumsum() để thay định nghĩa cumulative window

Một biểu đồ có thể dùng hàm cộng dồn theo khoảng đang nhìn. Kết quả hiển thị thay đổi khi khoảng xem thay đổi.

Tài liệu Datadog khuyến nghị tránh cumsum() trong monitor và dùng Cumulative Time Windows để định nghĩa giai đoạn đánh giá. [Arithmetic — Cumulative Sum in Monitors](https://docs.datadoghq.com/dashboards/functions/arithmetic/#cumulative-sum-in-monitors)

Đối với một yêu cầu “bao nhiêu bản ghi đã xử lý từ đầu ngày”, hãy định nghĩa đầu ngày và loại metric trước. Đừng chỉ sao hàm cộng dồn từ dashboard sang monitor.

## 5. Aggregation có nhiều lớp

Từ aggregation xuất hiện ở nhiều chỗ, nhưng các lớp không có cùng nhiệm vụ.

| Lớp | Gộp điều gì? | Ví dụ |
| --- | --- | --- |
| Tổng hợp theo series | Các nguồn cùng thời điểm trong scope hoặc group | Sum độ sâu của các partition không trùng nhau |
| Rollup theo bucket | Các điểm trong từng khoảng nhỏ | Average các mẫu trong bucket một phút |
| Tổng hợp cửa sổ monitor | Các giá trị trong evaluation window | Max trong mười phút |
| Công thức | Các query hoặc đại lượng | Lỗi chia tổng request |

Với mỗi lớp, cần chỉ rõ “gộp theo gì” thay vì chỉ nói “dùng average”.

### 5.1. Ví dụ đọc query

Giả sử mỗi queue có một nguồn đo đại diện như đã mô tả:

```text
avg(last_10m):max:lab.queue.oldest_age{env:prod,service:reporting} by {queue} > 300
```

Trong ví dụ:

- Scope chọn đúng môi trường và dịch vụ.
- Group by queue tạo một nhóm cho mỗi hàng đợi.
- Max ở metric query lấy giá trị cao nhất giữa các series khớp trong cùng nhóm, nếu có nhiều series.
- Avg(last_10m) lấy trung bình theo thời gian trong cửa sổ.
- Ngưỡng là 300 giây.

Metric monitor tách metric aggregation, group by và monitor query aggregation thành các lựa chọn cấu hình riêng. [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/)

Nếu queue có nhiều partition và mục tiêu là tuổi job cũ nhất toàn queue, max giữa các partition có thể phù hợp với định nghĩa đó. Nếu mục tiêu là tổng backlog, cần một metric và phép tổng hợp khác. Không dùng cùng phép tính chỉ vì cả hai đều liên quan queue.

### 5.2. Tính tổng cần tránh dữ liệu trùng

Giả sử ba worker đều báo cùng độ sâu của một queue chung là 100. Sum theo worker tạo 300, nhưng thực tế queue vẫn chỉ có 100 job.

Ngược lại, ba partition riêng có độ sâu 100, 200 và 300 có thể cộng thành tổng backlog 600 nếu các tập job không trùng và metric có cùng ý nghĩa.

Việc chọn aggregation theo series phụ thuộc cấu trúc dữ liệu, không chỉ phụ thuộc kiểu widget hoặc loại monitor.

## 6. Average, max, min và sum trong evaluation window

Với một series đầy đủ đã được căn theo các bucket đều nhau, xem năm giá trị:

```text
40, 50, 60, 70, 300
```

| Aggregator | Kết quả |
| --- | --- |
| Average | 104 |
| Maximum | 300 |
| Minimum | 40 |
| Sum | 520 |

Các phép tính tạo những câu hỏi khác nhau. Hướng so sánh “trên” hoặc “dưới” cũng làm thay đổi cách diễn giải min và max. [Monitor Aggregators](https://docs.datadoghq.com/monitors/guide/monitor_aggregators/)

### 6.1. Average: mức điển hình theo các điểm được đánh giá

Nếu ngưỡng > 200, average của bộ dữ liệu trên không đạt. Một điểm cao 300 chưa đủ làm trung bình vượt 200.

Average thường giảm ảnh hưởng của biến động ngắn, nhưng mức làm mượt phụ thuộc cửa sổ và dữ liệu. Trong bài, các ví dụ số giả định bucket đều, đầy đủ, cùng trọng số; không dùng phép tính trung bình năm mẫu thô bất kỳ để thay thế toàn bộ query có rollup, fill hoặc công thức.

### 6.2. Max: giữ lại đỉnh trong cửa sổ

Với điều kiện trên ngưỡng, max phù hợp khi một đỉnh quan sát được trong cửa sổ đã đủ ý nghĩa. Đổi lại, một điểm nhiễu cũng có thể ảnh hưởng mạnh.

Nếu đỉnh 300 còn trong cửa sổ mười phút, giá trị max vẫn có thể là 300 dù điểm mới nhất chỉ 40. Khi điều tra trạng thái, cần xem vị trí của đỉnh trong cửa sổ.

Max không sửa được một lớp rollup trước đó đã làm mất đỉnh. Nó chỉ chọn đỉnh trên dữ liệu thực sự được query trả về.

### 6.3. Min: kiểm tra mức thấp nhất theo các điểm quan sát

Với điều kiện trên ngưỡng, min > 200 nghĩa là giá trị thấp nhất trong cửa sổ vẫn cao hơn 200. Trên dữ liệu đầy đủ, cách này loại trường hợp chỉ có một đỉnh ngắn.

Tuy nhiên, min không tự chứng minh đại lượng cao ở mọi giây thực tế nếu nguồn thưa hoặc mất mẫu. Chính sách dữ liệu và khả năng đánh giá cửa sổ vẫn cần được xem xét.

Với điều kiện dưới ngưỡng, min phát hiện một điểm thấp, còn max < ngưỡng yêu cầu cả những điểm cao nhất vẫn thấp. Luôn đọc cả aggregator lẫn chiều so sánh.

### 6.4. Sum: xác nhận đơn vị sau khi cộng

Sum của count theo các khoảng phù hợp có thể tạo tổng sự kiện trong cửa sổ. Sum của gauge tuổi job không phải tổng tuổi các job, cũng không phải thời gian chờ trung bình của công việc.

Trong bộ dữ liệu trên, 520 chỉ là tổng các giá trị đã chọn. Nếu chúng là năm ảnh chụp tuổi job cũ nhất, con số này chưa có ý nghĩa vận hành rõ ràng để đặt threshold.

Một quy tắc hữu ích: sau khi chọn sum, hãy đặt tên đại lượng kết quả bằng một câu đầy đủ. Nếu không nói được “520 cái gì?”, cần xem lại phép tính.

## 7. Cửa sổ và aggregator cùng quyết định thời gian phát hiện

### 7.1. Một thay đổi bậc thang

Giả sử một gauge ổn định ở 10, sau đó tăng lên 90 và giữ nguyên. Dữ liệu đến đúng hạn, bucket đều, không thiếu. Monitor dùng average và cảnh báo > 70.

Với cửa sổ mười phút, khi mới có một phần cửa sổ chứa dữ liệu mới, trung bình vẫn trộn mức 10 cũ và mức 90 mới.

| Số phút mức 90 trong cửa sổ mười phút | Average minh họa |
| --- | --- |
| 1 | 18 |
| 3 | 34 |
| 5 | 50 |
| 7 | 66 |
| 8 | 74 |
| 10 | 90 |

Trong mô hình rời rạc đơn giản này, cần đến hàng có tám phút cao để average vượt 70. Cửa sổ mười phút không đồng nghĩa luôn chờ đủ mười phút; cũng không đồng nghĩa phát hiện ngay lần đánh giá kế tiếp.

### 7.2. Ước lượng bằng tỷ lệ dữ liệu mới

Nếu mức cũ là L, mức mới là H và cửa sổ có độ dài W, trong điều kiện lý tưởng:

```text
Average xấp xỉ L + (H - L) × τ / W
```

Trong đó τ là thời gian dữ liệu mới đã chiếm trong cửa sổ, từ 0 đến W.

Với L = 10, H = 90 và threshold = 70:

```text
10 + 80 × τ / W > 70
τ / W > 0,75
```

Tức là cần hơn khoảng 75% cửa sổ chứa mức mới trong mô hình này. Cửa sổ năm phút và mười phút sẽ có độ nhạy thời gian khác nhau dù threshold giống nhau.

Đây là ước lượng để hiểu thiết kế. Độ trễ thu thập, rollup, thời điểm sự cố so với lịch và dữ liệu thiếu làm thời điểm thực tế khác đi.

### 7.3. Đổi aggregator thay đổi yêu cầu

Trên cùng sự thay đổi:

| Cách đánh giá, điều kiện trên ngưỡng | Hành vi trực giác trên dữ liệu lý tưởng |
| --- | --- |
| Max | Có thể đạt ngay khi một điểm cao được đưa vào đánh giá |
| Average | Đạt khi mức mới chiếm đủ phần cửa sổ |
| Min | Đạt khi những điểm thấp cũ không còn làm giá trị min dưới ngưỡng |
| Sum count | Phụ thuộc số sự kiện tích lũy trong cửa sổ |

Không chọn max chỉ để phản ứng nhanh hơn nếu một đỉnh ngắn không đòi hỏi hành động. Một monitor tốt cần đáp ứng yêu cầu về tác động và mức nhiễu cùng lúc.

### 7.4. Phục hồi cũng chịu ảnh hưởng của cửa sổ

Khi đại lượng giảm từ 90 về 10:

- Max có thể giữ đỉnh cũ tới khi đỉnh ra khỏi cửa sổ.
- Average giảm dần khi dữ liệu thấp mới thay dữ liệu cao cũ.
- Min có thể giảm ngay khi điểm thấp đầu tiên được đưa vào đánh giá.
- Recovery threshold, nếu có, tạo thêm điều kiện trạng thái.

Cửa sổ ngắn không luôn tốt hơn cửa sổ dài. Nhóm cần đánh giá cả thời gian phát hiện, thời gian phục hồi và khả năng bị nhiễu.

## 8. Evaluation frequency: bao lâu thực hiện một lần?

Theo lịch mặc định được Datadog công bố:

| Evaluation window | Evaluation frequency |
| --- | --- |
| Dưới 24 giờ | Một phút |
| Từ 24 giờ đến dưới 48 giờ | Mười phút |
| Từ 48 giờ trở lên | Ba mươi phút |

Lịch tùy chỉnh có thể điều khiển tần suất theo cách khác. [Configure Monitors — Evaluation Frequency](https://docs.datadoghq.com/monitors/configuration/#evaluation-frequency)

Bảng này là tần suất đánh giá mặc định theo cấu hình cửa sổ, không phải chu kỳ gửi metric hoặc tần suất refresh dashboard.

### 8.1. Thời điểm điều kiện trở nên đúng và thời điểm được kiểm tra

Giả sử một giá trị đánh giá bắt đầu vượt threshold ngay sau một lần kiểm tra. Nó sẽ chỉ được nhận ra ở lần đánh giá tiếp theo nếu điều kiện vẫn đạt và dữ liệu sẵn sàng.

Với lịch cách nhau Δ, phần chờ do lịch có thể nằm trong khoảng từ gần 0 tới gần Δ ở mô hình lý tưởng. Không dùng nhận xét này như một cam kết thời gian gửi thông báo, vì còn các giai đoạn thu thập và xử lý khác.

### 8.2. Tần suất cao không thay thế cửa sổ ngắn

Một monitor chạy mỗi phút nhưng lấy average một giờ vẫn đánh giá trung bình một giờ. Chạy nhiều lần không làm average tự trở thành giá trị một phút.

Ngược lại, một query nhìn lại mười phút nhưng chỉ được chạy theo một lịch thưa có thể bỏ qua thời điểm có ý nghĩa giữa các lần kiểm tra. Cần xác định monitor phục vụ theo dõi liên tục hay kiểm tra tại hạn định.

### 8.3. Ước lượng độ trễ phát hiện theo các thành phần

Có thể phân tích:

```text
Thời gian phản ứng quan sát được
= ảnh hưởng của dữ liệu đến muộn
+ ảnh hưởng của cửa sổ và phép tính
+ ảnh hưởng của lịch đánh giá
+ ảnh hưởng của cấu hình trì hoãn
+ thời gian xử lý và chuyển thông báo
```

Các phần có thể chồng lấn, nên đây không phải công thức cộng máy móc để tính SLA. Nó là cách tránh quy mọi sự chậm thành một nguyên nhân duy nhất.

Nếu monitor average cần phần lớn cửa sổ chứa dữ liệu xấu, tăng tần suất đánh giá chưa chắc giảm đáng kể độ trễ. Nếu dữ liệu đến muộn năm phút, cửa sổ một phút không làm tín hiệu xuất hiện sớm hơn.

## 9. Evaluation delay: chọn dữ liệu đủ chín

Evaluation delay dịch khoảng nguồn về quá khứ. Nó phù hợp khi dữ liệu được gửi muộn hoặc gửi bù, nhưng đổi lại sự cố mới sẽ được đánh giá muộn hơn.

API Datadog mô tả delay bằng số giây. Ví dụ delay và last_5m xác định một cửa sổ năm phút kết thúc trước thời điểm hiện tại theo khoảng delay. [Monitor API — evaluation_delay](https://docs.datadoghq.com/api/latest/monitors/edit-a-monitor/)

### 9.1. Công thức thời gian cho rolling window

Gọi:

- t: thời điểm chạy đánh giá.
- D: evaluation delay.
- W: độ dài rolling window.

Khoảng dữ liệu khái niệm:

```text
Điểm cuối = t - D
Điểm đầu  = t - D - W
```

Ví dụ:

```text
t = 15:40
D = 4 phút
W = 12 phút

Điểm cuối = 15:36
Điểm đầu  = 15:24
```

Khi xem dashboard để đối chiếu, dùng khoảng xấp xỉ 15:24–15:36, rồi kiểm tra bucket và mốc cụ thể của query. Nhìn dữ liệu tại 15:40 sẽ lệch với lần đánh giá này.

### 9.2. Đo độ trễ trước khi chọn delay

Một cách thu thập bằng chứng:

1. Xác định timestamp mà metric đại diện.
2. Quan sát khi điểm trở nên có thể truy vấn.
3. Xem nhiều thời điểm bình thường và lúc tải cao.
4. Kiểm tra nguồn có gửi bù hoặc cập nhật lại điểm không.
5. Chọn mức chờ phù hợp với độ ổn định và yêu cầu phản ứng.

Không chọn delay lớn chỉ để làm hết No Data. Nếu nguyên nhân là scope sai hoặc metric không còn được gửi, delay không sửa được đường thu thập.

### 9.3. Cửa sổ và delay xử lý các vấn đề khác nhau

Tăng cửa sổ đưa thêm lịch sử vào phép tính. Tăng delay đưa điểm cuối về quá khứ để chờ dữ liệu sẵn sàng.

Ví dụ với tỷ lệ tử số và mẫu số đến lệch nhau:

- Cửa sổ lớn có thể làm ảnh hưởng bucket cuối nhỏ hơn.
- Delay có thể tránh đánh giá phần dữ liệu cuối chưa hoàn tất.
- Cả hai cần được kiểm tra với ý nghĩa tỷ lệ và thời gian phát hiện.

Không coi đây là hai cách hoàn toàn tương đương.

## 10. Rollup, full window và dữ liệu thưa

### 10.1. Rollup có biên bucket riêng

Rollup gộp các mẫu thành điểm theo khoảng. Biên bucket không nhất thiết trùng với điểm đầu và cuối evaluation window.

Datadog lưu ý custom rollup trong monitor có thể tạo lệch biên hoặc bucket chưa hoàn tất; nếu phải dùng, cần cân nhắc delay theo rollup và kiểm tra kết quả. [Rollups in Monitors](https://docs.datadoghq.com/dashboards/functions/rollup/#rollups-in-monitors)

Ví dụ, một cửa sổ ngắn hơn nhiều so với rollup có thể chỉ có rất ít điểm hoặc phần bucket. Đổi threshold không giải quyết việc thiếu độ phân giải thời gian.

Trước khi thêm rollup, nêu rõ lý do: cần tổng số sự kiện theo khoảng, cần độ phân giải cụ thể hay chỉ muốn biểu đồ mượt hơn. Lý do cuối chưa đủ để đưa thêm hàm vào điều kiện vận hành.

### 10.2. Require full window là điều kiện để đánh giá

Metric monitor cho phép yêu cầu full window hoặc không. Datadog xác định độ đầy bằng các bucket: bucket đầu cần có dữ liệu và chỉ cho phép một số bucket trống theo quy tắc được mô tả. Nếu không đạt, lần đánh giá bị hủy và trạng thái giữ nguyên. [Metric Monitor — Data Window](https://docs.datadoghq.com/monitors/types/metric/#data-window)

Vì vậy, full window không có nghĩa mọi giây đều có dữ liệu, cũng không phải câu lệnh “chờ đủ W phút từ khi điều kiện xấu bắt đầu”.

Đối với metric thưa, cần cân nhắc kỹ lựa chọn này. Một cửa sổ nhìn có dữ liệu ở cuối nhưng thiếu bucket đầu có thể không đủ theo quy tắc của hệ thống.

### 10.3. Cửa sổ phải phù hợp nhịp gửi dữ liệu

Giả sử một nguồn chỉ cập nhật mỗi mười phút. Monitor dùng cửa sổ hai phút có thể có nhiều lần không nhìn thấy điểm mới, tùy cách query và fill.

Các lựa chọn cần đánh giá:

| Lựa chọn | Tác động cần hiểu |
| --- | --- |
| Tăng cửa sổ | Thu được nhiều điểm hơn, nhưng thay đổi phép tính và độ trễ |
| Thêm delay | Chờ dữ liệu đến, không làm nguồn gửi thường xuyên hơn |
| Thay chính sách full window | Thay điều kiện được phép đánh giá |
| Sửa đường thu thập | Có thể cải thiện nhịp hoặc độ trễ thật |
| Fill có chủ đích | Thêm giả định về giá trị giữa các mẫu |

Không có một lựa chọn đúng cho mọi nguồn. Với chỉ số heartbeat, việc không có mẫu có thể chính là sự cố cần phát hiện. Với nguồn cập nhật định kỳ, có thể cần một định nghĩa khác.

### 10.4. Missing data không phải giá trị 0

Phép tính không có điểm và phép tính nhận giá trị 0 cần được xử lý riêng. Đặc biệt:

- Tuổi job bằng 0 có thể có nghĩa queue rỗng nếu nguồn có hợp đồng gửi như vậy.
- Không có tuổi job có thể là queue không tồn tại hoặc nguồn đo ngừng hoạt động.
- Không có request làm tỷ lệ lỗi không còn mẫu số thông thường.
- Count không có sự kiện và đường thu thập bị hỏng có thể nhìn giống nhau nếu thiếu tín hiệu bổ sung.

Cần thiết kế hợp đồng thu thập và chính sách missing data cùng điều kiện monitor.

## 11. Aggregation trong công thức: kiểm tra thứ tự tính

### 11.1. Average của tỷ lệ và tỷ lệ của tổng

Giả sử ba bucket có dữ liệu:

| Bucket | Lỗi | Request | Tỷ lệ |
| --- | --- | --- | --- |
| A | 0 | 100 | 0% |
| B | 3 | 10 | 30% |
| C | 0 | 890 | 0% |

Trung bình tỷ lệ là 10%. Tỷ lệ tổng là:

```text
(0 + 3 + 0) / (100 + 10 + 890) × 100 = 0,3%
```

Hai kết quả khác nhau vì trọng số khác. Đổi cửa sổ có thể đưa thêm bucket với lượng request khác nhau, làm mức khác biệt tăng hoặc giảm.

### 11.2. as_count() thay đổi đường đánh giá

Trong Datadog, query có as_count() dùng đường đánh giá thực hiện tổng hợp thời gian trước phép toán. Tài liệu khuyến nghị sum với as_count() cho tỷ lệ lỗi theo kiểu tổng lỗi chia tổng request. [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

Ví dụ query minh họa, trình bày ngắt dòng:

```text
sum(last_10m):
sum:lab.ingest.failed{env:prod,service:import-api}.as_count()
/
sum:lab.ingest.requests{env:prod,service:import-api}.as_count()
> 0.01
```

Ngưỡng ở đây là tỷ lệ 1% trên thang 0–1. Hai metric phải có cùng mô hình request, scope và cách đếm phù hợp.

Phần sum của cửa sổ không nên được diễn giải đơn giản là “cộng đường tỷ lệ đang thấy trên dashboard”. Cần kiểm tra evaluation path và tính riêng các thành phần khi đối chiếu.

### 11.3. Dữ liệu lệch làm công thức khó đánh giá

Nếu tử số và mẫu số không có dữ liệu đồng thời, kết quả có thể không hợp lệ hoặc đánh giá bị bỏ qua. Các metric count/rate không nên được nội suy tùy tiện chỉ để mọi bucket có số. [Monitor Arithmetic and Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/)

Đối với một monitor công thức, việc chọn window bao gồm cả câu hỏi “hai nguồn có đủ dữ liệu đồng bộ trong khoảng đó không?”. Một cửa sổ rất ngắn có thể nhạy với độ lệch thời điểm đến hơn một cửa sổ dài.

## 12. Custom schedule cho kiểm tra theo hạn định

Một số hệ thống không cần hỏi điều kiện liên tục. Ví dụ, một job xuất báo cáo phải tạo kết quả thành công trước 08:30 vào ngày làm việc.

Datadog hỗ trợ Custom Schedules cho metric, logs và events monitor theo ngày, tuần hoặc tháng; tần suất tùy chỉnh phải từ một ngày trở lên. Có thể dùng RRULE cho lịch nâng cao. Tài liệu lưu ý lựa chọn custom schedule cần được quyết định khi tạo monitor; sau khi đã bật, không thể tắt trên chính monitor đó bằng một thao tác chuyển lại thông thường. [Customize Monitor Evaluation Frequencies](https://docs.datadoghq.com/monitors/guide/custom_schedules/)

### 12.1. Lịch trả lời “khi nào kiểm tra”

Thiết kế minh họa:

```text
Job: xuất báo cáo doanh thu hằng ngày
Hạn: 08:00 theo múi giờ nghiệp vụ
Thời điểm kiểm tra: 08:30
Ngày: các ngày làm việc được định nghĩa
Điều kiện: có kết quả thành công của đúng chu kỳ cần kiểm tra
```

Lịch 08:30 chưa đủ. Query vẫn cần chọn đúng chu kỳ và đúng kết quả. Nếu dùng cửa sổ quá dài, thành công hôm trước có thể che lần chạy thất bại hôm nay. Nếu dùng cửa sổ quá ngắn, kết quả thành công lúc 07:45 có thể bị bỏ ngoài.

Cần kiểm tra đồng thời lịch, window, định danh job và chu kỳ nghiệp vụ.

### 12.2. Lịch không phải bộ chạy job

Monitor theo lịch không khởi động job, không bảo đảm job được thực thi và không sửa một lần chạy thất bại. Nó kiểm tra dữ liệu quan sát được vào thời điểm đã chọn.

Muốn biết job bị treo giữa chừng, có thể cần monitor vận hành liên tục riêng. Kiểm tra hoàn thành lúc hạn định và phát hiện job treo sớm là hai nhu cầu khác nhau.

### 12.3. Thông báo theo lịch có hành vi riêng

Tài liệu Datadog mô tả custom schedule gửi thông báo theo kết quả từng lần đánh giá không OK, khác với cách dựa trên chuyển trạng thái của lịch mặc định. [Custom Schedules — Alerting Behavior](https://docs.datadoghq.com/monitors/guide/custom_schedules/#alerting-behavior-of-monitors-with-custom-schedules)

Điều này cần được tính khi thiết kế vận hành: một job lỗi trong hai kỳ kiểm tra liên tiếp có thể tạo thông báo ở cả hai kỳ theo hành vi lịch đó. Không suy quy tắc gửi từ monitor chạy liên tục sang monitor lịch tùy chỉnh.

### 12.4. Ngày làm việc cần định nghĩa đầy đủ

Một lịch chọn thứ Hai đến thứ Sáu chưa tự bao gồm ngày lễ, ngày nghỉ đặc biệt hoặc ca làm việc thay đổi. Nếu hệ thống chỉ tạo kết quả trong ngày có lịch nghiệp vụ, monitor phải dùng một nguồn kỳ vọng hoặc quy tắc tương ứng.

Không đặt monitor kỳ vọng sự kiện thành công vào ngày hệ thống được phép không chạy, rồi xử lý bằng cách bỏ qua thủ công tất cả cảnh báo đó.

## 13. Ba cấu hình mẫu theo câu hỏi khác nhau

### 13.1. Theo dõi queue gần hiện tại

Mục tiêu: phát hiện tuổi job tăng đủ lâu để cần điều tra.

| Thành phần | Lựa chọn thiết kế minh họa |
| --- | --- |
| Nguồn | Gauge tuổi job cũ nhất, gửi đều |
| Scope | Prod, dịch vụ reporting |
| Nhóm | Mỗi queue |
| Window | Rolling mười phút |
| Aggregator | Average |
| Delay | Chọn theo độ trễ thực tế |
| Dữ liệu thiếu | Phân biệt queue rỗng và nguồn ngừng gửi |
| Đọc tiếp | Tốc độ xử lý, backlog, logs job chậm |

Nếu yêu cầu là không để một job nào vượt hạn dù ngắn, cần đánh giá lại average và có thể chọn tín hiệu hoặc cách tổng hợp khác. Không giữ mẫu này chỉ vì nó đã được dùng ở một queue khác.

### 13.2. Kiểm tra tổng sử dụng trong ngày nghiệp vụ

Mục tiêu: biết tổng số tác vụ tiêu thụ từ đầu chu kỳ có vượt giới hạn vận hành nội bộ.

| Thành phần | Lựa chọn thiết kế minh họa |
| --- | --- |
| Nguồn | Count sự kiện tiêu thụ có định nghĩa rõ |
| Window | Cumulative current day |
| Mốc đầu | Mốc nghiệp vụ đã thống nhất |
| Aggregator | Sum phù hợp mô hình count |
| Nhóm | Đơn vị chịu trách nhiệm sử dụng |
| Lưu ý | Reset chu kỳ và dữ liệu gửi bù |
| Đọc tiếp | Loại tác vụ, nguồn phát sinh, thay đổi tải |

Cấu hình này đo dữ liệu đã tích lũy, không dự báo chắc chắn tổng cuối ngày. Nếu muốn biết có khả năng vượt hạn vào cuối ngày, cần một câu hỏi và phương pháp bổ sung.

### 13.3. Kiểm tra job đúng hạn

Mục tiêu: xác nhận job của chu kỳ cụ thể có thành công vào thời điểm kiểm tra.

| Thành phần | Lựa chọn thiết kế minh họa |
| --- | --- |
| Nguồn | Event, log hoặc metric kết quả phù hợp |
| Lịch | Tại hạn kiểm tra theo múi giờ nghiệp vụ |
| Window | Bao phủ đúng khoảng chạy và thời gian dữ liệu đến |
| Aggregator | Theo loại query và định nghĩa thành công |
| Nhóm | Tài nguyên hoặc job cần hoàn thành |
| Dữ liệu thiếu | Cần phát hiện trường hợp không có kết quả |
| Đọc tiếp | Run ID, logs thực thi, trạng thái scheduler |

Với tài nguyên chưa từng gửi dữ liệu, cần kiểm tra khả năng monitor phát hiện nhóm không xuất hiện. Đừng chỉ dựa vào các nhóm đã có lịch sử để bảo đảm mọi job kỳ vọng đều được kiểm tra.

## 14. Kiểm chứng cấu hình theo một dòng thời gian

### 14.1. Dữ liệu minh họa

Giả sử gauge có một điểm đại diện mỗi phút, đã căn đều:

```text
Trước phút 0: giá trị 20
Phút 0–2:     giá trị 100
Từ phút 3:    giá trị 20
```

Đặt điều kiện > 70 và lần lượt xem:

- Max trên năm phút.
- Average trên năm phút.
- Min trên năm phút.
- Average trên mười lăm phút.

Trước khi mở preview, tự dự đoán điểm tăng ngắn này có đủ làm điều kiện đạt không. Phép dự đoán giúp phát hiện việc hiểu nhầm query.

### 14.2. Giữ một lần đánh giá làm điểm neo

Chọn:

```text
Nhóm: queue xuất báo cáo
Thời điểm đánh giá: ghi tuyệt đối
Window: ghi độ dài
Delay: ghi số giây
Khoảng nguồn: ghi điểm đầu và điểm cuối
Cấu hình query: ghi đầy đủ
Giá trị dự kiến: tính từ dữ liệu của khoảng nguồn
Kết quả quan sát: từ Evaluation Graph
```

Một bản kiểm tra có điểm neo dễ đối chiếu hơn nhận xét “hình như monitor chậm khoảng vài phút”.

### 14.3. Dùng History và Evaluation đúng vai trò

History Graph hiển thị dữ liệu của query, còn Evaluation Graph phản ánh giá trị sau khi áp dụng cấu hình đánh giá. Delay và công thức có thể làm hai phần khác nhau về thời gian hoặc giá trị. [Monitor History and Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/)

Khi một giá trị không khớp:

1. Kiểm tra cùng group.
2. Tính lại khoảng nguồn.
3. Tách các query thành phần.
4. Xem aggregator ở cả lớp series và cửa sổ.
5. Xem rollup, fill và dữ liệu thiếu.
6. Với tỷ lệ, kiểm tra thứ tự tổng hợp và phép chia.

Không thay nhiều cấu hình cùng lúc khi đang tìm nguyên nhân. Nếu đổi cả window, aggregator và delay, bạn sẽ khó biết thay đổi nào tạo kết quả mới.

### 14.4. Kiểm tra cả thời điểm bình thường và có sự cố

Một cấu hình chỉ được xem ở đoạn sự cố dễ trở nên quá nhạy ở thời gian bình thường. Ngược lại, chỉ nhìn khoảng bình thường có thể không biết nó phát hiện tác động chậm đến mức nào.

Chọn các đoạn:

- Bình thường có tải thấp.
- Bình thường có tải cao.
- Biến động ngắn được phép.
- Sự cố cần phản ứng.
- Dữ liệu đến muộn.
- Mất mẫu hoặc nhóm mới.

Đối với custom schedule, kiểm tra thêm một kỳ thành công, một kỳ thất bại và một kỳ không được kỳ vọng chạy.

## 15. Sai lầm thường gặp

| Nhầm lẫn | Hậu quả | Cách sửa cách hiểu |
| --- | --- | --- |
| Last 10m nghĩa là chạy mỗi 10 phút | Dự đoán sai thời điểm phát hiện | Tách window và frequency |
| Cửa sổ dài là chờ đủ thời gian xấu | Hiểu sai average, max hoặc min | Tính giá trị trên các điểm thật |
| Tăng frequency sẽ chữa mọi độ trễ | Bỏ qua dữ liệu đến muộn và làm mượt | Phân tích từng thành phần thời gian |
| Current day là last_24h | Tính sai qua mốc ngày | Ghi mốc chu kỳ và múi giờ |
| Lịch kiểm tra đã chọn đúng kỳ dữ liệu | Thành công cũ che thất bại mới | Kiểm tra query và định danh chu kỳ |
| Sum gauge tạo tổng sự kiện | Ngưỡng không còn đúng đơn vị | Xác nhận mô hình metric |
| Full window là có đủ mọi giây | Tin quá mức vào dữ liệu | Đọc quy tắc bucket và nhịp gửi |
| Delay sửa được nguồn không gửi | Monitor vẫn thiếu tín hiệu | Kiểm tra đường thu thập và scope |
| Rollup và window là một | Cửa sổ ít điểm hoặc lệch biên | Tách bucket và phạm vi đánh giá |
| Average tỷ lệ bằng tỷ lệ tổng | Cảnh báo sai mức ảnh hưởng request | Chọn trọng số và evaluation path |
| Max phục hồi ngay khi điểm mới giảm | Hiểu sai trạng thái giữ đỉnh | Xem đỉnh còn trong cửa sổ không |
| Custom schedule giống lịch mặc định về thông báo | Dự đoán sai số lần gửi | Kiểm tra hành vi của lịch đã chọn |

## 16. Bài thực hành

### Phần A: Tính khoảng nguồn

Một monitor rolling có:

```text
Thời điểm đánh giá: 11:25
Window: 15 phút
Delay: 5 phút
```

1. Tính điểm cuối.
2. Tính điểm đầu.
3. Giải thích vì sao điểm tại 11:25 không thuộc phần dữ liệu mới nhất mà monitor đang xét.

Khoảng nguồn khái niệm là 11:05–11:20. Khi thao tác thật, xác nhận mốc và bucket trên giao diện.

### Phần B: Dự đoán ảnh hưởng của window

Gauge chuyển từ 10 sang 90 và giữ nguyên. Điều kiện average > 70.

1. Dùng công thức lý tưởng để tính phần cửa sổ phải chứa mức mới.
2. So cửa sổ bốn phút và mười hai phút.
3. Nêu các yếu tố làm kết quả thực tế lệch với mô hình.

Cần hơn 75% cửa sổ chứa mức mới: hơn khoảng ba phút và chín phút tương ứng trong mô hình liên tục lý tưởng. Bucket và lịch đánh giá sẽ lượng tử hóa thời điểm quan sát được.

### Phần C: Chọn aggregation

Với các điểm:

```text
15, 15, 15, 15, 75
```

Tính average, min và max. Đặt threshold > 50 rồi mô tả câu hỏi của từng điều kiện.

Kết quả: average 27, min 15, max 75. Chỉ max đạt điều kiện trên bộ dữ liệu này. Nếu một điểm 75 là nhiễu được phép, max có thể không phù hợp với mục tiêu phản ứng.

### Phần D: Rolling hay cumulative?

Chọn cửa sổ cho các yêu cầu:

1. Tổng lỗi trong năm phút vừa qua.
2. Tổng bản ghi xuất từ 06:00 đầu ngày nghiệp vụ.
3. Tuổi job cũ nhất gần hiện tại.
4. Tổng tác vụ từ đầu tháng nghiệp vụ.

Hai yêu cầu 1 và 3 hướng tới rolling; 2 và 4 hướng tới cumulative có mốc phù hợp. Sau đó vẫn cần chọn metric, aggregation, group và chính sách dữ liệu.

### Phần E: Lịch kiểm tra job

Một job chạy từ 01:00 và phải hoàn thành trước 03:00. Dữ liệu kết quả có thể đến muộn tối đa một khoảng đã quan sát.

Hãy viết thiết kế gồm:

- Múi giờ và những ngày job được kỳ vọng chạy.
- Thời điểm monitor kiểm tra.
- Khoảng dữ liệu cần bao phủ.
- Cách phân biệt kết quả chu kỳ hôm nay với hôm trước.
- Hành vi nếu không có kết quả.
- Đường dẫn điều tra theo run ID.

Không cần tạo ngay một monitor thật để hoàn thành bài tập. Trước hết phải làm rõ toàn bộ hợp đồng kiểm tra.

### Phần F: Thử trong môi trường học

Chọn một metric có dữ liệu trong sandbox:

1. Ghi query nguồn và định nghĩa đơn vị.
2. Dựng một threshold monitor trong preview.
3. Giữ nguyên query, thay window rồi ghi khác biệt.
4. Giữ nguyên window, thay aggregation rồi ghi khác biệt.
5. Thử một delay có lý do và kiểm tra khoảng nguồn.
6. Ghi một lần đánh giá mà bạn có thể giải thích bằng phép tính.

Nếu kiểm tra thông báo, dùng đích được phép trong môi trường học. Kiểm tra đường gửi và kiểm tra logic dữ liệu là hai phần cần xác minh riêng.

## 17. Câu hỏi tự kiểm tra

1. Window mười phút có cho biết monitor chạy bao lâu một lần không?
2. Vì sao một điểm có thể tham gia nhiều lần đánh giá?
3. Khi nào cumulative current day khác rolling 24 giờ?
4. Tại sao cần ghi múi giờ cho ngày nghiệp vụ và lịch kiểm tra?
5. Hai lớp aggregation theo series và theo thời gian khác nhau thế nào?
6. Trong điều kiện trên ngưỡng, max, average và min phản ứng khác nhau ra sao?
7. Vì sao không nên sum các ảnh chụp gauge rồi gọi là số sự kiện?
8. Evaluation delay thay đổi điểm đầu và điểm cuối cửa sổ thế nào?
9. Vì sao full window không có nghĩa dữ liệu liên tục ở mọi giây?
10. as_count() ảnh hưởng thứ tự phép tính trong công thức thế nào?
11. Một lịch chạy hằng ngày cần thêm thông tin gì để kiểm tra đúng kỳ job?
12. Bạn sẽ ghi những mốc nào để người khác tái tạo một lần đánh giá?

Một cấu hình có thể giải thích được cần trả lời đủ: chọn dữ liệu nào, gộp theo cách nào, nhìn khoảng nào và kiểm tra lúc nào. Khi các quyết định này được viết rõ, việc chọn threshold, kiểm tra nhiễu và điều tra trạng thái monitor sẽ dựa trên phép tính và yêu cầu vận hành cụ thể.
