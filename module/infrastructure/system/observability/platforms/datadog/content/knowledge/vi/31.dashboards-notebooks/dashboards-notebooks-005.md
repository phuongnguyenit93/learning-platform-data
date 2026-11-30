# Công thức, đơn vị, trục và ngưỡng hiển thị

Một dashboard Datadog có thể hiện đúng dữ liệu nhưng vẫn dẫn người xem tới kết luận sai nếu công thức, đơn vị, trục hoặc ngưỡng màu không khớp. Một giá trị duration hiển thị `500 ms` có thể vẫn được so ngưỡng bằng nanoseconds; một đường tăng mạnh có thể do trục bị thu hẹp; một tỷ lệ xanh có thể đang lấy trung bình những tập request có kích thước rất khác nhau.

Bài học thuộc chương **Dashboard và Notebook**, hướng dẫn kết nối query với cách trình bày để các chỉ số hạ tầng và ứng dụng có thể được diễn giải rõ ràng. Metric, số liệu, ngưỡng và tình huống `lab.*` trong bài đều tự dựng. Chúng phục vụ học cấu hình; bài viết không tạo dashboard, sửa metadata toàn tổ chức, thay monitor hoặc gửi dữ liệu vào Datadog.

## 1. Đi từ câu hỏi đến giá trị đang được hiển thị

Xác định một widget bằng cả phép tính và cách đọc nó. Câu “latency dưới 500” chưa đủ nếu chưa biết latency nào, đơn vị gì, tổng hợp ra sao và trong khoảng nào.

```mermaid
flowchart TD
    A[Nguồn dữ liệu và ý nghĩa phép đo] --> B[Filter và grouping]
    B --> C[Tổng hợp theo thời gian và đối tượng]
    C --> D[Công thức trên kết quả query]
    D --> E[Giá trị số của kết quả]
    E --> F[Định dạng đơn vị và độ chính xác]
    E --> G[Trục, vùng nhìn và marker]
    E --> H[Rule ngưỡng hiển thị]
    F --> I[Người vận hành diễn giải]
    G --> I
    H --> I
```

Sơ đồ là mô hình tư duy, không khẳng định mọi widget và data source thực thi các bước theo đúng một pipeline kỹ thuật. Điểm cần giữ là phép tính, định dạng và rule phải cùng mô tả một đại lượng.

Trước khi chỉnh giao diện, trả lời:

| Quyết định | Ví dụ câu trả lời rõ |
|---|---|
| Đang đo gì? | Duration của thao tác cuối tại một worker lab |
| Tập dữ liệu nào? | `env:lab`, `service:checkout`, `host:worker-a` |
| Tổng hợp thế nào? | Query giữ một host; query value dùng `last` trong 30 phút |
| Kết quả số dùng đơn vị nào? | Nanoseconds nếu chưa có phép đổi số |
| Người xem đọc đơn vị nào? | Milliseconds qua formatter phù hợp |
| Ngưỡng có ý nghĩa gì? | Mốc tham khảo lab 300 ms và 500 ms |
| Đã kiểm tra điều gì? | Giá trị giả ở dưới, bằng và trên mốc |

Các bước cấu hình query và arithmetic trong graph editor được mô tả tại [Querying](https://docs.datadoghq.com/dashboards/querying/). Sau khi thêm formula hoặc đổi reducer, đọc lại câu mô tả widget; một alias cũ có thể không còn đúng.

## 2. Data contract lab giúp kiểm tra đơn vị bằng tính tay

Giả sử có các metric sau:

| Metric tự dựng | Kiểu và đơn vị giả định | Ý nghĩa |
|---|---|---|
| `lab.checkout.requests` | COUNT | Request hoàn tất trong từng khoảng gửi |
| `lab.checkout.errors` | COUNT | Request lỗi trong tập request tương ứng |
| `lab.worker.last_duration_ns` | GAUGE, nanoseconds | Duration của thao tác cuối mà một worker báo |
| `lab.worker.memory.used_bytes` | GAUGE, bytes | Bộ nhớ sử dụng tại worker |
| `lab.worker.memory.capacity_bytes` | GAUGE, bytes | Giới hạn bộ nhớ cùng worker |
| `lab.worker.cpu_pct` | GAUGE, 0–100 percent | CPU phần trăm của worker |

Các metric có `env`, `service`, `host` và các tag cần thiết đã được thiết kế. Không mặc định hai metric có cùng tên tag nghĩa là chúng đo cùng tập đối tượng; phải xác định scope thực tế của từng metric.

COUNT trong bài là lượng phát sinh theo khoảng, không phải bộ đếm tích lũy từ lúc process khởi động. Gauge duration là giá trị của thao tác cuối được báo, không phải phân bố mọi request và không dùng để suy ra p95.

Một mẫu duration giả:

```text
250000000 ns = 250 ms = 0,25 s
500000000 ns = 500 ms = 0,50 s
750000000 ns = 750 ms = 0,75 s
```

Các biểu thức trong ô formula dùng cú pháp số của editor, chẳng hạn `a / 1000000`, không dùng dấu phân nhóm số theo thói quen trình bày tiếng Việt. Những mẫu số biết trước này giúp phát hiện lỗi một nghìn lần hoặc một triệu lần trước khi người trực dựa vào widget.

## 3. Viết formula từ query có ý nghĩa rõ

Trong graph editor, query được đặt ký hiệu như `a`, `b`. Có thể thêm arithmetic với `+`, `-`, `*`, `/`; `minimum()` và `maximum()` so hai query theo từng điểm. Tài liệu hiện hành dùng hai tên hàm này cho arithmetic comparison, phân biệt với aggregation `min`/`max`. Xem [Advanced graphing](https://docs.datadoghq.com/dashboards/querying/#advanced-graphing).

Ví dụ cho một worker:

```text
a = avg:lab.worker.memory.used_bytes{env:lab,service:checkout,host:worker-a}
b = avg:lab.worker.memory.capacity_bytes{env:lab,service:checkout,host:worker-a}

Formula: 100 * a / b
```

`a =` và `b =` là ký hiệu giải thích cách cấu hình hai query, không phải nội dung cần dán nguyên vào một ô metric query. Nhập từng query rồi nhập formula vào nơi dành cho formula.

Nếu `a = 800000000` và `b = 1000000000`, kết quả số là `80`. Đại lượng này được thiết kế để đọc là 80%, với formatter không nhân thêm 100. Nếu dùng `a / b`, kết quả số là `0.8`; lúc đó cần một quy ước định dạng và ngưỡng phù hợp với fraction.

Có thể ẩn các query nền khỏi hình để chỉ hiện kết quả formula; query ẩn vẫn tham gia phép tính. Không xóa query đang được formula tham chiếu chỉ vì không muốn thấy đường của nó. Tài liệu cũng nêu formula không được gán chữ như query để tiếp tục tham chiếu arithmetic giữa các formula; viết biểu thức dựa trên các query cần dùng.

Ví dụ muốn tăng kết quả memory percent thêm một mốc giả 5 điểm phần trăm:

```text
100 * a / b + 5
```

Không giả định một formula đặt alias `Memory percent` sẽ trở thành tên biến có thể dùng ở formula khác. Alias giúp người đọc; nó không thay thế cú pháp query của editor.

Đặt dấu ngoặc để biểu thức thể hiện chủ đích:

```text
100 * (a - b) / b
```

Đây là mức thay đổi tương đối so với `b`, khác với `100 * a - b / b`. Không dùng một biểu thức ngắn chỉ vì nó chạy được; cần đọc được phép tính bằng lời.

## 4. Kiểm tra thứ nguyên trước khi đặt đơn vị

Thứ nguyên cho biết phép toán đang kết hợp đại lượng nào. Nó giúp phát hiện những công thức tạo ra số có vẻ hợp lý nhưng không có ý nghĩa vận hành.

| Biểu thức | Ý nghĩa có thể có khi input đúng | Điều phải xác nhận |
|---|---|---|
| `used_bytes / capacity_bytes` | Fraction bộ nhớ đã dùng | Cùng đối tượng, thời gian, đơn vị và mẫu số dương |
| `errors / requests` | Tỷ lệ request lỗi | Errors thuộc tập requests được đếm |
| `bytes / seconds` | Lượng byte trên một giây | Tử số là lượng byte của đúng khoảng thời gian |
| `current - baseline` | Chênh lệch tuyệt đối | Hai phía cùng đơn vị và phạm vi so sánh |
| `100 * (current - baseline) / baseline` | Phần trăm thay đổi tương đối | Baseline có ý nghĩa và khác 0 |

Cộng CPU percent với request/giây không tạo ra một “điểm sức khỏe” có thể tự diễn giải. Nếu tổ chức cần một chỉ số tổng hợp, phải định nghĩa rõ chuẩn hóa, trọng số và ý nghĩa; một công thức tùy ý trên dashboard không tự có những thuộc tính đó.

Byte và bit đều mô tả dữ liệu nhưng khác nhau tám lần. Duration và Unix timestamp đều có thể biểu diễn bằng seconds nhưng là hai đại lượng khác nhau: thời điểm xảy ra sự kiện không phải thời lượng của sự kiện. Chỉ đổi nhãn không làm chúng tương đương.

Đối với CPU, một hệ thống có thể báo fraction 0–1, percent 0–100 hoặc đại lượng sử dụng theo core. Kiểm tra data contract thực của metric trước khi áp trục 0–100 hay mốc 80. Tên có chữ `cpu` không đủ xác định thang giá trị.

## 5. Phạm vi và thứ tự tổng hợp quyết định tỷ lệ

Hai query có thể cùng đơn vị nhưng khác scope. Chia errors của production cho requests của mọi môi trường là một tỷ lệ sai mục đích dù cả hai query đều trả dữ liệu.

Một ví dụ request lỗi theo hai khoảng tự dựng:

| Khoảng | Request | Errors | Tỷ lệ lỗi |
|---|---:|---:|---:|
| A | 1.000 | 10 | 1% |
| B | 10 | 5 | 50% |

Average của hai tỷ lệ là 25,5%. Tỷ lệ lỗi của tổng request trong cả hai khoảng là:

```text
100 * (10 + 5) / (1000 + 10) ≈ 1,485%
```

Nếu câu hỏi là tỷ lệ lỗi toàn cửa sổ, cần tổng errors chia tổng requests. Nếu câu hỏi là diễn biến tỷ lệ từng khoảng, giữ chuỗi tỷ lệ theo khoảng và ghi rõ cách tổng hợp. Đổi widget hoặc alias không làm hai phép tính trở nên bằng nhau.

Với metric COUNT, có thể cần biểu diễn count hoặc rate tùy mục đích. Datadog có `as_count()` và `as_rate()` với tác động đến tổng hợp theo thời gian; xem [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/). Không cộng một chuỗi request/giây rồi gọi kết quả là tổng request mà bỏ qua độ dài khoảng.

Khi group theo host hoặc region, giữ tập nhóm của tử số và mẫu số tương thích. Đừng suy rằng một formula tự hiểu phải ghép service ở tử số với host nào ở mẫu số. Kiểm tra các group thực trả về và kết quả trên trường hợp biết trước.

Với query value, reducer cả timeframe là một lựa chọn thêm. `avg`, `max`, `sum` và `last` trên chuỗi formula trả lời những câu hỏi khác nhau; ghi reducer trong mô tả nếu người đọc có thể hiểu nhầm nó thành tỷ lệ tổng kỳ.

## 6. Mẫu số 0, thiếu dữ liệu và làm tròn cần quyết định riêng

Một phép chia phải phân biệt ít nhất ba trường hợp:

| Input | Ý nghĩa có thể có | Cách trình bày cần cân nhắc |
|---|---|---|
| Errors = 0, requests > 0 | Có request được đếm và chưa có request lỗi trong tập đó | Tỷ lệ 0% có cơ sở từ dữ liệu |
| Errors = 0, requests = 0 | Chưa có traffic trong khoảng | Không tự diễn giải là mọi request thành công |
| Một query không có điểm | Thiếu telemetry, filter không khớp hoặc dữ liệu chưa đến | Ghi nhận chưa có dữ liệu phù hợp |

Không chèn một giá trị 0 hoặc mẫu số 1 chỉ để graph liên tục mà chưa chấp nhận ý nghĩa mới. Ví dụ chia errors cho một mẫu số đã bị ép tối thiểu thành 1 sẽ thay đổi phép tính tại các điểm mẫu số nhỏ; đó không phải cách sửa dữ liệu thiếu mang tính trung lập.

Lựa chọn xử lý missing/zero còn tùy nguồn và hàm được editor hỗ trợ. Kiểm tra hành vi thực trong lab thay vì giả định mọi trường hợp đều tự hiện `0`, `N/A` hay một loại lỗi giống nhau.

Độ chính xác hiển thị cũng tạo khác biệt. Một giá trị 0,049% nếu làm tròn một chữ số sau dấu phẩy có thể đọc thành 0,0%. Nó vẫn khác 0. Chọn precision theo mức cần phân biệt và dùng tooltip/giá trị chi tiết khi kiểm tra sát mốc.

Công thức nên giữ precision cần thiết cho tính toán; việc làm tròn chỉ để đọc dễ nên nằm ở phần định dạng nếu widget hỗ trợ. Không làm tròn sớm rồi dùng kết quả đó để kết luận một ngưỡng kỹ thuật đã đạt.

## 7. Phân biệt đơn vị gốc, kết quả formula và đơn vị hiển thị

Có ba lớp cần ghi riêng:

1. **Đơn vị của dữ liệu gốc:** một số `250000000` đo nanoseconds, bytes hay count?
2. **Đơn vị của kết quả formula:** nếu chia nanoseconds cho một triệu để đổi sang milliseconds, kết quả số mới là `250` ms.
3. **Định dạng để người xem đọc:** formatter có thể hiển thị một lượng thời gian bằng ms hoặc s tùy cấu hình mà không sửa các mẫu nguồn.

Datadog tự chọn dạng hiển thị đọc được khi biết đơn vị metric; khi không có đơn vị, một số lớn có thể được viết theo k/M/G. Vì vậy `3G` không tự chứng minh đại lượng đó là 3 gigabytes. Xem [Metrics Units](https://docs.datadoghq.com/metrics/units/).

Trong ví dụ duration lab, cùng một lượng thời gian có thể được trình bày theo hai thiết kế:

| Thiết kế | Giá trị số trước định dạng | Đơn vị của kết quả | Người xem đọc |
|---|---:|---|---|
| Giữ query gốc và cấu hình formatter đúng | 250000000 | ns | 250 ms |
| Formula đổi số rồi cấu hình đơn vị kết quả đúng | 250 | ms | 250 ms |

Hai thiết kế có thể cùng hiển thị `250 ms`, nhưng giá trị số để cấu hình rule tương ứng không mặc định giống nhau. Ghi lại lựa chọn để người chỉnh widget sau không thêm một phép chia lần nữa.

Đổi alias thành `Duration (ms)` chỉ đổi cách gọi. Nó không chứng minh đã đổi nanoseconds thành milliseconds. Ngược lại, đã chia số sang ms mà vẫn cấu hình kết quả là ns sẽ khiến formatter đọc một lượng thời gian khác.

## 8. Unit override: chọn nhãn và scale theo kết quả thực

Unit override cho phép tùy chỉnh đơn vị của widget và chọn fixed scale thay vì autoscale. Custom unit giúp đặt ngữ cảnh cho số không có đơn vị chuẩn; custom unit không có autoscaling theo một unit family được nhận diện. Xem [Customize your visualizations with unit override](https://docs.datadoghq.com/dashboards/guide/unit-override/).

Với bảng duration, autoscale có thể tạo những ô đọc là ms, s hoặc min. Điều này hữu ích khi giá trị trải nhiều bậc độ lớn. Nếu mục tiêu là so nhanh các con số trong cùng một cột, fixed scale như milliseconds có thể thuận tiện hơn, miễn các giá trị vẫn đọc được.

Ví dụ tự dựng:

| Lượng thời gian | Cách đọc tự động có thể được chọn | Nếu thống nhất scale ms |
|---|---|---:|
| 0,25 s | 250 ms | 250 ms |
| 1,5 s | 1,5 s | 1500 ms |
| 90 s | Một dạng phút/giây phù hợp | 90000 ms |

Bảng minh họa lý do chọn scale, không cam kết chuỗi formatter chính xác của mọi widget. Kiểm tra preview của widget đang cấu hình.

Nếu kết quả là count nghiệp vụ, custom unit như `đơn hàng` hoặc `lần thử` có thể rõ hơn một con số vô danh. Nhưng chỉ gắn nhãn khi query thực đếm đối tượng đó. Một log event có chữ “order” không tự tương đương một đơn hàng, vì một đơn hàng có thể tạo nhiều log.

Phân biệt phạm vi sửa:

- Chỉnh unit override của một widget phục vụ cách trình bày của widget đó.
- Chỉnh metadata đơn vị của metric có thể ảnh hưởng cách nhiều nơi diễn giải cùng metric.
- Chỉnh pipeline/code phát metric thay đổi cách dữ liệu được gửi hoặc ý nghĩa đo lường.

Đối với bài lab này, ưu tiên cấu hình cục bộ cần thiết để hiểu widget. Nếu metadata nguồn thực sai, ghi nhận nguyên nhân và người sở hữu; không sửa toàn tổ chức chỉ để một ô nhìn thuận mắt.

## 9. Percent, fraction và hệ số chuyển đổi phải nhất quán

Một tỷ lệ có thể được lưu dưới dạng fraction hoặc phần trăm. Cả hai hợp lệ nếu thống nhất formula, formatter và ngưỡng.

Ví dụ errors = 2, requests = 100:

```text
Fraction:  2 / 100       = 0.02
Percent:   100 * 2 / 100 = 2
```

Nếu muốn đọc 2%, chọn một cách định dạng phù hợp với dạng số đã tạo. Không nhân 100 trong formula rồi lại dùng cấu hình làm tăng scale thêm 100 lần mà không kiểm tra. Cũng không đổi label của `0.02` thành `%` rồi mặc định người xem đang thấy 2%.

Dùng fixture 1/100, 50/100 và 100/100 để xác nhận lần lượt lượng mong đợi là 1%, 50% và 100%. Ghi cả kết quả số trước định dạng, vì một ký hiệu `%` trên màn hình không đủ giải thích phép tính.

Nếu target là phần trăm thay đổi, phân biệt với điểm phần trăm:

```text
Tỷ lệ lỗi từ 2% lên 3%:
  Chênh lệch tuyệt đối: +1 điểm phần trăm
  Thay đổi tương đối:  (3 - 2) / 2 * 100 = +50%
```

Đặt tên **Tăng 1 điểm phần trăm** khác với **Tăng 50% so với baseline**. Không dùng nhãn “tăng 1%” cho cả hai vì người đọc có thể hiểu khác nhau.

Một bảng quy đổi cơ bản giúp đối chiếu các formula:

| Đổi lượng | Phép đổi số nếu thực hiện bằng arithmetic |
|---|---|
| ns sang ms | Chia 1000000 |
| ms sang s | Chia 1000 |
| bytes sang bits | Nhân 8 |
| bytes sang MiB | Chia 1048576 |
| fraction sang số percent | Nhân 100 |

MB theo hệ thập phân và MiB theo hệ nhị phân không cùng hệ số. Chọn ký hiệu đúng với hệ số đã dùng; không chia 1048576 rồi đặt đơn vị MB nếu chủ đích là MiB.

Đối với count/rate, một suffix không làm phép tích phân theo thời gian. Số request/giây phải được xử lý với interval phù hợp nếu muốn tính lượng request; thêm chữ `request` thay cho `request/s` không thực hiện phép tính đó.

## 10. Trục tuyến tính, mốc 0 và vùng nhìn

Timeseries Datadog có thể chỉnh min/max, scale và tùy chọn include zero. Xem [Timeseries Widget — Y-axis controls](https://docs.datadoghq.com/dashboards/widgets/timeseries/#y-axis-controls).

Trên trục tuyến tính, khoảng cách bằng nhau biểu diễn chênh lệch giá trị bằng nhau. Chọn vùng nhìn phải phù hợp câu hỏi chứ không chỉ nhằm làm đường dữ liệu trông rõ.

Ví dụ CPU lab tăng từ 70% lên 75%:

| Vùng trục | Điều người xem dễ cảm nhận |
|---|---|
| 0–100 | Thấy mức thay đổi trong toàn thang percent |
| 69–76 | Thấy dao động nhỏ rõ hơn nhưng đường có thể trông tăng rất mạnh |

Không có vùng nào tự động đúng cho mọi mục đích. Vùng hẹp hữu ích để phân tích biến động nhỏ nếu nhãn trục rõ; vùng 0–100 hữu ích để đọc mức sử dụng trong thang lab. Khi so hai panel, tránh dùng vùng khác nhau mà không cho người xem biết.

Đối với bar thể hiện độ lớn, mốc gốc thường cần được giữ để chiều dài thanh có ý nghĩa trực quan. Nếu cắt đáy, phải cân nhắc liệu người đọc có tưởng tỷ lệ chiều cao chính là tỷ lệ giá trị hay không.

Một max trục cố định có thể làm phần dữ liệu vượt vùng nhìn bị che khỏi graph. Nó không biến số đo lớn thành số nhỏ, không xóa mẫu và không sửa formula. Nếu đặt vùng 0–100 cho một metric thực không phải percent 0–100, những giá trị ngoài vùng có thể mang thông tin quan trọng.

Một mốc lab 500 ms cần nằm trong vùng nhìn có thể đọc được nếu nó là điểm tham chiếu chính. Không đặt marker ngoài vùng rồi kỳ vọng người trực thấy nó.

## 11. Hai trục Y giúp so thời gian nhưng dễ tạo ấn tượng tương quan

Datadog hỗ trợ gán các graph request sang trục Y bên trái hoặc bên phải. Điều này giúp hiển thị các đại lượng khác scale trong một timeline; xem [Dual y-axis](https://docs.datadoghq.com/dashboards/widgets/timeseries/#dual-y-axis).

Ví dụ đặt request/giây ở bên trái, duration ở bên phải. Hai đường có thể cùng tăng, nhưng độ dốc và vị trí giao nhau còn phụ thuộc cách chọn vùng cho từng trục. Thay max trục bên phải có thể làm chúng trông gần nhau hoặc xa nhau mà không thay dữ liệu.

Nếu dùng hai trục:

1. Đặt đơn vị và alias đủ rõ để gắn từng đường với đúng bên.
2. Ghi nhận các fixed bounds hoặc scale khác mặc định.
3. Diễn giải thời điểm và pattern; không suy ra tỷ lệ số từ chiều cao hai đường.
4. Dùng panel riêng khi việc so hai thang trên một hình làm người đọc phải đoán.

Một marker duration cần được diễn giải theo trục duration mà người xem đang dùng. Không xem một đường ngang là ngưỡng chung cho cả request/giây và milliseconds. Kiểm tra tùy chọn marker của widget để biết nó gắn với hệ tọa độ nào; nếu không thể biểu đạt rõ, tách các graph.

Tương quan thời gian là manh mối điều tra. Traffic và latency cùng tăng chưa đủ chứng minh traffic là nguyên nhân; cần xem dependency, version, resource và phạm vi request phù hợp.

## 12. Trục logarithmic thay đổi cách đọc khoảng cách

Khi duration trải từ vài ms tới nhiều giây, log scale có thể giúp thấy nhiều bậc độ lớn trong cùng hình. Trên một trục log phù hợp, các khoảng có cùng tỷ số có thể có khoảng cách bằng nhau; khác với trục tuyến tính vốn giữ chênh lệch tuyệt đối.

Ví dụ dãy dương tự dựng:

```text
10 ms → 100 ms → 1000 ms
```

Mỗi bước gấp 10 lần, không phải tăng thêm cùng một lượng milliseconds. Khi đổi scale, ghi rõ để người đọc không so độ dốc như trước.

Dùng log chỉ sau khi xem miền giá trị. Không mặc định nó xử lý được mốc 0 hoặc dữ liệu trộn hai dấu. Tài liệu Datadog nêu hạn chế về dấu của giá trị và graph rỗng trong những trường hợp không phù hợp; xem [Y-axis controls](https://docs.datadoghq.com/dashboards/widgets/timeseries/#y-axis-controls). Lab duration ở đây dùng các giá trị dương.

Không cộng thêm một hằng số tùy ý để ép mọi điểm lên dương chỉ nhằm vẽ được log mà vẫn giữ tên metric cũ. Phép cộng đó thay đổi lượng đang biểu diễn, nhất là gần 0.

Tương tự, chỉnh trục hoặc giới hạn vùng chỉ thay cách nhìn; nó không thay phép tổng hợp thời gian. Khi zoom từ một giờ ra một tuần, rollup có thể khác và đỉnh ngắn có thể khó thấy hơn. Muốn giải thích một thay đổi trên graph, kiểm tra đồng thời timeframe, interval và scale.

## 13. Ngưỡng màu phải theo giá trị trước định dạng

Query value có visual formatting rules. Datadog nêu rõ rule dựa trên giá trị thô: nếu metric có base unit nanoseconds nhưng widget autoformat thành seconds, ngưỡng rule vẫn dùng nanoseconds. Xem [Query Value — Visual formatting rules](https://docs.datadoghq.com/dashboards/widgets/query_value/#visual-formatting-rules).

Giả sử muốn một rule lab làm nổi bật từ 500 ms trở lên:

| Thiết kế query/formula | Giá trị số tương đương 500 ms | Mốc so sánh phù hợp với kết quả đó |
|---|---:|---:|
| Giữ kết quả ns, chỉ format để đọc ms | 500000000 | 500000000 |
| Formula chia ns cho 1000000, kết quả là ms | 500 | 500 |
| Formula chia ns cho 1000000000, kết quả là s | 0.5 | 0.5 |

Nếu đã đổi số bằng formula, xác nhận rule đang áp dụng đúng query hoặc kết quả formula cần xét. “Giá trị thô” trong ngữ cảnh này là lượng số rule đang nhận trước khi định dạng để đọc, không phải yêu cầu luôn quay về đơn vị của metric đầu vào bất kể formula đã làm gì.

Đừng suy mốc từ chuỗi đã autoformat trên màn hình. Lưu cả đơn vị kết quả, phép đổi và giá trị rule trong mô tả bàn giao.

Ví dụ fragment JSON cho **một rule đỏ** khi kết quả đang giữ nanoseconds:

```json
{
  "conditional_formats": [
    {
      "comparator": ">=",
      "value": 500000000,
      "palette": "white_on_red"
    }
  ]
}
```

Đây là fragment minh họa conditional formatting theo schema của widget, không phải một định nghĩa dashboard đầy đủ. Đặt nó tại phần phù hợp của query/request hoặc formula mà editor đang cấu hình. Nếu dùng kết quả milliseconds, mốc ví dụ tương ứng là `500`; không chép nguyên mốc nanoseconds.

Ngưỡng 500 ms trong bài là mốc lab. Một ngưỡng production cần gắn với yêu cầu, dữ liệu lịch sử và hành động của nhóm phụ trách; màu đỏ không tự tạo cơ sở cho một mục tiêu vận hành.

## 14. Biên của rule cần được viết rõ

Với một kế hoạch màu lab, có thể định nghĩa:

```text
Dưới 300 ms:       vùng tham khảo thấp
Từ 300 đến <500:   vùng cần chú ý
Từ 500 ms trở lên: vùng cần điều tra
Không có dữ liệu:  trạng thái thiếu dữ liệu, không gán là tốt
```

Kế hoạch này có các khoảng không chồng lặp và chỉ định rõ điểm đúng bằng mốc. Cách biểu đạt bằng các tùy chọn rule cụ thể còn tùy widget/editor. Nếu phải dùng các rule một phía có thể cùng khớp, kiểm tra hành vi áp dụng/thứ tự bằng fixture; không giả định mọi widget có cùng độ ưu tiên màu.

Bộ số cần đối chiếu cho kết quả milliseconds:

| Giá trị giả | Vùng kỳ vọng |
|---:|---|
| 299.9 | Dưới mốc chú ý |
| 300 | Chú ý |
| 499.9 | Chú ý |
| 500 | Điều tra |
| 500.1 | Điều tra |

Nếu rule dùng `>` thay cho `>=`, trường hợp đúng 500 sẽ khác. Chọn có chủ đích và kiểm tra bằng giá trị số thực, không chỉ bằng chuỗi đã làm tròn.

Một giá trị 499,96 ms có thể được hiển thị là 500,0 ms tùy precision nhưng vẫn nhỏ hơn 500. Khi màu và chữ nhìn có vẻ mâu thuẫn gần mốc, xem giá trị chi tiết trước khi đổi rule. Giảm precision làm biểu diễn ngắn hơn, không làm miền giá trị mất liên tục.

Ngưỡng cũng có chiều: tăng latency thường là điều cần chú ý; giảm dung lượng trống lại có thể đáng lo hơn. Đặt màu theo ý nghĩa của đại lượng thay vì áp dụng “cao là đỏ” cho mọi cột.

## 15. Marker, vùng trục và rule màu là ba quyết định riêng

Một marker ngang giúp người xem so đường dữ liệu với mốc tham chiếu. Timeseries có hỗ trợ marker và các định dạng đường tương ứng; xem [Timeseries Widget](https://docs.datadoghq.com/dashboards/widgets/timeseries/).

Đối với lab duration, có thể cần cả ba:

| Thành phần | Mục đích | Ví dụ thiết kế khi kết quả số là ms |
|---|---|---|
| Trục Y | Xác định vùng và cách đọc độ lớn | Tuyến tính, vùng đủ thấy giá trị và mốc cần so |
| Marker | Cho thấy mốc tham chiếu trên timeline | 500 ms, label “Mốc tham khảo lab” |
| Conditional format | Làm nổi bật giá trị của widget phù hợp | Rule cho kết quả từ 500 ms trở lên |

Một marker không tự cắt dữ liệu trên nó. Một max trục không tự giới hạn giá trị nguồn. Một rule đỏ không tự đưa đường dữ liệu sang một trục khác. Đọc riêng từng cấu hình giúp tránh xem chúng như cùng một “threshold”.

Nếu query giữ ns nhưng formatter đọc ms, kiểm tra tọa độ số của marker và bounds trong editor thay vì dán mốc `500` chỉ vì label có ms. Nếu dùng formula ra ms, kiểm tra lại các mốc đã được thiết kế theo đơn vị cũ.

Với hai trục, mô tả mốc thuộc đại lượng nào. Nếu cách biểu diễn hiện có không làm điều đó rõ ràng, đặt duration và traffic ở hai widget. Một mốc kỹ thuật chỉ có ích nếu người đọc gắn nó với đúng dữ liệu.

## 16. Table cần format riêng cho từng cột

Trong một table, các cột có thể là count, duration và percent. Datadog hỗ trợ threshold/range/text formatting và trend thông tin theo cột; xem [Table Widget — Column formatting](https://docs.datadoghq.com/dashboards/widgets/table/#column-formatting).

Ví dụ kế hoạch cho bảng worker lab:

| Cột | Giá trị/kết quả | Định dạng cần ghi rõ | Chiều cần chú ý |
|---|---|---|---|
| Request count | Tổng count trong cửa sổ | Request, số chữ số phù hợp | Tùy mục đích traffic |
| Duration thao tác cuối | Ns hoặc ms theo thiết kế | Thời gian, fixed scale nếu cần so | Cao hơn mốc lab |
| Memory used | `100 * used / capacity` | Percent theo số 0–100 đã tính | Cao hơn mốc lab |
| Available bytes | Lượng byte còn trống được đo/tính đúng | Byte family | Thấp hơn mốc lab |

Không dùng một ngưỡng số 80 chung cho cả memory percent và available bytes. Đừng tô màu một cột count như trạng thái thành công nếu chưa có mục đích rõ: số request thấp có thể do ít người dùng, producer ngừng gửi hoặc filter đã thu hẹp.

Các query của table được thực hiện độc lập và ghép nhóm khớp để tạo hàng; vì vậy có thể có ô `N/A` do tập nhóm không trùng đủ. Đối chiếu grouping, filter và query limits trước khi thay ô thiếu bằng 0. Cách ghép này được mô tả trong [Table Widget — N/A values](https://docs.datadoghq.com/dashboards/widgets/table/#na-values).

Nếu dùng text formatting để thay số bằng một nhãn ngắn, bảo đảm người xem vẫn biết đại lượng, mốc và cách xem chi tiết. Nhãn “Ổn” trên một ô thiếu dữ liệu sẽ che mất thông tin quan trọng nếu quy tắc của nhóm chưa hề chấp nhận cách diễn giải đó.

## 17. Ngưỡng hiển thị và monitor có các phạm vi khác nhau

Một rule màu thuộc widget giúp đọc dữ liệu trong phạm vi widget. Metric monitor được cấu hình để đánh giá query theo cửa sổ và điều kiện riêng; tài liệu mô tả threshold monitor tại [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/).

Giả sử query value dùng `last` trong 30 phút và có màu đỏ từ 500 ms. Một monitor khác dùng average trong 5 phút với cùng con số mốc có thể có trạng thái khác mà không có mâu thuẫn. Hai phía không cùng phép đánh giá.

Khi đặt dashboard cạnh monitor, đối chiếu:

- Metric/query và formula thực được dùng.
- Filter môi trường, service, host và grouping.
- Đơn vị số của mốc, phép so sánh và chiều vượt ngưỡng.
- Timeframe/reducer của widget với evaluation window/aggregation của monitor.
- Cấu hình thiếu dữ liệu và các lựa chọn đánh giá liên quan của monitor.

Mục tiêu không phải ép mọi ô có cùng màu. Mục tiêu là giải thích được chúng đang đo hoặc đánh giá điều gì. Nếu muốn thể hiện trạng thái monitor, chọn cách hiển thị trạng thái đó phù hợp thay vì tự tái tạo bằng một màu của query khác rồi đặt tên như trạng thái thật.

Không coi việc đổi ngưỡng màu là đã thay chính sách cảnh báo. Việc thiết kế, thay đổi và kiểm chứng monitor cần phạm vi công việc riêng; bài học này chỉ giải thích ranh giới để người đọc không bỏ sót.

## 18. Ví dụ hoàn chỉnh: cùng duration, hai thiết kế nhất quán

Câu hỏi lab: **Duration của thao tác cuối được worker-a báo trong cửa sổ 30 phút là bao nhiêu, và có đạt mốc tham khảo 500 ms không?**

Query nền:

```text
avg:lab.worker.last_duration_ns{env:lab,service:checkout,host:worker-a}
```

Giả định chỉ có một series phù hợp cho worker này và query value dùng `last`. Nếu có nhiều nguồn cùng khớp, kiểm tra cách aggregate trước; không giả định filter đã bảo đảm chỉ còn một series.

**Thiết kế A — Giữ đơn vị ns.** Query value lấy kết quả query, cấu hình base unit ns và scale hiển thị phù hợp để đọc ms. Với mẫu `750000000`, người xem cần đọc đúng lượng tương đương 750 ms. Rule tham khảo `>= 500000000` gắn với kết quả số ns.

**Thiết kế B — Chuyển số bằng formula.** Gán query nền là `a`, formula là:

```text
a / 1000000
```

Kết quả số là `750`, được định nghĩa là ms. Cấu hình đơn vị kết quả/scale để đọc đúng 750 ms; rule tham khảo `>= 500` gắn với kết quả formula này. Ẩn query nền khỏi phần hiển thị nếu muốn chỉ thấy formula.

Hai thiết kế cần được thử với cùng lượng dữ liệu giả:

| Mẫu nguồn ns | Kết quả số A | Kết quả số B | Lượng thời gian đọc được |
|---:|---:|---:|---|
| 250000000 | 250000000 | 250 | 250 ms |
| 500000000 | 500000000 | 500 | 500 ms |
| 750000000 | 750000000 | 750 | 750 ms |

Với phép so `>=`, hai hàng cuối đạt mốc lab. Nếu hai widget có khác biệt, kiểm tra reducer/timeframe, số series, formula, unit attribution và rule target trước khi kết luận nguồn sai.

Không triển khai đồng thời hai cách chỉ để có hai ô cùng thông tin. Mục đích ví dụ là chọn một cách nhất quán và hiểu vì sao kết quả số trước định dạng có thể khác nhau dù lượng thời gian giống nhau.

## 19. Bài thực hành cấu hình bằng dữ liệu giả

Bài thực hành dành cho môi trường đã được cấp phép, không ghi nhận thao tác trên Datadog đã được chạy khi soạn tài liệu.

**Bước 1 — Mô tả đầu vào.** Chọn metric lab có unit/type rõ. Ghi filter, group key và tập đối tượng mà mỗi điểm đại diện. Nếu dùng dữ liệu nguồn khác như log/span, xác nhận đơn vị trường số ở nguồn đó.

**Bước 2 — Tính kết quả mong đợi.** Dùng ít nhất một mẫu duration và một cặp used/capacity biết trước. Ghi kết quả số, đơn vị kết quả và chuỗi lượng mà người xem cần đọc.

**Bước 3 — Chọn chiến lược đơn vị.** Với duration, chọn giữ ns và format hoặc formula đổi sang ms. Không vừa đổi số vừa cấu hình kết quả theo đơn vị nguồn cũ.

**Bước 4 — Cấu hình trục.** Trên timeseries phù hợp, thử tuyến tính với vùng có mốc 0 và vùng hẹp được ghi rõ. Nếu dùng log, chọn dữ liệu dương và giải thích tỷ số giữa các mốc. Không đổi công thức để ép graph có hình đẹp.

**Bước 5 — Cấu hình mốc hiển thị.** Đặt một rule hoặc marker theo đơn vị số đúng. Thử các giá trị dưới, bằng và trên mốc. Nếu dùng nhiều màu, kiểm tra miền khớp và hành vi tại các điểm biên.

**Bước 6 — Thử dữ liệu thiếu.** Quan sát khi filter không có điểm, query đến trễ hoặc mẫu số 0. Ghi kết quả thực thay vì mặc định nó giống số 0 hoặc trạng thái tốt.

**Bước 7 — Ghi giới hạn.** Nếu chưa kiểm tra được một nguồn, widget hoặc loại rule, nêu phần chưa thử. Kết quả đọc đúng của một metric không chứng minh tất cả unit khác trong dashboard đều đúng.

Ví dụ ghi nhận đủ cụ thể: “Trong lab, query giữ ns dùng rule 500000000 và formula ms dùng rule 500; ba mẫu giả biểu diễn cùng lượng thời gian và cùng kết quả so `>=`. Chưa kiểm tra dual axis hoặc dữ liệu từ logs.”

## 20. Mẫu bàn giao công thức và cấu hình hiển thị

```text
Câu hỏi vận hành / người đọc:
Nguồn dữ liệu và ý nghĩa phép đo:
Metric hoặc trường số:
Type và đơn vị đầu vào:
Filter / grouping:

Query a, b và các query nền:
Formula đầy đủ:
Đơn vị và miền giá trị của kết quả số:
Reducer / timeframe / rollup:
Cách xử lý thiếu dữ liệu và mẫu số 0:

Đơn vị hiển thị / fixed scale hoặc autoscale:
Precision / alias / title:
Trục trái-phải / min-max / include zero / scale:
Marker và đơn vị tọa độ của mốc:
Rule màu / query hoặc formula được áp dụng:
Phép so và biên của từng khoảng:

Fixture giả và kết quả mong đợi:
Kết quả đã thực hiện / phần chưa kiểm chứng:
Monitor liên quan nếu có và khác biệt phép đánh giá:
Người sở hữu cấu hình:
```

Công thức xác định lượng số; đơn vị giúp diễn giải lượng đó; trục quyết định cách thấy độ lớn; ngưỡng làm nổi bật miền cần chú ý. Khi bốn phần cùng dựa trên một data contract và ví dụ kiểm chứng rõ, dashboard và Notebook giúp nhóm vận hành đọc dữ liệu nhất quán và đi tiếp tới việc điều tra phù hợp.
