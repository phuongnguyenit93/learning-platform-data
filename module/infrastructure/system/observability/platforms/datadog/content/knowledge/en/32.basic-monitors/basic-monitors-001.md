# Phân biệt biểu đồ phân tích và điều kiện đánh giá monitor

Bạn nhìn thấy một đỉnh vượt đường ngưỡng trên dashboard, nhưng monitor vẫn ở trạng thái OK. Trong tình huống khác, biểu đồ đã hạ xuống, còn monitor vẫn ALERT. Cả hai đều có thể là hành vi đúng nếu điều kiện đánh giá khác với cách bạn đang đọc biểu đồ.

Biểu đồ giúp khám phá dữ liệu: xu hướng, đỉnh, nhóm khác biệt và thời điểm thay đổi. Monitor biến một câu hỏi vận hành thành quy tắc được đánh giá lặp lại, rồi quản lý trạng thái và thông báo. Muốn giải thích vì sao monitor có cảnh báo hay không, cần đọc toàn bộ quy tắc thay vì chỉ nhìn hình dạng đường biểu diễn.

Bài học tập trung vào metric threshold monitor trong Datadog. Các ví dụ dùng metric giả định để làm rõ phép tính; cần thay bằng dữ liệu thực và kiểm tra kiểu metric, tag, đơn vị trước khi sử dụng. Logs, APM, RUM, service check hoặc Synthetic monitor có cách đánh giá riêng, nên không áp dụng máy móc mọi công thức trong bài cho mọi loại monitor.

Sau bài này, bạn có thể:

- Phân biệt dữ liệu nguồn, giá trị được đánh giá, trạng thái và thông báo.
- Đọc hai lớp tổng hợp trong một metric monitor query.
- Giải thích ảnh hưởng của cửa sổ, tần suất và độ trễ đánh giá.
- Nhận ra khác biệt giữa tỷ lệ của tổng và tổng hoặc trung bình các tỷ lệ.
- Đối chiếu dashboard với monitor theo đúng nhóm và khoảng thời gian.
- Chuyển một quan sát trên biểu đồ thành điều kiện có thể kiểm chứng.

## 1. Hai công cụ trả lời những câu hỏi khác nhau

Một biểu đồ có thể trả lời “CPU thay đổi thế nào trong ngày?”, “Region nào chậm hơn?” hoặc “Đỉnh lỗi có xuất hiện gần deployment không?”. Người dùng có thể zoom, chọn lại biến, đổi cách nhóm và thử nhiều giả thuyết.

Một monitor cần câu hỏi đủ cụ thể để hệ thống đánh giá mà không chờ người đọc: “Giá trị trung bình của chỉ số bận trên mỗi worker, trong năm phút vừa qua, có vượt 80% không?”.

| Nội dung | Biểu đồ phân tích | Điều kiện monitor |
| --- | --- | --- |
| Mục đích trực tiếp | Quan sát và khám phá | Quyết định điều kiện có đạt hay không |
| Phạm vi | Có thể thay đổi khi điều tra | Được xác định trong cấu hình truy vấn |
| Thời gian | Khoảng hiển thị do người xem chọn | Cửa sổ tại từng lần đánh giá |
| Kết quả chính | Một hoặc nhiều series, bảng hoặc số | Giá trị đánh giá cho từng nhóm và trạng thái |
| Ngưỡng | Có thể chỉ là marker tham khảo | Là một phần quy tắc so sánh |
| Dữ liệu thiếu | Có thể thấy khoảng trống hoặc cách fill | Phải có hành vi đánh giá và trạng thái phù hợp |
| Hành động tiếp theo | Người đọc chọn hướng điều tra | Cập nhật trạng thái, áp dụng quy tắc thông báo |

Một đường ngang màu đỏ trên dashboard không tự tạo monitor. Tương tự, một dashboard có tên “Production” không làm monitor tự nhận bộ lọc prod của dashboard đó.

Khi xuất phát từ một biểu đồ, hãy xem nó là một giả thuyết về điều kiện cần giám sát. Bạn vẫn cần xác định chính xác đối tượng, thời gian, phép tính và phản ứng khi dữ liệu thiếu.

## 2. Bốn lớp cần tách rõ khi đọc monitor

### 2.1. Dữ liệu nguồn

Đây là dữ liệu được truy vấn sau khi áp dụng metric, tag, nhóm và các hàm liên quan. Nó có thể đã được rollup hoặc tổng hợp; không nên hiểu mọi điểm trên màn hình là từng mẫu nguyên bản do ứng dụng gửi.

Ví dụ, một đường worker có các điểm trong năm phút:

```text
30, 30, 30, 30, 95
```

Các điểm này cho thấy một đỉnh. Chúng chưa cho biết monitor sẽ so 95, trung bình 43 hay một giá trị khác với ngưỡng.

### 2.2. Giá trị được đánh giá

Monitor áp dụng quy tắc đánh giá để tạo giá trị dùng so sánh. Với ví dụ trên:

```text
average = (30 + 30 + 30 + 30 + 95) / 5 = 43
maximum = 95
minimum = 30
```

Cùng dữ liệu, điều kiện average > 80 không đạt, còn maximum > 80 đạt. Khác biệt nằm ở câu hỏi được cấu hình.

### 2.3. Trạng thái monitor hoặc nhóm

Trạng thái cho biết monitor đang ở OK, WARN, ALERT hoặc một trạng thái dữ liệu phù hợp với loại và cấu hình. Nó có thể chịu ảnh hưởng của recovery threshold, lần đánh giá bị bỏ qua hoặc các tùy chọn khác.

Datadog lưu trạng thái theo nhóm; kết quả một lần đánh giá và trạng thái được giữ lại không phải lúc nào cũng trùng nhau. Một lần đánh giá bị bỏ qua có thể giữ nguyên trạng thái trước đó. [Troubleshooting Monitor Alerts](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/)

### 2.4. Thông báo

Thông báo là lớp gửi nội dung tới người hoặc tích hợp đã cấu hình. Điều kiện đạt không có nghĩa mỗi điểm dữ liệu hoặc mỗi lần đánh giá đều gửi một tin mới. Việc gửi còn liên quan đến chuyển trạng thái, người nhận, routing, renotify và các cấu hình thông báo.

Datadog cung cấp nội dung thông báo có biến và các đích nhận qua tích hợp. Khi kiểm tra việc cảnh báo, cần kiểm tra cả điều kiện lẫn cấu hình gửi. [Monitor Notifications](https://docs.datadoghq.com/monitors/notify/)

```mermaid
flowchart LR
    A["Dữ liệu được thu thập"] --> B["Truy vấn và nhóm"]
    B --> C["Cửa sổ và phép tổng hợp"]
    C --> D["Giá trị đánh giá"]
    D --> E["Ngưỡng và quy tắc trạng thái"]
    E --> F["Trạng thái từng nhóm"]
    F --> G["Quy tắc thông báo"]
```

Nếu người trực không nhận tin, cần xác định vấn đề nằm ở lớp nào. Thay ngưỡng ngay từ đầu có thể che một lỗi routing hoặc một lần đánh giá bị bỏ qua.

## 3. Đọc một metric monitor query theo từng phần

Giả sử hệ thống có metric GAUGE tên `lab.worker.busy_pct`, đơn vị phần trăm từ 0 đến 100. Mỗi worker gửi mức bận của chính nó; dữ liệu có tag env, service và worker.

Truy vấn minh họa:

```text
avg(last_5m):avg:lab.worker.busy_pct{env:prod,service:report-worker} by {worker} > 80
```

Đọc từ phạm vi dữ liệu tới điều kiện:

| Thành phần | Ý nghĩa trong ví dụ |
| --- | --- |
| lab.worker.busy_pct | Chỉ số mức bận của worker |
| env:prod, service:report-worker | Chỉ chọn dữ liệu thuộc phạm vi này |
| by {worker} | Tạo series riêng cho từng giá trị worker |
| avg: ở phần metric query | Tổng hợp các series nguồn khớp trong từng nhóm |
| avg(last_5m) | Lấy trung bình theo cửa sổ năm phút của từng nhóm |
| > 80 | Điều kiện vượt ngưỡng |

Cấu hình metric monitor phân biệt metric aggregation, group by và monitor query aggregation. Các lựa chọn này cần được đọc riêng. [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/)

Ở ví dụ này, nếu mỗi worker chỉ có một series nguồn tại một thời điểm thì lớp avg của truy vấn không làm thay đổi giá trị đó. Nếu một nhóm chứa nhiều series, lớp tổng hợp này trở nên rất quan trọng.

Đừng đọc câu query thành “worker vượt 80% trong năm phút liên tục”. Nó đang hỏi giá trị trung bình trong cửa sổ có vượt 80 hay không. Các đỉnh và đáy bên trong vẫn có thể tồn tại.

### 3.1. Tổng hợp theo không gian

Tổng hợp theo không gian gộp các series cùng thời điểm theo phạm vi và nhóm đã chọn.

Giả sử hai worker có mức bận ổn định:

| Worker | Mức bận |
| --- | --- |
| worker-a | 90% |
| worker-b | 10% |

Nếu bỏ group by và lấy trung bình cả hai, giá trị là 50%. Điều kiện trung bình toàn nhóm > 80 không đạt. Nếu đánh giá riêng từng worker, worker-a có thể đạt điều kiện > 80.

Không có kết quả nào tự động đúng cho mọi mục đích. Giám sát năng lực trung bình của cả đội worker và phát hiện một worker bị kẹt là hai yêu cầu khác nhau.

### 3.2. Tổng hợp theo thời gian

Sau khi có series của mỗi nhóm, monitor cần phép tổng hợp trong cửa sổ thời gian. Với truy vấn trên, avg(last_5m) là phần này.

Hai chữ avg trong query có thể trông giống nhau nhưng trả lời hai câu hỏi:

- Gộp những series nào trong cùng thời điểm?
- Gộp những điểm thời gian nào trong cửa sổ?

Một sai sót thường gặp là thấy dashboard dùng avg rồi cho rằng monitor đã dùng cùng phép tính. Cần xem avg đang nằm ở lớp nào.

## 4. Average, max, min và sum tạo các điều kiện khác nhau

Với một threshold monitor thông thường, dữ liệu trong cửa sổ được rút về giá trị để so sánh. Ý nghĩa của max và min còn phụ thuộc chiều so sánh: cảnh báo khi cao và cảnh báo khi thấp có cách đọc khác nhau. [Monitor Aggregators](https://docs.datadoghq.com/monitors/guide/monitor_aggregators/)

Dùng bộ dữ liệu minh họa gồm năm điểm đã căn thẳng theo thời gian:

```text
30, 30, 30, 30, 95
```

| Điều kiện | Giá trị tính được | Có đạt điều kiện không? |
| --- | --- | --- |
| avg > 80 | 43 | Không |
| max > 80 | 95 | Có |
| min > 80 | 30 | Không |
| min < 40 | 30 | Có |
| max < 40 | 95 | Không |

Bảng này mô tả phép so sánh trên bộ dữ liệu đầy đủ giả định. Trong hệ thống thật, phải xét thêm dữ liệu thiếu, nội suy, rollup và khả năng đánh giá của cửa sổ.

### 4.1. Average: mức trung bình có ý nghĩa vận hành

Average hữu ích nếu bạn quan tâm một mức sử dụng cao kéo dài đủ để trung bình tăng. Tuy nhiên, average có thể che đỉnh ngắn.

Ví dụ, hàng đợi thường có 5 job nhưng tăng lên 100 trong một phút rồi xử lý hết. Trung bình cửa sổ dài có thể thấp hơn ngưỡng, trong khi một nhóm khách hàng vẫn phải chờ lâu. Nếu tác động người dùng là thời gian chờ, có thể cần một chỉ số phản ánh thời gian chờ thay vì chỉ đổi average sang max.

Chọn phép tổng hợp phải gắn với hậu quả cần phát hiện.

### 4.2. Max: quan tâm có đỉnh vượt ngưỡng trong cửa sổ

Với điều kiện “cao hơn”, max nhạy với một điểm cao. Đỉnh còn nằm trong cửa sổ thì giá trị max vẫn cao, dù điểm mới nhất đã trở lại bình thường.

Đây là lý do biểu đồ ở phút hiện tại đã giảm nhưng monitor dùng max vẫn có thể ALERT. Người đọc đang nhìn điểm mới nhất, còn monitor đang nhìn cả cửa sổ.

Một max của dữ liệu đã được rollup vẫn là max trên series sau truy vấn. Nếu một đỉnh ngắn đã bị trung bình hóa trong bucket trước đó, việc dùng max ở lớp monitor không khôi phục được mẫu gốc đã mất trong phép tổng hợp.

### 4.3. Min: quan tâm các điểm quan sát đều cao

Với điều kiện “cao hơn”, min > ngưỡng yêu cầu điểm thấp nhất trong cửa sổ vẫn lớn hơn ngưỡng. Điều này gần với yêu cầu duy trì mức cao, nhưng chỉ trên các điểm được truy vấn và đánh giá.

Không nên gọi đó là bằng chứng tuyệt đối rằng đại lượng luôn cao liên tục ở mọi thời điểm. Ví dụ hệ thống chỉ có một mẫu cao rồi mất dữ liệu, cách xử lý dữ liệu thiếu sẽ quyết định monitor có được đánh giá và trạng thái gì.

Với yêu cầu “thấp hơn”, vai trò đổi lại: min phát hiện một điểm thấp, max < ngưỡng yêu cầu mọi điểm quan sát đều thấp.

### 4.4. Sum: tổng có phù hợp với loại dữ liệu không?

Nếu một count metric biểu thị số lần lỗi trong các khoảng, cộng các khoảng phù hợp có thể trả lời “Có bao nhiêu lỗi trong cửa sổ?”.

Nếu một gauge biểu thị số job đang chờ, cộng các ảnh chụp 10, 10, 10 không có nghĩa đã có 30 job khác nhau. Có thể đó vẫn là cùng 10 job qua ba lần đo.

Đơn vị giúp phát hiện sai nghĩa:

- Số lỗi trong cửa sổ: một tổng số sự kiện.
- Request mỗi giây: một tốc độ.
- Số job đang chờ: một mức tồn tại tại thời điểm đo.
- Thời gian phản hồi: một đại lượng đo trên request hoặc tập request.

Không chọn sum chỉ vì muốn monitor nhạy hơn. Trước hết cần biết tổng đó biểu thị đại lượng nào.

## 5. Khoảng hiển thị, cửa sổ đánh giá và tần suất đánh giá

Ba khái niệm này thường bị gọi chung là “thời gian”.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Khoảng hiển thị | Người đọc đang xem bao lâu? | Dashboard hiển thị 24 giờ |
| Cửa sổ đánh giá | Một lần monitor lấy dữ liệu trong khoảng nào? | last_5m |
| Tần suất đánh giá | Hệ thống thực hiện đánh giá bao lâu một lần? | Một lần mỗi phút theo cấu hình thông thường |
| Độ trễ đánh giá | Cửa sổ kết thúc lùi về quá khứ bao xa? | evaluation delay 120 giây |

Datadog thường đánh giá mỗi phút với cửa sổ dưới 24 giờ; cửa sổ lớn hơn hoặc lịch đánh giá tùy chỉnh có thể có tần suất khác. Source Data và Evaluated Data trong màn hình cấu hình giúp xem dữ liệu và hành vi đánh giá riêng. [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/)

### 5.1. Rolling window không chờ hết từng khối năm phút

Với cửa sổ năm phút, các lần đánh giá liên tiếp có dữ liệu chồng lấn:

```text
Lần tại 12:00 → khoảng năm phút trước 12:00
Lần tại 12:01 → khoảng năm phút trước 12:01
Lần tại 12:02 → khoảng năm phút trước 12:02
```

Ví dụ này giả định lịch mỗi phút và không có evaluation delay. Mốc biên cụ thể còn liên quan bucket của dữ liệu; mục đích sơ đồ là thể hiện cửa sổ trượt.

Đừng hiểu last_5m là “chỉ kiểm tra vào 12:00, 12:05, 12:10”. Cũng đừng coi việc một điểm cao xuất hiện ở hai lần đánh giá chồng nhau là hai sự kiện độc lập.

### 5.2. Cửa sổ dài đổi đặc tính phát hiện

Một cửa sổ average dài thường làm các biến động ngắn tác động ít hơn đến trung bình. Đổi lại, sự cố tăng đột ngột có thể cần thêm thời gian để giá trị vượt ngưỡng, và thời gian trở lại bình thường cũng thay đổi.

Giả sử trước sự cố worker ổn định ở 20%, sau đó lên 100%. Với mẫu đều và cửa sổ năm phút:

| Thành phần trong cửa sổ | Average minh họa |
| --- | --- |
| Bốn phút cũ 20%, một phút mới 100% | 36% |
| Ba phút cũ 20%, hai phút mới 100% | 52% |
| Một phút cũ 20%, bốn phút mới 100% | 84% |

Monitor average > 80 không phát hiện ngay mẫu cao đầu tiên trong ví dụ này. Đó là hệ quả của quy tắc, không phải bằng chứng monitor đang chậm do lỗi kỹ thuật.

Nếu yêu cầu vận hành cần phát hiện nhanh hơn, hãy xem lại chỉ số, cửa sổ và phép tổng hợp. Đừng tự động giảm ngưỡng mà không xem tác động đến giai đoạn bình thường.

### 5.3. Evaluation delay dịch cửa sổ

Theo API Datadog, evaluation_delay là số giây lùi thời điểm đánh giá dữ liệu, hữu ích với metric được gửi bù. [Monitor API — evaluation_delay](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/)

Giả sử:

```text
Thời điểm đánh giá: 12:00
Cửa sổ: 5 phút
Evaluation delay: 2 phút

Khoảng dữ liệu cần xem: xấp xỉ 11:53 đến 11:58
```

So monitor với điểm dashboard tại 12:00 sẽ lệch bối cảnh. Hãy xem khoảng mà monitor thực sự đánh giá.

Delay không phải chờ hai phút rồi kiểm tra lại cùng điều kiện theo trạng thái trước. Nó thay đổi khoảng dữ liệu được truy vấn ở mỗi lần đánh giá. Chọn delay dựa trên độ trễ dữ liệu đã quan sát và nhu cầu phản ứng, thay vì dùng một con số chung cho mọi nguồn.

### 5.4. Phân biệt các loại chờ

| Cấu hình hoặc hiện tượng | Tác động chính |
| --- | --- |
| Evaluation window | Lượng lịch sử dùng cho mỗi lần tính |
| Evaluation delay | Dịch cửa sổ về quá khứ |
| New group delay | Hoãn bắt đầu đánh giá nhóm mới |
| Require full window | Điều kiện dữ liệu để một lần đánh giá được thực hiện |
| Renotify | Gửi nhắc lại theo cấu hình sau khi đã có trạng thái phù hợp |

New group delay phục vụ nhóm mới, chẳng hạn cho một worker khởi động. Nó không thay thế evaluation delay của nguồn dữ liệu gửi muộn. Các cơ chế cũng không đồng nghĩa với “đại lượng phải xấu liên tục trong đúng N phút”.

## 6. Biểu đồ thay đổi khi zoom: điều đó nói gì về monitor?

### 6.1. Điểm hiển thị có thể đã được rollup

Datadog tự tổng hợp điểm để biểu đồ phù hợp với khoảng hiển thị. Rollup interval phụ thuộc truy vấn và cách hiển thị; custom rollup điều khiển việc gộp trong các bucket. [Tài liệu Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/)

Một đỉnh 30 giây có thể nhìn rất rõ khi xem 15 phút, nhưng ít rõ khi xem cả tuần. Bạn chưa thể kết luận monitor phải có trạng thái khác chỉ vì thay đổi cách zoom làm đường biểu diễn khác đi.

Để điều tra, cố định khoảng thời gian ngắn quanh lần đánh giá và dùng query đúng của monitor. Nếu vẫn khác, tiếp tục kiểm tra phép tổng hợp theo thời gian và các hàm.

### 6.2. Rollup không phải evaluation window

Ví dụ:

```text
.rollup(avg,60) → gộp mẫu thành bucket 60 giây theo cách chỉ định.
avg(last_5m)    → phép đánh giá trên cửa sổ năm phút.
```

Hai bước có thể cùng xuất hiện nhưng không thay thế nhau. Trong một pipeline đơn giản, monitor có thể nhận series các bucket rồi tiếp tục tính trung bình trong cửa sổ.

Việc căn biên bucket cũng quan trọng. Tài liệu Datadog lưu ý rollup trong monitor có thể lệch với cửa sổ đánh giá, tạo bucket chưa hoàn tất; thường nên tránh thêm rollup nếu không có lý do rõ. [Rollups in Monitors](https://docs.datadoghq.com/dashboards/functions/rollup/#rollups-in-monitors)

Không thêm moving average hoặc custom rollup chỉ để đồ thị “trông giống” điều kiện mong muốn. Mỗi hàm thêm vào cần được giải thích bằng ý nghĩa tín hiệu và ảnh hưởng tới độ trễ phát hiện.

### 6.3. Một Query Value cũng chưa chắc là giá trị monitor

Một widget số duy nhất có vẻ gần monitor vì nó rút dữ liệu về một số. Tuy nhiên, số đó có thể dùng last, avg, max hoặc sum trên khoảng khác, thậm chí scope khác do template variable.

Muốn dùng để đối chiếu một lần đánh giá, phải khớp:

- Cùng metric và query functions.
- Cùng scope và group.
- Cùng khoảng dữ liệu, kể cả evaluation delay.
- Cùng phép tính và thứ tự thao tác.
- Cùng đơn vị.

Đặc biệt với công thức có as_count(), không nên tái tạo bằng một phép chia trên dashboard rồi mặc định mọi lớp tổng hợp đã tương đương.

## 7. Tỷ lệ lỗi: cùng công thức a/b vẫn có thể khác nghĩa

### 7.1. Hai câu hỏi khác nhau

Giả sử một API có hai phút dữ liệu đã căn thẳng:

| Phút | Request lỗi | Tổng request | Tỷ lệ của phút |
| --- | --- | --- | --- |
| 1 | 10 | 100 | 10% |
| 2 | 1 | 1.000 | 0,1% |

Có ít nhất hai phép tính:

```text
Trung bình hai tỷ lệ:
(10% + 0,1%) / 2 = 5,05%

Tỷ lệ của tổng request:
(10 + 1) / (100 + 1.000) * 100 = 1%
```

Một bên cho mỗi phút trọng số như nhau. Bên kia cho mỗi request trọng số như nhau. Cả hai đều có thể có mục đích phân tích, nhưng không thể gọi chúng là cùng một điều kiện.

Nếu yêu cầu là “tỷ lệ request lỗi trong cửa sổ”, phép tính tỷ lệ của tổng thường phản ánh trực tiếp hơn tập request trong cửa sổ. Mẫu số phải cùng tập với tử số, và request lỗi phải là tập con phù hợp của request tổng.

### 7.2. as_count() có đường đánh giá riêng

Trong monitor Datadog, công thức có as_count() sử dụng đường đánh giá làm tổng hợp thời gian trước phép toán; đường thông thường áp dụng công thức trước rồi tổng hợp theo thời gian. Tài liệu khuyến nghị sum kết hợp as_count() cho tỷ lệ lỗi theo cách tổng hợp này. [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

Với metric COUNT minh họa:

```text
sum(last_5m):
sum:lab.api.failed_requests{env:prod,service:billing-api}.as_count()
/
sum:lab.api.requests{env:prod,service:billing-api}.as_count()
> 0.02
```

Query được ngắt dòng để dễ đọc; khi nhập cần dùng cú pháp query mà editor chấp nhận. Ngưỡng 0.02 ở đây tương ứng tỷ lệ 2%, vì công thức chưa nhân 100.

Điều kiện trên có ý nghĩa dự kiến là tổng request lỗi chia tổng request trong cửa sổ vượt 2%. Nó chỉ phù hợp nếu metric có mô hình đếm, scope và tag nhất quán như đã giả định.

Nếu công thức hiển thị nhân 100, ngưỡng phải cùng thang phần trăm. Ngược lại, giữ tỷ lệ từ 0 đến 1 thì không nhập ngưỡng 2 để diễn tả 2%.

### 7.3. Ví dụ sự khác biệt với một biểu đồ

Giả sử dashboard đang vẽ tỷ lệ theo từng bucket, và một bucket có 10% lỗi. Monitor tỷ lệ tổng năm phút có thể vẫn dưới 2% nếu phần lớn request ở các bucket khác thành công.

Kết luận “đường tỷ lệ đã vượt 2%, monitor bỏ sót” chỉ đúng khi đường đó biểu diễn đúng đại lượng monitor đánh giá. Bạn cần tính lại tổng tử số và mẫu số trong cửa sổ trước.

Tương tự, lấy sum của các tỷ lệ từng bucket không tạo ra tỷ lệ request của cửa sổ. Một con số tăng khi kéo dài khoảng xem có thể chỉ là tổng nhiều tỷ lệ, không phải chất lượng dịch vụ xấu hơn.

### 7.4. Không có request không phải tỷ lệ lỗi bằng 0 một cách mặc định

Nếu mẫu số bằng 0, phép chia không có giá trị tỷ lệ thông thường. Nếu chỉ có rất ít request, một lỗi duy nhất cũng tạo tỷ lệ lớn.

Vì vậy, cần phân biệt:

- Có đủ lưu lượng để đánh giá tỷ lệ có ý nghĩa.
- Không có lưu lượng nhưng đó là hành vi bình thường.
- Không có dữ liệu vì đường thu thập gặp vấn đề.
- Nguồn tử số và mẫu số không đến cùng lúc.

Các công thức trên không tự giải quyết mọi trường hợp này. Có thể cần điều kiện lưu lượng, monitor bổ sung hoặc mô hình thu thập phù hợp. Lựa chọn phụ thuộc câu hỏi vận hành và loại monitor; không nên chèn zero vào mọi chỗ trống để làm trạng thái có vẻ ổn định.

## 8. Group by ảnh hưởng điều kiện và phạm vi cảnh báo

### 8.1. Đánh giá chung và đánh giá riêng

Một dashboard có thể vẽ một đường cho mỗi region để hỗ trợ so sánh. Monitor có thể đánh giá một giá trị toàn dịch vụ, hoặc giá trị từng region, tùy query.

Giả sử dữ liệu worker:

| Region | Worker | Busy |
| --- | --- | --- |
| region-a | worker-a | 95% |
| region-a | worker-b | 95% |
| region-b | worker-c | 10% |
| region-b | worker-d | 10% |

Trung bình toàn bộ là 52,5%. Trung bình region-a là 95%. Nếu yêu cầu cần phát hiện một region bị bão hòa, trung bình toàn bộ có thể che mất vấn đề.

Cần viết rõ đơn vị chịu trách nhiệm: một worker, một queue, một region, một service hay toàn bộ hệ thống.

### 8.2. Nhóm tính toán và nhóm thông báo

Độ chi tiết của thông báo có thể được cấu hình riêng trong giới hạn các nhóm của query. API notify_by cho phép chọn một tập con các group-by tag; `["*"]` dùng cách thông báo simple alert. [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/)

Vì vậy, nhận một thông báo không tự cho biết query chỉ có một nhóm. Ngược lại, nhiều nhóm xấu không nhất thiết đồng nghĩa mỗi nhóm luôn gửi một tin độc lập trong mọi cấu hình.

Khi điều tra, chọn đúng nhóm trên trang trạng thái monitor. Đừng so nhóm worker-a với một widget đang tổng hợp tất cả worker.

### 8.3. Metadata của monitor không thay bộ lọc dữ liệu

Gắn tag quản lý như team hoặc env vào đối tượng monitor giúp tổ chức và routing. Để chọn dữ liệu prod, truy vấn dữ liệu vẫn cần scope phù hợp.

Một tên monitor có chữ prod hoặc một tag quản lý `env:prod` không đủ chứng minh query không chứa staging. Cần đọc phần from/filter trong query, giống như kiểm tra các điều kiện trong một câu truy vấn dữ liệu.

Ngoài ra, kiểm tra tag group by có mặt trên metric. Một nhóm N/A có thể thấy trên dashboard nhưng không được đánh giá như nhóm metric monitor thông thường. [Troubleshooting No Data](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/)

## 9. Dữ liệu thiếu và cửa sổ không đủ

### 9.1. Ba tình trạng cần phân biệt

| Tình trạng | Ví dụ | Ý nghĩa vận hành |
| --- | --- | --- |
| Giá trị 0 được gửi | Worker báo queue depth = 0 | Có quan sát và giá trị bằng 0 |
| Không có sự kiện khớp | Không có log lỗi trong khoảng | Phụ thuộc loại query, cách đếm và đường thu thập |
| Không có điểm metric | Agent hoặc ứng dụng ngừng gửi | Chưa biết đại lượng đang bằng bao nhiêu |

Không nên suy “không thấy lỗi” thành “dịch vụ khỏe” nếu đường dữ liệu cũng ngừng hoạt động. Với một metric báo đều, mất tín hiệu và giá trị thấp là hai điều kiện khác nhau.

### 9.2. Require full window là điều kiện về dữ liệu

Metric monitor có lựa chọn require hoặc không require full window. Datadog dùng các bucket và tiêu chí riêng để xác định cửa sổ đủ; nếu không đạt, lần đánh giá có thể bị hủy và trạng thái giữ nguyên. Nó không phải yêu cầu mọi thời điểm liên tục đều có một mẫu. [Metric Monitor — Data Window](https://docs.datadoghq.com/monitors/types/metric/#data-window)

Ví dụ, một metric chỉ gửi vài điểm cách nhau khá lâu. Dashboard kéo dài một giờ có thể vẫn vẽ được đường, nhưng monitor cửa sổ ngắn có ít dữ liệu để đánh giá. Bật full window có thể làm một số lần đánh giá bị bỏ qua.

Giải pháp cần bắt đầu từ đặc tính nguồn: tần suất gửi, độ trễ, loại metric và ý nghĩa khi không có mẫu. Đừng bật full window với mục đích chung chung “để chính xác hơn” rồi bỏ qua việc monitor không còn đánh giá như kỳ vọng.

### 9.3. Fill và nội suy có thể thay đổi câu hỏi

Một đường biểu diễn liên tục có thể chứa giá trị nội suy hoặc fill. Điều đó không bảo đảm nguồn đã gửi liên tục.

Với phép chia, tử số và mẫu số thiếu hoặc lệch bucket có thể làm kết quả không hợp lệ hoặc dẫn tới skipped evaluation. Datadog khuyến nghị cân nhắc cách fill theo loại metric và tránh nội suy count/rate tùy tiện. [Monitor Arithmetic and Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/)

Trước khi thêm fill, hãy mô tả ý nghĩa giá trị được thêm. Nếu “giữ giá trị cuối” có nghĩa một worker đã ngừng gửi nhưng vẫn được coi là bận 90%, đó là thay đổi giả định về trạng thái, không chỉ làm đẹp đường biểu đồ.

### 9.4. Chọn hành vi missing data theo ý nghĩa

Các monitor và loại query có tùy chọn xử lý thiếu dữ liệu khác nhau. Khi cấu hình, xem chính xác tùy chọn khả dụng và trạng thái kết quả; không mặc định mọi monitor đều xử lý giống nhau.

Ví dụ nguyên tắc thiết kế:

- Metric heartbeat báo đều: mất tín hiệu là một tình trạng cần phát hiện.
- Count lỗi gửi theo sự kiện: không phát sinh sự kiện có thể bình thường, nhưng cần biết đường thu thập vẫn hoạt động.
- Tỷ lệ request lỗi: mẫu số thiếu cần được xử lý khác mẫu số có request và tử số bằng 0.
- Tài nguyên đã hủy: cần phân biệt vòng đời bình thường với mất tín hiệu bất thường.

Chính sách này thuộc định nghĩa monitor. Một dashboard còn hiển thị dữ liệu cũ không chứng minh monitor đang đánh giá được dữ liệu mới.

## 10. Recovery threshold giải thích một số trạng thái tưởng như chậm

Giả sử monitor cảnh báo khi giá trị đánh giá > 80, và recovery threshold là 70.

| Giá trị đánh giá mới | Nếu trước đó đang ALERT |
| --- | --- |
| 90 | Vẫn vượt ngưỡng |
| 75 | Chưa đạt recovery threshold |
| 65 | Đã vượt qua ngưỡng phục hồi theo chiều giảm |

Recovery threshold tạo khoảng tách giữa điều kiện vào cảnh báo và điều kiện phục hồi, giúp giảm chuyển trạng thái liên tục quanh một mốc. Chiều và dấu so sánh cụ thể phụ thuộc điều kiện alert. [Recovery Thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/)

Vì vậy, nếu dashboard có đường tham khảo 80 và giá trị hiện tại là 75, trạng thái ALERT chưa chắc sai. Cần xem recovery threshold và cả phép tổng hợp trên cửa sổ.

Kết hợp thêm max(last_5m), bạn có hai lý do khác nhau khiến trạng thái chưa phục hồi:

1. Đỉnh cũ còn nằm trong cửa sổ nên giá trị đánh giá vẫn cao.
2. Giá trị đánh giá đã dưới ngưỡng alert nhưng chưa đạt ngưỡng recovery.

Hai nguyên nhân này cần được kiểm tra riêng. Đừng dùng “monitor có độ trễ” như một giải thích chung khi chưa chỉ ra đang nói tới cửa sổ, evaluation delay hay quy tắc recovery.

## 11. Đọc đúng các biểu đồ trong trang monitor

### 11.1. History và Evaluation

History Graph cho thấy dữ liệu của query; Evaluation Graph cho thấy giá trị sau khi áp dụng cách đánh giá trên cửa sổ. Hai đồ thị có thể khác về giá trị và cách khớp thời gian, nhất là khi có công thức hoặc evaluation delay. [Monitor History and Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/)

Trong ví dụ worker:

```text
History trong cửa sổ: 30, 30, 30, 30, 95
Evaluation của avg:   43
```

So ngưỡng 80 với 95 chỉ giải thích một điểm History. Để giải thích monitor average, cần so 80 với 43 tại lần đánh giá đó.

Tại màn hình cấu hình, Source Data và Evaluated Data cũng hỗ trợ hai góc nhìn tương ứng. Preview giúp kiểm tra dự kiến hành vi với cấu hình hiện tại, nhưng không thay thế việc hiểu dữ liệu và điều kiện vận hành.

### 11.2. Preview hiện tại và trạng thái lịch sử

Khi bạn sửa cửa sổ hoặc ngưỡng rồi xem preview lịch sử, bạn đang hỏi cấu hình hiện tại sẽ đánh giá dữ liệu như thế nào. Không nên mặc định đó là bằng chứng chính xác về mọi cấu hình đã từng được dùng tại thời điểm quá khứ.

Nếu điều tra một cảnh báo thật, ghi lại cấu hình áp dụng lúc cảnh báo, nhóm và thời điểm liên quan. Sau đó mới so với cấu hình mới đang thử.

### 11.3. Tái tạo một lần đánh giá

Một quy trình đối chiếu:

1. Chọn một nhóm và một thời điểm cụ thể ở Evaluation Graph.
2. Ghi giá trị được đánh giá.
3. Xác định cửa sổ dữ liệu, kể cả evaluation delay.
4. Xem các điểm nguồn trong đúng cửa sổ.
5. Kiểm tra tổng hợp không gian, tổng hợp thời gian và công thức.
6. So kết quả với threshold, recovery và tình trạng dữ liệu.
7. Sau khi giải thích trạng thái, mới kiểm tra lớp thông báo.

Có thể dùng Notebook hoặc Query Value để hỗ trợ tính một giá trị trong khoảng cố định, nhưng cần tái tạo đúng phép tính. Với as_count(), kiểm tra riêng các tổng và phép chia thay vì chỉ nhìn đường tỷ lệ.

## 12. Ba tình huống thường gặp

### 12.1. Đường vượt ngưỡng nhưng monitor không ALERT

Dữ liệu worker trong năm phút là 30, 30, 30, 30, 95. Dashboard vẽ đường và marker 80. Monitor dùng avg(last_5m) > 80.

Giá trị đánh giá là 43, nên điều kiện không đạt. Đỉnh 95 là tín hiệu đáng phân tích nhưng không đáp ứng quy tắc trung bình đã chọn.

Các hướng xem xét:

- Nếu đỉnh ngắn gây hậu quả cần phản ứng, đánh giá max hoặc chỉ số tác động phù hợp.
- Nếu mục tiêu là mức bận cao kéo dài, average có thể đang phù hợp.
- Nếu busy không phản ánh người dùng chờ, bổ sung chỉ số chờ hoặc độ trễ.

Không đổi max chỉ vì muốn đồ thị và trạng thái cùng màu. Quyết định phải dựa vào điều gì cần đánh thức người trực.

### 12.2. Đường mới đã bình thường nhưng monitor vẫn ALERT

Monitor dùng max(last_5m) > 80. Một điểm 95 vừa xuất hiện, sau đó các điểm mới đều 30.

Trong khi điểm 95 còn trong cửa sổ, max vẫn là 95. Sau khi nó ra khỏi cửa sổ, giá trị đánh giá mới có thể giảm. Nếu có evaluation delay hoặc recovery threshold, cần xét thêm hai cấu hình này.

Cách giải thích cho người trực nên cụ thể: “Monitor đang đánh giá max trong năm phút; đỉnh 95 vẫn nằm trong cửa sổ của lần đánh giá này”. Câu đó hữu ích hơn “Datadog cập nhật chậm”.

### 12.3. Dashboard có dữ liệu nhưng monitor không đánh giá như kỳ vọng

Dashboard đang hiển thị mọi môi trường trong 24 giờ; monitor chỉ chọn prod, group by worker và dùng last_5m.

Sau khi thu hẹp dashboard về đúng prod, một số series bị mất do thiếu worker tag. Phần còn lại có dữ liệu thưa và được gửi muộn.

Ở đây có nhiều sai khác độc lập:

- Scope môi trường khác.
- Tag group by thiếu.
- Cửa sổ ngắn hơn khoảng hiển thị.
- Thời điểm dữ liệu đến ảnh hưởng khả năng đánh giá.

Cần sửa hoặc xác nhận từng khác biệt. Giảm ngưỡng không giúp monitor có thêm dữ liệu đúng.

## 13. Chuyển quan sát thành một điều kiện có thể vận hành

### Bước 1: Viết tác động và đối tượng

Ví dụ ban đầu: “Worker trông có vẻ rất bận”.

Viết lại thành yêu cầu: “Phát hiện từng worker của report-worker ở prod có mức bận trung bình cao, vì nó có thể làm thời gian chờ công việc tăng”.

Câu này vẫn cần kiểm tra quan hệ với thời gian chờ, nhưng đã chỉ rõ scope và đơn vị đánh giá.

### Bước 2: Xác nhận metric đo đúng điều cần biết

Busy là phần trăm gì: CPU, thread hoạt động, slot xử lý hay một định nghĩa riêng? Nó được gửi bao lâu một lần? Một worker có nhiều series theo queue không?

Nếu metric chưa có định nghĩa rõ, dừng việc chọn ngưỡng để làm rõ dữ liệu. Một query đúng cú pháp không sửa được phép đo sai nghĩa.

### Bước 3: Chọn phép tổng hợp theo câu hỏi

| Câu hỏi vận hành | Hướng phép tính cần xem xét |
| --- | --- |
| Một đỉnh có đáng quan tâm không? | Max trên cửa sổ phù hợp |
| Mức cao trung bình có gây tác động không? | Average |
| Các điểm quan sát đều cao không? | Min với điều kiện trên ngưỡng |
| Có bao nhiêu lỗi trong cửa sổ? | Tổng trên mô hình count phù hợp |
| Bao nhiêu phần request thất bại? | Tỷ lệ tổng lỗi trên tổng request |
| Một nhóm có bị che bởi trung bình chung không? | Group by đúng đơn vị chịu ảnh hưởng |

Bảng là hướng thiết kế, không phải công thức dùng chung cho mọi nguồn. Cần kiểm tra đánh đổi giữa phát hiện nhanh, nhiễu và mức tác động.

### Bước 4: Chọn thời gian và chính sách dữ liệu

Ghi cụ thể:

- Cửa sổ đánh giá.
- Tần suất dự kiến theo loại cấu hình.
- Độ trễ dữ liệu và evaluation delay nếu cần.
- Cách xử lý nhóm mới.
- Require full window.
- Hành vi khi không có điểm dữ liệu.

Không dùng một trường “duration” để bao hàm tất cả các quyết định này trong mô tả.

### Bước 5: Chọn threshold và recovery có căn cứ

Dùng dữ liệu giai đoạn bình thường và giai đoạn có tác động để xem điều kiện có phân biệt được hai trường hợp không. Ghi đơn vị ngưỡng và lý do vận hành.

Ngưỡng 80 trong bài chỉ minh họa phép tính. Nó không phải khuyến nghị chung rằng mọi worker, CPU hay pool đều nên cảnh báo ở 80%.

### Bước 6: Chuẩn bị đường điều tra

Thông báo nên dẫn người nhận tới dữ liệu đúng nhóm và khoảng thời gian. Với ví dụ worker, đường đi có thể là:

```text
Monitor worker busy
→ queue wait và tuổi job cũ nhất
→ logs/traces của job chậm
→ tài nguyên và dependency
→ runbook xử lý đã được nhóm thống nhất
```

Giá trị của monitor đến từ khả năng hỗ trợ quyết định. Nếu điều kiện đúng nhưng không có hành động hoặc bằng chứng tiếp theo, cần xem lại mức ưu tiên và thiết kế quy trình.

## 14. Bảng đối chiếu khi dashboard và monitor khác nhau

| Kiểm tra | Điều cần ghi nhận | Dấu hiệu sai khác |
| --- | --- | --- |
| Metric | Tên, kiểu, định nghĩa | Cùng tên gần giống nhưng khác nguồn |
| Đơn vị | Giây, ms, byte, tỷ lệ, phần trăm | Hiển thị đổi đơn vị nhưng threshold giữ thang khác |
| Scope | env, service, region, tag khác | Dashboard theo biến, monitor dùng lọc cố định khác |
| Group | Các tag group by và nhóm đang xem | So một nhóm với trung bình toàn bộ |
| Tổng hợp không gian | avg, sum, min, max theo series | Worker xấu bị gộp với worker tốt |
| Tổng hợp thời gian | avg, min, max, sum trên cửa sổ | So đỉnh với average |
| Công thức | Tử số, mẫu số, thứ tự tính | Tỷ lệ của tổng khác trung bình tỷ lệ |
| Rollup và hàm | Bucket, moving rollup, fill | Điểm hiển thị đã bị làm mượt |
| Cửa sổ | Khoảng nguồn của lần đánh giá | Dashboard 24 giờ, monitor năm phút |
| Delay | Khoảng lùi và nhóm mới | So sai thời điểm |
| Dữ liệu thiếu | Mẫu, tag, timestamp, khả năng đánh giá | Trạng thái cũ bị hiểu là kết quả mới |
| Recovery | Điều kiện phục hồi | Dưới alert threshold nhưng chưa phục hồi |
| Thông báo | Trạng thái, người nhận, routing | Điều kiện đạt nhưng không có tin ở đích mong muốn |

Thứ tự này đi từ dữ liệu tới phép tính rồi tới vận hành. Nó giúp tránh việc sửa một lớp trong khi nguyên nhân nằm ở lớp khác.

## 15. Bài thực hành với phép tính nhỏ

### Phần A: So sánh các aggregator

Giả sử một gauge có các điểm đã căn thẳng trong cửa sổ:

```text
20, 20, 90, 90, 90
```

Tính:

1. Average.
2. Max.
3. Min.
4. Điều kiện nào đạt nếu ngưỡng là > 80?
5. Giá trị mới nhất có đủ để suy ra kết quả average không?

Kết quả đối chiếu: average bằng 62, max bằng 90, min bằng 20. Chỉ max > 80 đạt trên bộ dữ liệu này. Giá trị cuối 90 không cho biết trung bình toàn cửa sổ.

### Phần B: Scope toàn bộ và scope theo nhóm

Hai region có mức trung bình trong cửa sổ:

```text
region-a = 92
region-b = 12
```

Giả sử mỗi region có một series với trọng số bằng nhau trong ví dụ.

1. Tính average toàn bộ.
2. So với điều kiện > 80.
3. So với monitor đánh giá từng region.
4. Viết hai câu hỏi vận hành khác nhau mà hai cấu hình đang trả lời.

Kết quả đối chiếu: average toàn bộ là 52. Một monitor toàn bộ theo average không đạt điều kiện; nhóm region-a đạt nếu được đánh giá riêng với cùng ngưỡng và dữ liệu đủ.

### Phần C: Tỷ lệ tổng và trung bình tỷ lệ

Dùng dữ liệu:

| Khoảng | Lỗi | Request |
| --- | --- | --- |
| A | 4 | 20 |
| B | 6 | 980 |

1. Tính tỷ lệ từng khoảng.
2. Tính trung bình hai tỷ lệ.
3. Tính tỷ lệ tổng.
4. Nếu ngưỡng là 5%, kết quả khác nhau ra sao?

Tỷ lệ từng khoảng là 20% và khoảng 0,6122%. Trung bình hai tỷ lệ khoảng 10,3061%, còn tỷ lệ tổng là 1%. Hai cách đặt trọng số tạo quyết định khác nhau.

### Phần D: Khớp thời gian đánh giá

Giả sử monitor được đánh giá tại 16:10, cửa sổ mười phút và delay ba phút.

1. Xác định khoảng dữ liệu xấp xỉ cần đối chiếu.
2. Giải thích vì sao điểm nguồn tại 16:10 chưa phải dữ liệu tương ứng.
3. Ghi cả hai mốc tuyệt đối và múi giờ trong bản điều tra.

Khoảng đối chiếu xấp xỉ 15:57 đến 16:07. Mốc 16:10 là thời điểm thực hiện đánh giá, trong khi cửa sổ nguồn đã được lùi lại.

### Phần E: Kiểm tra trong Datadog

Trong môi trường học, chọn một metric có dữ liệu và một scope nhỏ:

1. Vẽ query nguồn.
2. Mở cấu hình metric threshold monitor phù hợp.
3. So Source Data và Evaluated Data.
4. Đổi average sang max trong preview và ghi sự khác biệt.
5. Xem một trường hợp thiếu dữ liệu hoặc scope không có dữ liệu.
6. Ghi cấu hình đầy đủ để người khác tái tạo phép đối chiếu.

Chỉ gửi thông báo thử tới đích được phép sử dụng trong môi trường học. Việc bấm thử thông báo kiểm tra đường gửi; nó không tự chứng minh điều kiện dữ liệu sẽ kích hoạt đúng trong sản xuất.

## 16. Câu hỏi tự kiểm tra

1. Vì sao một đỉnh trên dashboard chưa đủ chứng minh monitor average phải ALERT?
2. Hai lớp avg trong một metric monitor query khác nhau ở đâu?
3. Max(last_5m) có thể còn cao khi điểm mới nhất đã giảm vì sao?
4. Min > ngưỡng có chứng minh đại lượng cao liên tục trong mọi giây không?
5. Vì sao sum của gauge queue depth không phải tổng job đã phát sinh?
6. Evaluation delay khác new group delay và renotify thế nào?
7. Vì sao tỷ lệ tổng request khác trung bình tỷ lệ từng phút?
8. Khi monitor có as_count(), cần chú ý thứ tự phép tính nào?
9. Một lần đánh giá bị bỏ qua có ý nghĩa gì đối với trạng thái đang hiển thị?
10. Vì sao cần kiểm tra scope của query thay vì suy từ tên hoặc tag quản lý monitor?
11. Preview với cấu hình mới có chứng minh cấu hình lịch sử đã hoạt động giống vậy không?
12. Cần kiểm tra gì trước khi thay threshold vì không nhận được thông báo?

Bạn đã nắm được bài học khi có thể chọn một nhóm, một thời điểm đánh giá, xác định đúng dữ liệu nguồn và tự tính được vì sao điều kiện đạt hoặc không đạt. Khi đó, biểu đồ là công cụ kiểm tra và điều tra; monitor là quy tắc được mô tả rõ, có dữ liệu phù hợp và có đường phản ứng cụ thể.
