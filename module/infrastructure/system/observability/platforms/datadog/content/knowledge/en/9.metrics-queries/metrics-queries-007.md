# Xử lý interpolation, fill, default_zero và dữ liệu thưa

Một biểu đồ có đường liền không bảo đảm ứng dụng đã gửi metric đều đặn. Một khoảng trống cũng không tự có nghĩa giá trị bằng 0. Khi truy vấn dữ liệu thưa, cần xác định khoảng trống do thiết kế phát dữ liệu, do dữ liệu đến muộn hay do luồng thu thập bị gián đoạn trước khi chọn cách điền giá trị.

Bài này giải thích nội suy, các phương thức `fill`, `default_zero` và ảnh hưởng của chúng đến tổng hợp, công thức và monitor. Ví dụ dùng metric lab giả định; hãy đối chiếu với loại metric, tần suất gửi và hợp đồng dữ liệu thực tế của hệ thống.

## 1. Phân biệt giá trị 0, dữ liệu thiếu và nguồn không tồn tại

| Tình huống | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Nguồn gửi gauge bằng 0 | Tại thời điểm đo, giá trị được báo là 0 | Mọi thời điểm giữa các mẫu cũng bằng 0 |
| Không có điểm trong một bucket | Truy vấn không có mẫu phù hợp ở bucket đó | Đại lượng chắc chắn bằng 0 |
| Metric chỉ phát khi có sự kiện | Khoảng im lặng có thể là đặc tính thiết kế | Luồng thu thập vẫn khỏe nếu không có tín hiệu bổ sung |
| Không có nhóm phù hợp với bộ lọc | Không tìm thấy chuỗi tương ứng trong ngữ cảnh truy vấn | Nhóm đó tồn tại và đang có giá trị 0 |
| Dữ liệu xuất hiện muộn | Giá trị có thể chưa đến lúc đánh giá | Hệ thống đã không hoạt động trong khoảng đó |

Ví dụ, không có metric `checkout.errors` có thể vì không phát sinh lỗi. Nhưng không có `queue.depth` cũng có thể do worker đã dừng, Agent không gửi được hoặc tag service đã đổi.

Việc điền số 0 là một quyết định diễn giải. Nó cần dựa vào hợp đồng của metric: sự im lặng có thật sự đại diện cho không có hoạt động, hay chỉ đại diện cho việc chưa biết?

## 2. Dữ liệu thưa xuất hiện như thế nào?

Một chuỗi thưa có ít điểm hơn số bucket mà truy vấn đang sử dụng. Các nguyên nhân thường gặp gồm:

- Ứng dụng chỉ phát metric khi có sự kiện.
- Công việc chạy theo lịch, chẳng hạn một lần mỗi giờ.
- Nguồn gửi có chu kỳ dài hơn bucket hoặc cửa sổ đánh giá.
- Nguồn dữ liệu đến trễ hoặc được backfill.
- Collector lỗi, ứng dụng dừng hoặc mạng bị gián đoạn.
- Tag thay đổi tạo một chuỗi mới trong khi chuỗi cũ dừng gửi.
- Bộ lọc truy vấn chỉ giữ một số điểm hoặc nguồn trong giai đoạn xem.

Phân biệt dữ liệu **thưa theo thiết kế** với dữ liệu **thiếu bất thường**. Một batch job chạy mỗi đêm không cần phát điểm mỗi giây để chứng minh đã chạy đúng lịch. Một heartbeat được thiết kế phát mỗi phút mà mất liên tục nhiều phút cần được điều tra.

Khi điều tra, ghi lại tần suất kỳ vọng, timestamp nguồn, timestamp nhận nếu có và các lần thay đổi cấu hình. Chọn cửa sổ tuyệt đối giúp so sánh cùng một khoảng dữ liệu khi quay lại sau lúc backfill hoàn tất.

## 3. Interpolation dùng để căn chỉnh các chuỗi

Các nguồn thường gửi ở thời điểm khác nhau. Muốn cộng hoặc lấy trung bình nhiều nguồn trên cùng trục thời gian, hệ thống cần xử lý việc một nguồn có giá trị ở thời điểm này còn nguồn khác không có.

Nội suy tạo giá trị phục vụ tính toán từ những mẫu đã có theo một quy tắc. Nó không chứng minh ứng dụng đã đo hoặc gửi đúng giá trị được tạo ra. Datadog mô tả interpolation chủ yếu như cơ chế căn chỉnh các nguồn để tổng hợp. [Interpolation and the Fill Modifier](https://docs.datadoghq.com/metrics/guide/interpolation-the-fill-modifier-explained/).

Ví dụ hai worker cùng đo số phần tử đang chờ, nhưng gửi lệch thời điểm:

```text
Thời điểm       10:00   10:01   10:02
worker-a          10      —      30
worker-b          —      20      —
```

Dấu `—` có nghĩa không có mẫu trong bảng, không phải số 0.

Nếu cần một kết quả tổng ở 10:01, phải quyết định cách xử lý worker-a. Giữ dữ liệu thiếu, lấy mẫu trước, nội suy tuyến tính hay điền 0 sẽ tạo những diễn giải khác nhau.

Không có một phương thức đúng cho mọi đại lượng. Cách phù hợp với mức nhiệt độ biến đổi chậm có thể không phù hợp với một sự kiện lỗi chỉ xảy ra tức thời.

## 4. Đọc cú pháp fill

Cú pháp thông thường:

```text
<metric_query>.fill(<method>,<limit_seconds>)
```

Ví dụ tắt interpolation khi xem từng worker:

```text
avg:learning.worker.queue.depth{env:lab} by {worker}.fill(null)
```

Ví dụ giữ giá trị cuối trong khoảng cho phép:

```text
avg:learning.worker.queue.depth{env:lab} by {worker}.fill(last,120)
```

Các phương thức chính:

| Phương thức | Quy tắc | Giả định bạn đang áp dụng |
|---|---|---|
| `linear` | Nội suy tuyến tính giữa các điểm theo thời gian | Mức trung gian có thể ước lượng bằng đường thẳng |
| `last` | Sử dụng giá trị gần nhất trước đó trong giới hạn | Trạng thái trước còn có giá trị trong khoảng cho phép |
| `zero` | Dùng 0 cho khoảng thiếu phù hợp giới hạn | Khoảng thiếu có thể được diễn giải là 0 |
| `null` | Tắt interpolation | Giữ việc thiếu giá trị để nhận biết khoảng trống |

Tham số limit dùng đơn vị giây, không phải số điểm. Tài liệu hàm hiện hành nêu giá trị mặc định 300 giây và giới hạn tối đa 600 giây. Các ví dụ trong bài dùng giới hạn nhỏ, tường minh để dễ kiểm chứng. [Interpolation functions](https://docs.datadoghq.com/dashboards/functions/interpolation/).

Chọn limit từ độ tuổi tối đa mà một mẫu còn đáng tin. Không tăng limit chỉ để mọi đường luôn liền hoặc mọi phép chia luôn có kết quả.

## 5. So sánh bốn cách trên cùng dữ liệu

Giả sử một gauge có mẫu 10 ở phút 0 và mẫu 30 ở phút 2. Bucket phút 1 không có mẫu. Các bucket đã được căn chỉnh và khoảng thiếu nằm trong limit.

| Thời điểm | Mẫu nguồn | Linear | Last | Zero | Null |
|---|---:|---:|---:|---:|---|
| Phút 0 | 10 | 10 | 10 | 10 | 10 |
| Phút 1 | — | 20 | 10 | 0 | — |
| Phút 2 | 30 | 30 | 30 | 30 | 30 |

Bảng minh họa phép toán trong điều kiện lý tưởng. Hành vi ở đầu, cuối cửa sổ hoặc một khoảng thiếu dài còn phụ thuộc các điểm lân cận, limit và rollup thực tế.

Các truy vấn để đối chiếu:

```text
avg:learning.worker.queue.depth{env:lab,worker:worker-a}.fill(linear,180)
```

```text
avg:learning.worker.queue.depth{env:lab,worker:worker-a}.fill(last,180)
```

```text
avg:learning.worker.queue.depth{env:lab,worker:worker-a}.fill(zero,180)
```

```text
avg:learning.worker.queue.depth{env:lab,worker:worker-a}.fill(null)
```

Với trạng thái hàng đợi, điền last có thể làm người xem tiếp tục thấy backlog dù worker đã chết. Điền zero có thể khiến người xem tưởng hàng đợi đã được xử lý hết. Giữ null làm hiện rõ điều chưa biết. Quyết định cuối cùng phải dựa vào cách hàng đợi và nguồn metric hoạt động.

## 6. Đường thẳng trên biểu đồ không phải bằng chứng có mẫu

Một biểu đồ dạng line có thể nối hai điểm xa nhau bằng một đoạn thẳng. Đoạn nối là cách vẽ, không tự xác nhận có điểm thật ở mọi timestamp trên đoạn đó.

Ngay cả khi thêm `fill(null)`, một đường nối nhìn có vẻ liên tục vẫn có thể là kết quả hiển thị. Muốn biết điểm được báo thường xuyên đến đâu, đổi sang Bars hoặc cách hiển thị cho phép kiểm tra timestamp từng bucket, đồng thời xem tooltip và nguồn dữ liệu. Datadog khuyến nghị kiểu Bars để nhận ra dữ liệu thưa rõ hơn. [Monitoring Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitoring-sparse-metrics/).

Phân biệt ba lớp:

| Lớp | Câu hỏi |
|---|---|
| Mẫu nguồn | Ứng dụng hoặc collector thật sự phát gì, lúc nào? |
| Kết quả truy vấn | Rollup, interpolation và công thức tạo những bucket nào? |
| Hiển thị | Widget nối đường, vẽ cột hoặc giảm kết quả thành một số ra sao? |

Việc thay kiểu vẽ không sửa dữ liệu nguồn. Việc thêm hàm truy vấn cũng không làm collector gửi lại các mẫu bị mất.

## 7. default_zero khác fill(zero)

Ví dụ:

```text
default_zero(avg:learning.batch.failure.signal{env:lab})
```

`default_zero()` thêm giá trị mặc định cho các khoảng trống của kết quả. Nếu interpolation còn bật, phần nội suy có thể xuất hiện trước phần zero. Hàm được áp dụng sau tổng hợp theo thời gian và theo nguồn, trong khi fill điều chỉnh cách căn chỉnh chuỗi phục vụ truy vấn.

Vì vậy, `default_zero()` không luôn tương đương với `.fill(zero,120)`:

| Điểm so sánh | fill(zero,limit) | default_zero |
|---|---|---|
| Mục đích chính | Quy tắc interpolation có giới hạn | Giá trị mặc định cho khoảng trống của kết quả |
| Quan hệ với các nguồn | Có thể ảnh hưởng việc căn chỉnh trước khi gộp nguồn | Tác động sau time/space aggregation |
| Tác động của interpolation sẵn có | Đã chọn cách điền zero | Interpolation đang bật có thể vẫn được dùng |
| Điều cần kiểm tra | Khoảng thiếu có nằm trong limit không | Kết quả có khoảng trống nào và zero có đúng ý nghĩa không |

Một thử nghiệm hữu ích khi muốn loại phần nội suy để xem tác động của zero:

```text
default_zero(avg:learning.batch.failure.signal{env:lab}.fill(null))
```

Đây là một truy vấn thử có chủ đích. Không sao chép vào mọi metric vì nó làm biểu đồ trông gọn hơn.

`default_zero()` không phải cơ chế kiểm kê tất cả tài nguyên đáng lẽ phải tồn tại. Nếu cần theo dõi những worker chưa từng báo dữ liệu hoặc các nhóm hoàn toàn không được truy vấn nhận biết, phải có nguồn danh sách kỳ vọng hoặc tín hiệu giám sát phù hợp. Thử riêng scope không có nguồn trước khi hứa rằng mọi nhóm sẽ được tạo với giá trị 0.

## 8. Vì sao vị trí xử lý trước hay sau tổng hợp quan trọng?

Giả sử có hai worker, mỗi worker bình thường đều gửi gauge. Trong một bucket, worker-a báo 100, worker-b không báo. Chuỗi worker-b đã tồn tại trước và sau khoảng thiếu; đây là một gap ngắn có thể nằm trong limit.

| Nguồn | Giá trị tại bucket đang xét |
|---|---:|
| worker-a | 100 |
| worker-b | — |

Nếu tắt nội suy và lấy trung bình các giá trị có mặt, kết quả ở bucket đó là 100. Thêm zero **sau** khi đã có kết quả trung bình 100 không biến bucket này thành trống:

```text
default_zero(avg:learning.worker.queue.depth{env:lab}.fill(null))
```

Nếu zero được dùng để căn chỉnh worker-b trước khi lấy trung bình, phép tính lý tưởng là:

```text
(100 + 0) / 2 = 50
```

Một truy vấn thử cho cách điền trước khi gộp:

```text
avg:learning.worker.queue.depth{env:lab}.fill(zero,120)
```

Kết quả phụ thuộc điều kiện nhận biết chuỗi và gap trong limit; bảng nêu ý nghĩa toán học cần kiểm tra. Nó cho thấy “điền zero” chưa đủ để mô tả một truy vấn: cần biết zero được thêm vào những chuỗi nào và ở bước nào.

Nếu trung bình worker được dùng làm tín hiệu autoscaling, hai kết quả 100 và 50 có thể dẫn đến quyết định khác nhau. Phải xác định “worker-b không báo” có nên được coi là một worker hoạt động với hàng đợi bằng 0 hay không.

## 9. Thêm zero làm thay đổi các thống kê

Giả sử một cửa sổ có năm bucket và chỉ có hai giá trị:

```text
10, —, —, —, 30
```

Nếu chỉ xét hai giá trị có mặt, trung bình là:

```text
(10 + 30) / 2 = 20
```

Nếu quyết định ba bucket trống đều bằng 0:

```text
(10 + 0 + 0 + 0 + 30) / 5 = 8
```

Min cũng thay đổi từ 10 thành 0. Tổng các giá trị hữu hạn trong ví dụ vẫn là 40, nhưng điều đó không bảo đảm mọi công thức phía sau giữ nguyên ý nghĩa.

Với một tín hiệu “có sự kiện thì phát 1”, việc nội suy giữ 1 thêm nhiều bucket rồi lấy tổng có thể làm số hiển thị giống nhiều sự kiện hơn số thực tế. Một GAUGE dạng xung không tự trở thành counter bằng cách cộng các bucket.

Nếu mục tiêu thật sự là đếm sự kiện, chọn kiểu metric và cách gửi phù hợp từ nguồn. Dữ liệu thưa không phải lý do bỏ qua hợp đồng COUNT/RATE/GAUGE.

## 10. Loại metric ảnh hưởng đến cách xử lý gap

Một gauge thường mô tả trạng thái. COUNT và RATE thường liên quan lượng sự kiện trong khoảng hoặc tốc độ. Cách xử lý gap của chúng không nên được chọn theo cùng thói quen.

Với COUNT/RATE được truy vấn bằng `as_count()` hoặc `as_rate()`, việc căn chỉnh đã theo cách được các modifier quy định; thêm `default_zero()` không thay đổi cách căn chỉnh đó như với gauge. Không thêm hàm này một cách mặc định vào mọi truy vấn sự kiện. Tài liệu cũng khuyến cáo tránh dùng nó cho monitor tỷ lệ lỗi với truy vấn `as_count()`.

Một metric gauge có tên chứa `error` không nhất thiết có hợp đồng “không báo nghĩa là không lỗi”. Một gauge trạng thái lỗi có thể mất dữ liệu vì collector không đọc được trạng thái. Muốn chọn zero, cần biết chính xác trường hợp nào nguồn sẽ không phát.

Khi dùng COUNT/RATE trong monitor, không bật nội suy chỉ để làm dữ liệu nhìn đều. Hãy xem cả loại metric và các modifier đang có trong biểu thức cuối cùng. [Monitor Arithmetic and Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/).

## 11. Công thức với dữ liệu thưa cần kiểm tra cả hai vế

Giả sử hai chuỗi gauge:

| Bucket | A | B |
|---|---:|---:|
| 1 | 8 | 2 |
| 2 | 8 | — |
| 3 | 8 | 0 |

Với công thức `A / B`:

- Bucket 1 có kết quả 4.
- Bucket 2 thiếu mẫu số.
- Bucket 3 có phép chia cho 0.

Điền mẫu số thiếu bằng 0 không sửa phép chia. Điền một hằng số khác có thể làm công thức ra số nhưng lại đổi ý nghĩa đại lượng. Khoảng trống sau phép chia có thể là hành vi đúng hơn một tỷ số giả.

Một công thức cộng có ý nghĩa khác. Nếu A và B là hai tín hiệu độc lập mà hợp đồng xác nhận “không phát là 0”, dùng giá trị mặc định cho từng vế có thể giúp phép cộng phản ánh ý định. Tuy nhiên, phải kiểm tra cách khớp nhóm: cùng service, region hoặc các khóa đã thống nhất.

Không chỉ bọc zero ở kết quả cuối của một tỷ lệ để biến mọi lỗi tính toán thành 0%. Một kết quả 0% có thể bị hiểu là hoàn toàn khỏe trong khi mẫu số đã ngừng báo.

Với tỷ lệ lỗi dựa trên metric sự kiện, kiểm tra tổng lỗi, tổng request, lưu lượng tối thiểu và đường đánh giá monitor riêng. Khi không có request, “không xác định tỷ lệ” và “0% lỗi trên lưu lượng thật” là hai trạng thái khác nhau.

## 12. Dữ liệu đến muộn cần thời gian chờ, không phải số 0

Giả sử nguồn cloud gửi một điểm mang timestamp 10:00 nhưng tới Datadog lúc 10:03. Một monitor đánh giá lúc 10:01 có thể chưa thấy dữ liệu mà bạn nhìn lại lúc 10:05 đã thấy.

Thêm zero vào lúc đánh giá đầu tiên không làm dữ liệu đến sớm. Nó chỉ thay việc chưa có mẫu bằng một giá trị giả định.

Evaluation delay đẩy cửa sổ đánh giá lùi lại để dữ liệu có thời gian đến. Tùy nguồn, cần chọn độ trễ phù hợp và cân nhắc sự đánh đổi với tốc độ phát hiện sự cố. [Điều chỉnh No Data cho metric monitor](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/).

Ví dụ minh họa về thời gian:

```text
Lúc đánh giá:                 10:10
Cửa sổ dài 5 phút, delay 3 phút:
Khoảng dữ liệu được xét:      10:02 → 10:07
```

Đây là dịch cửa sổ, không phải phát lại dữ liệu và cũng không phải bảo đảm nguồn sẽ đến trong ba phút. Đo độ trễ thực tế trước khi chọn giá trị.

Với nguồn gửi mỗi 10 phút, một cửa sổ hai phút có thể thường xuyên không chứa điểm dù nguồn hoạt động đúng thiết kế. Chọn cửa sổ, lịch đánh giá và tần suất nguồn cùng nhau.

## 13. Monitor phải phân biệt sức khỏe ứng dụng và sức khỏe telemetry

Một monitor “backlog lớn hơn 100” có thể trở về giá trị thấp khi bạn điền zero sau lúc worker ngừng gửi. Nhưng worker ngừng gửi không đồng nghĩa backlog đã được xử lý hết.

Tách hai câu hỏi vận hành:

| Câu hỏi | Tín hiệu phù hợp |
|---|---|
| Backlog đang quá cao không? | Gauge backlog được đọc thành công |
| Worker hoặc collector còn hoạt động không? | Heartbeat, trạng thái kiểm tra hoặc tín hiệu telemetry có chu kỳ |
| Batch có hoàn thành đúng hạn không? | Tín hiệu hoàn thành và lịch kỳ vọng |
| Không có lỗi vì hệ thống khỏe hay vì không có traffic? | Lỗi đi cùng tổng request và lưu lượng |

`default_zero()` có thể giúp một monitor phục hồi nếu zero là trạng thái bình thường và không chạm điều kiện cảnh báo. Nhưng với điều kiện “CPU idle nhỏ hơn 10”, zero sẽ làm cảnh báo nặng hơn chứ không giúp phục hồi.

Cấu hình Missing data thuộc monitor cũng cần được đọc cùng truy vấn. Tài liệu hiện hành mô tả việc dùng `default_zero()` có thể ràng buộc lựa chọn xử lý missing data theo query type. Đừng giả định vẫn giữ nguyên mọi lựa chọn sau khi thêm hàm; kiểm tra giao diện và hành vi hiệu lực. [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/).

Một số monitor dữ liệu thưa cần đánh giá mà không yêu cầu đủ toàn bộ bucket trong cửa sổ. Việc bỏ yêu cầu full window giúp tránh đánh giá bị bỏ qua, nhưng không tạo thêm dữ liệu và không giải quyết tất cả trường hợp nguồn dừng báo.

## 14. Quy trình điều tra trước khi thêm fill

1. **Chọn scope nhỏ.** Lấy một worker hoặc host, đúng metric và khoảng thời gian tuyệt đối.
2. **Xác minh nguồn.** Chu kỳ kỳ vọng là bao lâu, có phát 0 tường minh không, có backfill không?
3. **Xem khoảng trống.** So sánh Bars, tooltip và truy vấn tắt interpolation.
4. **Giữ các yếu tố khác ổn định.** Cùng time range, rollup và bộ lọc khi đổi phương thức fill.
5. **Đối chiếu theo nhóm.** Xem riêng từng nguồn trước khi chỉ nhìn tổng hoặc trung bình.
6. **Thử giới hạn.** Tạo gap ngắn và gap dài hơn limit trong lab.
7. **Kiểm tra số liệu dẫn xuất.** Xem min, avg, phép chia và các nhóm biến mất.
8. **Xem monitor preview.** Đối chiếu Source Data với Evaluated Data và trạng thái kỳ vọng.
9. **Ghi rõ quyết định.** Giải thích vì sao gap được giữ null, giữ last hoặc điền zero.
10. **Giám sát luồng thu thập.** Có cách nhận ra collector ngừng báo độc lập với giá trị được điền.

Điểm dừng của điều tra là hiểu được lý do từng khoảng thiếu được xử lý như vậy, không phải làm mọi widget có màu xanh.

## 15. Bài thực hành so sánh bốn truy vấn

Chuẩn bị một gauge lab với tag `env:lab` và hai worker. Phát vài mẫu, tạo một khoảng dừng có chủ đích ở một worker rồi phát lại. Không dừng Agent hoặc workload sản phẩm chỉ để thực hành.

So sánh các biểu thức trên cùng time range:

```text
avg:learning.worker.queue.depth{env:lab} by {worker}.fill(null)
```

```text
avg:learning.worker.queue.depth{env:lab} by {worker}.fill(last,120)
```

```text
avg:learning.worker.queue.depth{env:lab} by {worker}.fill(zero,120)
```

```text
default_zero(avg:learning.worker.queue.depth{env:lab} by {worker}.fill(null))
```

Sau đó bỏ `by {worker}` để xem trung bình tổng hợp. Giải thích vì sao việc điền trước hoặc sau khi gộp có thể tạo khác biệt. Thử thêm một scope không khớp worker nào để phân biệt chuỗi thưa với nhóm không được tìm thấy.

Báo cáo nên ghi:

| Mục | Nội dung |
|---|---|
| Hợp đồng metric | Gauge trạng thái hay tín hiệu sự kiện, giá trị 0 được phát khi nào |
| Thời gian | Timestamp nguồn, lúc đến nếu biết, chu kỳ kỳ vọng |
| Gap tạo ra | Độ dài, worker nào ngừng báo, có phát lại không |
| Truy vấn | Scope, nhóm, rollup, phương thức và limit |
| Kết quả | Điểm thật, giá trị nội suy, giá trị mặc định |
| Ý nghĩa vận hành | Có che việc nguồn ngừng báo hay thay đổi ngưỡng đánh giá không |

Nếu thử monitor trong lab, chỉ xem preview hoặc dùng cấu hình thông báo phù hợp môi trường thử. Chọn trường hợp zero làm phục hồi và một trường hợp zero lại kích hoạt điều kiện để hiểu tác động của dấu so sánh.

## 16. Câu hỏi tự kiểm tra

- Vì sao No Data không tự đồng nghĩa với giá trị 0?
- Mục đích của interpolation khi các nguồn gửi lệch timestamp là gì?
- `fill(last,120)` đang áp dụng giả định nào về độ tuổi của mẫu?
- Tại sao `fill(null)` chưa chắc làm mọi đoạn nối biến mất trên biểu đồ line?
- Vì sao `default_zero(avg:metric)` khác lấy trung bình sau khi điền 0 cho từng nguồn?
- Một gauge lỗi chỉ phát khi có lỗi cần thêm tín hiệu gì để phân biệt không lỗi với collector chết?
- Tại sao điền zero cho mẫu số không giải quyết được công thức tỷ lệ?
- Evaluation delay khác interpolation như thế nào?
- Vì sao phải kiểm tra full window và Missing data khi chuyển truy vấn thành monitor?
- Trong trường hợp batch theo lịch, vì sao kéo dài fill có thể che việc không chạy đúng hạn?

Một cách xử lý dữ liệu thưa có thể tin cậy phải nêu rõ điều gì đã được đo, điều gì được suy ra và điều gì vẫn chưa biết. Chọn fill hoặc default_zero sau khi đã xác định ý nghĩa của khoảng thiếu và tác động lên quyết định vận hành.