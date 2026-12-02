# Phân biệt as_count, as_rate, rate và derivative

Một đường request có giá trị 2 có thể mang nghĩa 2 request trong một khoảng thu thập, 2 request mỗi giây hoặc mức tăng của tốc độ request. Chọn sai phép chuyển đổi có thể tạo biểu đồ hợp lệ nhưng sai đơn vị và sai kết luận vận hành.

Bài này phân biệt cách hiển thị COUNT/RATE với cách tính độ thay đổi của một chuỗi. Bạn sẽ học cách đọc nguồn dữ liệu, chọn `as_count()`, `as_rate()` hoặc `derivative()`, xử lý ý nghĩa của từ “rate” và kiểm tra tác động lên monitor.

## 1. Đọc từ rate theo đúng ngữ cảnh

| Tên hoặc cách dùng | Nó là gì? | Câu hỏi cần trả lời |
|---|---|---|
| `RATE` trong loại metric | Dữ liệu biểu diễn biến thiên đã chuẩn hóa theo giây | Giá trị đã có đơn vị mỗi giây chưa? |
| `.as_rate()` trong truy vấn | Modifier để hiển thị metric COUNT/RATE ở dạng tốc độ | Muốn xem bao nhiêu sự kiện mỗi giây? |
| `.as_count()` trong truy vấn | Modifier để hiển thị số lượng theo bucket thời gian | Muốn xem bao nhiêu sự kiện trong mỗi bucket? |
| Nhóm Rate functions | Các hàm phân tích thay đổi như `per_second()`, `diff()`, `derivative()` | Đang biến đổi chuỗi bằng phép toán nào? |
| `self.rate(...)` trong Agent check | Hàm xử lý giá trị mẫu ở phía thu thập | Đầu vào là số tích lũy hay tốc độ đã tính? |
| Rate như thuật ngữ nghiệp vụ | Tốc độ hoặc tỷ lệ, tùy đại lượng | Đơn vị là request/s hay phần trăm lỗi? |

Không suy ra một hàm truy vấn `rate()` phổ quát chỉ từ tên bài hoặc từ một ví dụ của SDK khác. Trong cú pháp Datadog của bài, hãy dùng đúng modifier hoặc tên hàm mà trình soạn thảo hỗ trợ. Nhóm Rate của Datadog có các hàm được đặt tên rõ như `per_second()` và `derivative()`. [Rate functions](https://docs.datadoghq.com/dashboards/functions/rate/).

Một “error rate” bằng 2% là tỷ lệ số lỗi trên tổng request, không cùng đại lượng với throughput bằng 2 request/s. Tên chứa chữ rate chưa đủ để chọn phép toán.

## 2. Phân biệt ba dạng dữ liệu đầu vào

Trước khi thêm hàm, xác định mỗi giá trị gửi lên có nghĩa gì.

| Dạng giá trị nguồn | Ví dụ | Ý nghĩa |
|---|---|---|
| Số sự kiện trong khoảng | 20 request trong 10 giây vừa qua | Một delta theo khoảng |
| Tốc độ đã chuẩn hóa | 2 request/s cho khoảng vừa qua | Đã chia số sự kiện cho thời gian |
| Bộ đếm tích lũy | 1.000 rồi 1.020 request từ khi tiến trình bắt đầu | Cần lấy chênh lệch để biết số mới phát sinh |
| Gauge trạng thái | Hàng đợi có 7 rồi 12 phần tử | Mức hiện tại có thể tăng hoặc giảm tự nhiên |

COUNT của Datadog biểu diễn lượng sự kiện trong một khoảng, còn RATE biểu diễn lượng sự kiện mỗi giây. Loại gửi và loại trong ứng dụng có thể khác nhau; phải xem cả tài liệu nguồn lẫn metadata của metric. [Metrics Types](https://docs.datadoghq.com/metrics/types/).

Một metric tên `requests_total` có thể được integration xử lý thành delta trước khi tới Datadog. Một metric tên `requests_per_second` có thể được lưu như GAUGE. Đọc tên để tìm hiểu, sau đó xác minh loại và cách gửi; đừng xem hậu tố là hợp đồng toán học.

Các bước xác minh tối thiểu:

1. Tìm nơi metric được tạo hoặc tài liệu của integration.
2. Xem in-app type trong Metrics Catalog.
3. Xem đơn vị và interval liên quan.
4. Kiểm tra chuỗi mẫu của một nguồn riêng.
5. Xác định muốn số lượng, tốc độ hay độ thay đổi của chính tốc độ đó.

## 3. as_count(): số lượng theo bucket thời gian

Ví dụ một metric đã được thu thập đúng dưới dạng COUNT hoặc RATE để biểu diễn request mới phát sinh:

```text
sum:learning.requests.completed{env:lab,service:checkout-api}.as_count()
```

Ý định là gộp các nguồn trong scope và xem số request theo mỗi bucket của truy vấn. `sum:` đầu biểu thức gộp theo nguồn; `as_count()` liên quan cách biểu diễn theo thời gian.

Nếu muốn thử bucket 60 giây:

```text
sum:learning.requests.completed{env:lab,service:checkout-api}.rollup(sum,60).as_count()
```

Datadog vẫn áp dụng giới hạn rollup của truy vấn. Chọn khoảng thời gian phù hợp để bucket thử không bị một rollup bắt buộc lớn hơn thay thế.

Với COUNT, modifier đặt tổng hợp thời gian theo SUM và không nội suy. Với RATE, nó còn chuyển đổi từ biểu diễn đã chuẩn hóa bằng interval liên quan. Số trên một điểm của biểu đồ phụ thuộc bucket; không coi nó là tổng tích lũy từ lúc dịch vụ khởi động. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/).

Một tổng theo cửa sổ cần thêm quyết định tổng hợp các bucket trong cửa sổ đó. Ví dụ, 120 request trong mỗi phút không có nghĩa Query Value lấy trung bình 15 phút sẽ tự hiện tổng 1.800. Phải kiểm tra phép giảm kết quả theo thời gian mà widget hoặc monitor đang dùng.

## 4. as_rate(): xem lượng sự kiện mỗi giây

Cùng nguồn dữ liệu, đổi sang dạng tốc độ:

```text
sum:learning.requests.completed{env:lab,service:checkout-api}.as_rate()
```

Hoặc thử bucket 60 giây:

```text
sum:learning.requests.completed{env:lab,service:checkout-api}.rollup(sum,60).as_rate()
```

`as_rate()` không có nghĩa “lấy đạo hàm của bất kỳ chuỗi nào”. Nó dùng loại metric và interval để biểu diễn tốc độ phù hợp. Đặc biệt, một RATE đã mang đơn vị request/s không cần bị lấy chênh lệch giữa hai điểm chỉ để tiếp tục biểu diễn request/s.

Với RATE, hành vi chuẩn hóa còn phụ thuộc metadata interval. Tài liệu hiện hành mô tả việc giới hạn độ nhỏ của rollup theo interval, điều chỉnh các bucket và xử lý bucket cuối chưa đầy; khi thiếu metadata interval, đường tính có thể dùng AVG. Vì vậy, không rút gọn mọi trường hợp thành “cộng các điểm rồi chia thêm cho số giây” mà bỏ qua cách dữ liệu đã được chuẩn hóa.

Nếu đồ thị lệch một hệ số gần 10, 60 hoặc một chu kỳ thu thập, kiểm tra interval và loại dữ liệu trước khi thêm phép nhân chia thủ công. Một công thức tình cờ đúng ở khoảng xem một giờ có thể sai khi đổi sang một ngày.

## 5. Ví dụ số: 120 request trong một phút

Giả sử một nguồn xử lý đều 20 request trong mỗi khoảng 10 giây. Có sáu khoảng đầy đủ, không có mẫu thiếu, không có sampling và metadata interval đúng là 10 giây.

| Khoảng | Delta request | Tốc độ tương đương |
|---|---:|---:|
| 0–10 giây | 20 | 2 request/s |
| 10–20 giây | 20 | 2 request/s |
| 20–30 giây | 20 | 2 request/s |
| 30–40 giây | 20 | 2 request/s |
| 40–50 giây | 20 | 2 request/s |
| 50–60 giây | 20 | 2 request/s |

Trong bucket một phút đầy đủ:

- Số request là `20 × 6 = 120`.
- Tốc độ trung bình là `120 / 60 = 2 request/s`.

Hai biểu diễn trả lời hai câu hỏi khác nhau về cùng công việc.

Nếu đổi sang bucket năm phút và giữ tốc độ đều, số lượng mỗi bucket sẽ lớn hơn: `2 × 300 = 600`. Tốc độ vẫn gần 2 request/s. Đây là lý do hình dạng và độ cao của biểu đồ count có thể thay đổi khi đổi rollup.

Phép cộng `2 + 2 + 2 + 2 + 2 + 2 = 12` chưa phải tổng request của một phút. Các số 2 có đơn vị request/s và đại diện cho những khoảng thời gian; cần xét thời lượng tương ứng. Phép nhân `2 × 10 × 6 = 120` chỉ hợp lệ trong giả định các khoảng đầy đủ và đều như ví dụ.

Khi làm với dữ liệu thật, hãy tránh dùng bucket đầu hoặc cuối chưa trọn vẹn để kiểm tra một hệ số. Chọn các bucket nội bộ đầy đủ và xem cả dữ liệu có đến chậm hay không.

## 6. DogStatsD count có thể được lưu như RATE

Trong DogStatsD, ứng dụng có thể tăng một count sau mỗi thao tác hoặc gửi delta số lượng đã phát sinh. Agent tổng hợp trong flush interval và lưu giá trị được chuẩn hóa theo thời gian dưới dạng RATE. Vì vậy, nhìn thấy số thập phân hoặc in-app type RATE sau khi gọi count không tự chứng minh việc thu thập bị sai. [Gửi metric bằng DogStatsD](https://docs.datadoghq.com/metrics/custom_metrics/dogstatsd_metrics_submission/).

Ví dụ giả định Agent nhận 20 sự kiện trong 10 giây. Tốc độ tương ứng là 2 sự kiện/s. Bạn có thể muốn:

```text
sum:learning.requests.completed{env:lab}.as_rate()
```

để xem throughput, hoặc:

```text
sum:learning.requests.completed{env:lab}.as_count()
```

để xem lượng theo bucket.

Điều kiện quan trọng là ứng dụng đã gửi delta đúng. Nếu ứng dụng liên tục gửi tổng tích lũy 1.000, 1.020, 1.060 bằng một hàm coi đầu vào là lượng sự kiện mới, Agent sẽ cộng những giá trị đó như các delta. Thêm modifier ở truy vấn không khôi phục được ngữ nghĩa đã sai từ nguồn.

Không đổi in-app type trong Catalog chỉ để làm đường biểu đồ trông đẹp hơn. Đổi loại có thể ảnh hưởng dashboard, monitor và diễn giải dữ liệu lịch sử. Khi sửa một hợp đồng metric, cân nhắc tên mới và một giai đoạn chuyển đổi rõ ràng.

## 7. derivative(): độ thay đổi chia cho thời gian

Với hai điểm liên tiếp của một chuỗi, mô hình cơ bản là:

```text
derivative = (giá_trị_mới - giá_trị_cũ) / (thời_điểm_mới - thời_điểm_cũ)
```

Nếu nguồn là một bộ đếm tích lũy chưa được chuyển thành delta, đạo hàm có thể mô tả tốc độ tăng của bộ đếm trong giai đoạn nó tăng đều.

Ví dụ nguồn GAUGE lưu giá trị tổng tích lũy cho một instance:

| Thời điểm | Giá trị cumulative |
|---|---:|
| 00:00:00 | 1.000 |
| 00:00:10 | 1.020 |
| 00:00:20 | 1.060 |
| 00:00:30 | 20 |
| 00:00:40 | 50 |

Với giả định mỗi điểm đi vào phép tính đúng tại các thời điểm trên:

| Đoạn | Chênh lệch | Đạo hàm |
|---|---:|---:|
| 00:00:00 → 00:00:10 | 20 | 2 request/s |
| 00:00:10 → 00:00:20 | 40 | 4 request/s |
| 00:00:20 → 00:00:30 | -1.040 | -104 request/s |
| 00:00:30 → 00:00:40 | 30 | 3 request/s |

Điểm âm lớn có thể do tiến trình restart làm reset counter. Nó không có nghĩa ứng dụng đã xử lý âm 1.040 request.

Truy vấn minh họa cho một instance:

```text
derivative(max:learning.worker.completed_total{env:lab,instance:worker-a})
```

Hàm tính `diff/dt` của chuỗi. Các điểm thực tế còn chịu rollup và các bước xử lý truy vấn; bảng trên là phép tính lý tưởng trên các mẫu đã chỉ định, không phải bảo đảm rằng mọi biểu đồ zoom xa giữ nguyên chúng.

Nếu nguồn là gauge hàng đợi, đạo hàm có thể có nghĩa khác: hàng đợi đang tăng thêm hoặc giảm đi bao nhiêu phần tử mỗi giây. Giá trị âm lúc hàng đợi được giải phóng là thông tin có ý nghĩa, không phải lỗi cần loại bỏ.

## 8. Tại sao derivative của RATE trả lời câu hỏi khác?

Giả sử throughput của dịch vụ đã là:

| Thời điểm | Throughput |
|---|---:|
| 00:00:00 | 2 request/s |
| 00:00:10 | 4 request/s |
| 00:00:20 | 4 request/s |

Đạo hàm giữa hai điểm đầu là:

```text
(4 - 2) / 10 = 0,2 request/s²
```

Giữa hai điểm sau, kết quả bằng 0. Dịch vụ vẫn xử lý 4 request/s nhưng tốc độ không tăng nữa.

Vì thế, một đường derivative bằng 0 không có nghĩa không có request. Nó có thể chỉ có nghĩa đại lượng đầu vào đang ổn định.

Quy tắc kiểm tra bằng đơn vị:

| Đầu vào | Sau derivative |
|---|---|
| Tổng byte tích lũy | Byte/s |
| Độ dài hàng đợi, đơn vị phần tử | Phần tử/s |
| Request/s | Request/s² |
| Dung lượng bộ nhớ đang dùng, đơn vị byte | Byte/s thay đổi mức sử dụng |

Khi mục tiêu là throughput của một RATE, bắt đầu bằng biểu diễn rate đúng. Chỉ tính đạo hàm nếu câu hỏi thật sự là throughput đang tăng hoặc giảm nhanh thế nào.

## 9. per_second, diff, monotonic_diff và throughput

Nhóm Rate có nhiều phép khác nhau; hãy đọc tên và đầu vào thay vì dùng thay thế tùy ý.

| Hàm | Phép toán được mô tả | Điều cần chú ý |
|---|---|---|
| `diff()` | Chênh lệch giá trị giữa các khoảng | Chưa chia cho số giây |
| `derivative()` | Chênh lệch chia thời gian | Có thể mang dấu âm; đơn vị bị chia thêm cho giây |
| `per_second()` | Tốc độ thay đổi theo giây | Chọn theo ngữ nghĩa nguồn và kiểm tra reset |
| `monotonic_diff()` | Chênh lệch theo hướng dương | Không tự khôi phục mọi sự kiện khi mất mẫu hoặc reset |
| `throughput()` | Giá trị bucket chia cho số giây trong bucket | Phù hợp với lượng theo bucket, không phải lý do chia RATE thêm lần nữa |

Ví dụ, 20 sự kiện trong bucket 10 giây có throughput 2 sự kiện/s. Nhưng RATE đã bằng 2 sự kiện/s mà lại chia thêm cho 10 sẽ có giá trị 0,2 với cách diễn giải sai.

Một delta 40 giữa hai mẫu cách nhau 10 giây và delta 40 giữa hai mẫu cách nhau 20 giây có cùng `diff` nhưng tốc độ khác nhau: lần lượt 4 và 2 đơn vị/s. Không lấy chênh lệch rồi chia bằng một hằng số nếu thời điểm thực tế không đều.

Không mặc định `per_second()` là tên khác của `as_rate()`. Modifier COUNT/RATE sử dụng thông tin loại và interval; nhóm hàm rate phân tích thay đổi hoặc bucket của chuỗi theo phép toán được chọn.

Cũng không mặc định một thao tác bỏ chênh lệch âm đã giải quyết hoàn chỉnh reset. Nếu counter trở về 0 giữa hai lần lấy mẫu, bạn có thể không biết chính xác bao nhiêu sự kiện đã xảy ra trước và sau reset chỉ từ hai giá trị.

## 10. rate ở phía Agent check là bước thu thập

Trong custom Agent check, các hàm gửi có hợp đồng khác nhau. `self.rate(name, value, ...)` lấy mẫu giá trị nguồn rồi tính chênh lệch theo thời gian; kết quả được lưu như GAUGE đã có tốc độ. `self.monotonic_count(...)` dùng cho bộ đếm tăng dần và gửi delta dưới dạng COUNT. [Custom Agent Check submission](https://docs.datadoghq.com/metrics/custom_metrics/agent_metrics_submission/).

Ví dụ về ý nghĩa, không phải một check hoàn chỉnh:

```python
# raw_completed_total là giá trị counter tích lũy đọc từ ứng dụng.
self.monotonic_count(
    "learning.worker.completed",
    raw_completed_total,
    tags=["env:lab", "service:checkout-worker"],
)
```

Nếu đã có tốc độ do nguồn tính sẵn, chẳng hạn 2 request/s, không truyền nó vào một hàm còn tiếp tục lấy chênh lệch của các mẫu để mong giữ nguyên throughput. Chọn hàm gửi phù hợp với dữ liệu đã tính.

Tương tự, không áp dụng thêm derivative chỉ vì metric do hàm `rate` tạo ra có loại GAUGE. Gauge đó có thể đã chứa đơn vị request/s; đạo hàm tiếp sẽ phân tích thay đổi của tốc độ.

Điều này cho thấy ba lớp cần được nối lại: giá trị nguồn → phép xử lý ở Agent → phép xử lý trong truy vấn. Tên giống nhau ở các lớp không bảo đảm cùng phép toán.

## 11. Gauge không được sửa thành count bằng một hậu tố

Một gauge hàng đợi 7, 12, 3 mô tả trạng thái. Thêm `.as_count()` không biến nó thành số tác vụ đã hoàn thành; thêm `.as_rate()` không tự tạo lưu lượng xử lý.

Trong Metrics Explorer, các modifier COUNT/RATE không đổi gauge thành biểu diễn count/rate như với các loại tương ứng. Tuy nhiên, trong monitor có trường hợp `as_count()` ảnh hưởng đường đánh giá và thứ tự tổng hợp, chẳng hạn với `pct_change()`. Vì vậy, không khái quát rằng “thêm vào gauge luôn hoàn toàn vô tác dụng trong mọi ngữ cảnh”.

Cách sửa phụ thuộc câu hỏi:

- Muốn số tác vụ hoàn tất: phát một metric sự kiện hoặc delta đúng từ ứng dụng.
- Muốn hàng đợi tăng nhanh thế nào: xem độ thay đổi của gauge, với đơn vị phần tử/s.
- Muốn tốc độ xử lý: dùng counter đã được thu thập đúng hoặc metric throughput sẵn có.
- Muốn tỷ lệ lỗi: dùng lỗi và tổng request có cùng phạm vi, rồi chọn phép chia và tổng hợp phù hợp.

Một đường biểu đồ “có vẻ hợp lý” không đủ chứng minh đại lượng đã đổi đúng ý nghĩa.

## 12. as_count trong monitor còn thay đổi thứ tự phép tính

Monitor có phép chia và `as_count()` có thể dùng một đường đánh giá riêng: tổng hợp theo cửa sổ trước rồi thực hiện phép toán. Đây là khác biệt quan trọng khi tính tỷ lệ lỗi. [as_count trong monitor evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Giả sử có hai bucket đầy đủ, được căn chỉnh, cùng scope:

| Bucket | Lỗi | Tổng request | Tỷ lệ bucket |
|---|---:|---:|---:|
| A | 1 | 10 | 10% |
| B | 1 | 1.000 | 0,1% |

Tỷ lệ của toàn cửa sổ:

```text
(1 + 1) / (10 + 1.000) = 2 / 1.010 ≈ 0,198%
```

Trung bình không trọng số của hai tỷ lệ:

```text
(10% + 0,1%) / 2 = 5,05%
```

Cả hai phép tính đều có thể được thực hiện về mặt toán học nhưng trả lời hai câu hỏi khác nhau. Nếu cần tỷ lệ request lỗi trên tổng request của cả cửa sổ, dùng phép tổng lỗi chia tổng request.

Một biểu thức metric monitor minh họa cho ý định đó:

```text
sum(last_5m):sum:learning.requests.errors{env:lab,service:checkout-api}.as_count() / sum:learning.requests.total{env:lab,service:checkout-api}.as_count() > 0.02
```

Đây là tỷ số dạng phần đơn vị, nên ngưỡng 0.02 tương ứng 2%. Nếu nhân công thức với 100 thì ngưỡng phải dùng đơn vị phần trăm tương ứng. Không trộn ngưỡng 2 với tỷ số chưa nhân 100.

Ví dụ giả định các metric đếm đúng, tag và bucket tương thích, tổng request khác 0. Một monitor thực tế còn phải xử lý dữ liệu thiếu, lưu lượng thấp, scope theo nhóm và độ trễ nhận dữ liệu.

Khi so sánh với một monitor dùng `as_rate()`, đọc cả phép tổng hợp ngoài cửa sổ như `sum(last_5m)` hoặc `avg(last_5m)`. Đổi suffix mà giữ nguyên mọi phần còn lại không bảo đảm còn cùng ý nghĩa.

## 13. Reset, mất mẫu và gộp nhiều instance

Một counter tích lũy thường thuộc một tiến trình hoặc instance. Giữ khả năng phân biệt nguồn khi kiểm chứng reset; không ghép các nguồn có vòng đời khác nhau rồi diễn giải như một bộ đếm duy nhất.

Tình huống ví dụ:

- Instance A có counter đang ở 1.000.
- Instance B có counter đang ở 20.
- A dừng hoặc restart giữa các mẫu.

Một chuỗi gộp thiếu thông tin nguồn có thể sụt mạnh chỉ vì thành phần của tập nguồn thay đổi. Phân tích riêng từng instance giúp phân biệt reset, mất mẫu và thay đổi lưu lượng.

Rollup cũng ảnh hưởng kết quả. Nếu một bucket lấy trung bình nhiều giá trị của counter tích lũy, các điểm đi vào phép derivative đã khác các mẫu gốc. Giữ time range và độ phân giải đủ nhỏ khi điều tra một lần restart, sau đó mới xem xu hướng dài.

Nội suy không phải sự kiện thực tế được đo. Modifier count/rate có thể tắt nội suy theo loại metric, còn gauge có hành vi riêng. Đừng thêm dữ liệu giả để làm mất khoảng trống rồi dùng nó như bằng chứng hệ thống xử lý đều. [Interpolation and Fill](https://docs.datadoghq.com/metrics/guide/interpolation-the-fill-modifier-explained/).

Nếu mục tiêu là đếm sự kiện đáng tin cậy quanh restart, ưu tiên thiết kế instrumentation và collector hiểu đúng counter từ đầu. Hàm ở dashboard không thể tạo lại thông tin mà hệ thống chưa từng thu thập.

## 14. Quy trình chọn phép toán

| Câu hỏi | Nguồn đang có | Hướng xử lý |
|---|---|---|
| Bao nhiêu request trong mỗi bucket? | COUNT/RATE đúng ngữ nghĩa | `as_count()`, kiểm tra rollup |
| Bao nhiêu request mỗi giây? | COUNT/RATE đúng ngữ nghĩa | `as_rate()`, kiểm tra interval |
| Counter tích lũy tăng nhanh thế nào? | Cumulative chưa chuyển đổi | Kiểm tra cách thu thập; derivative chỉ khi hiểu reset và rollup |
| Hàng đợi đang phình ra nhanh thế nào? | Gauge trạng thái | Độ thay đổi theo thời gian, giữ ý nghĩa dấu âm |
| Throughput đang tăng nhanh thế nào? | Chuỗi đã là request/s | Derivative nếu thật sự cần đơn vị request/s² |
| Tỷ lệ lỗi toàn cửa sổ? | Hai metric đếm cùng phạm vi | Tổng lỗi / tổng request, xét đường đánh giá monitor |
| Có bao nhiêu request từ gauge gửi sai? | Trạng thái không chứa đủ sự kiện | Sửa nguồn đo; suffix không khôi phục lịch sử |

Trong mọi trường hợp, bắt đầu bằng một nguồn có thể đối chiếu, khoảng thời gian tuyệt đối và một khối lượng sự kiện độc lập đã biết. Chỉ sau khi kiểm chứng mới mở rộng scope theo service hoặc region.

## 15. Bài thực hành

Chuẩn bị metric lab với hợp đồng rõ ràng. Không thay đổi type hoặc monitor sản phẩm chỉ để thực hành.

1. Phát tải đều tương ứng 20 sự kiện mỗi 10 giây trong vài phút.
2. Ghi loại metric, phương thức gửi và metadata interval.
3. So sánh `as_count()` với `as_rate()` bằng các bucket một phút đầy đủ.
4. Đổi sang bucket dài hơn, giải thích phần nào phải đổi và phần nào nên ổn định.
5. Quan sát riêng một counter tích lũy của một instance; tạo restart trong lab và tìm điểm reset.
6. So sánh chuỗi tích lũy, chênh lệch và đạo hàm; kiểm tra đơn vị của từng đường.
7. Dùng bảng hai bucket ở mục monitor để tự tính tỷ lệ toàn cửa sổ và trung bình tỷ lệ.
8. Ghi rõ dữ liệu thiếu, bucket chưa đầy hoặc thay đổi tag có ảnh hưởng thế nào.

Báo cáo thử nghiệm nên gồm: tên metric, loại trong ứng dụng, nguồn gửi, interval, scope, time range, rollup, hàm áp dụng, đơn vị đầu vào và đơn vị kết quả. Nếu kết quả chỉ đúng sau một phép nhân cố định chưa giải thích được, tiếp tục tìm nguyên nhân thay vì coi là hoàn tất.

## 16. Câu hỏi tự kiểm tra

- Vì sao `as_rate()` không tương đương lấy derivative của một RATE?
- Đâu là khác biệt giữa 120 request mỗi bucket một phút và 2 request/s?
- Tại sao metric gửi bằng DogStatsD count có thể có loại RATE?
- Một giá trị raw counter 1.000 có nên gửi như 1.000 sự kiện mới sau mỗi lần lấy mẫu không?
- Khi derivative xuất hiện âm lớn ở lúc restart, cần điều tra gì?
- Đạo hàm của hàng đợi âm và đạo hàm counter tích lũy âm có thể mang ý nghĩa khác nhau ra sao?
- Vì sao không được chia RATE cho interval thêm một lần theo thói quen?
- Vì sao tổng lỗi chia tổng request khác trung bình các tỷ lệ lỗi?
- Những metadata nào cần xem khi biểu đồ lệch một hệ số gần chu kỳ thu thập?
- Tại sao thêm `as_count()` lên gauge không tạo ra một bộ đếm sự kiện?

Cách chọn đúng bắt đầu từ ngữ nghĩa giá trị nguồn và đơn vị. Sau đó mới chọn modifier, phép tính theo thời gian và cách đánh giá cửa sổ phù hợp với câu hỏi vận hành.