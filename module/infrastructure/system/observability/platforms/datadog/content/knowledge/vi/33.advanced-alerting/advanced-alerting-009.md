# Giảm flapping bằng ngưỡng phục hồi và cửa sổ đánh giá

Một monitor liên tục chuyển `OK → Alert → OK → Alert` quanh một ranh giới có thể khiến người trực khó nhận biết lúc nào cần hành động. Hiện tượng này thường được gọi là flapping. Nó có thể đến từ dao động nhỏ của dữ liệu, cửa sổ quá nhạy, cách tổng hợp không khớp mục tiêu hoặc một hệ thống thật sự đang bất ổn.

Hai công cụ quan trọng là **ngưỡng phục hồi** và **cửa sổ đánh giá**. Ngưỡng phục hồi làm điều kiện thoát cảnh báo khác điều kiện vào cảnh báo. Cửa sổ cùng phép tổng hợp quyết định dữ liệu nào được nén thành giá trị để so sánh. Dùng đúng giúp giảm những lần đổi trạng thái không có ích mà vẫn giữ khả năng phát hiện ảnh hưởng thật.

Bài tập trung vào metric threshold monitor trong Datadog. Các con số, metric và tình huống đều là giả định phục vụ học tập, không phải khuyến nghị ngưỡng chung và không thực hiện việc đổi monitor hoặc gửi thông báo thật.

## 1. Chẩn đoán đúng loại tiếng ồn

Nhiều thông báo không phải lúc nào cũng là flapping:

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Một nhóm liên tục đổi OK và Alert | Ngưỡng vào/ra, dữ liệu quanh biên, cửa sổ và phép tổng hợp |
| Nhóm giữ Alert nhưng nhận tin định kỳ | Renotify và chính sách nhắc lại |
| Nhiều host cùng Alert một lần | Cách phân nhóm, mức gộp thông báo và sự cố dùng chung |
| Alert xen kẽ No Data | Thu thập dữ liệu, delay, độ phủ và xử lý thiếu dữ liệu |
| Nhiều monitor báo cùng một ảnh hưởng | Phạm vi, mục đích và cách phối hợp các tín hiệu |

Trước khi tăng ngưỡng, mở lịch sử trạng thái của đúng nhóm và xem dữ liệu đã đánh giá. Nếu hệ thống thật sự vượt ranh giới an toàn nhiều lần, giảm độ nhạy monitor chỉ có thể che bớt tín hiệu; cần điều tra nguyên nhân vận hành.

Datadog liệt kê nhiều hướng giảm flapping, gồm xem lại ngưỡng, phép tổng hợp và dạng tín hiệu. Chọn cách theo nguyên nhân, không áp cùng một mẹo cho mọi monitor. [Reduce alert flapping](https://docs.datadoghq.com/monitors/guide/reduce-alert-flapping/)

## 2. Phân biệt điểm dữ liệu gốc và giá trị được đánh giá

Gọi `y` là giá trị mà monitor dùng trong một lần đánh giá sau khi áp bộ lọc, nhóm, cửa sổ, phép tổng hợp và công thức liên quan. Ngưỡng cảnh báo và ngưỡng phục hồi được so với **y**, không nhất thiết với điểm raw mới nhất.

Ví dụ:

```text
Nguồn: gauge mức bận worker, đơn vị từ 0 đến 100.
Cửa sổ: 5 phút.
Phép tổng hợp thời gian: average.
y: kết quả average của cửa sổ cho đúng host đang xét.
```

Nếu điểm mới nhất là 60 nhưng cửa sổ còn nhiều giá trị 95, y có thể vẫn cao. Khi monitor chưa phục hồi, cần kiểm tra y trước khi kết luận ngưỡng recovery không hoạt động.

Cũng phân biệt hai loại gộp: gộp nhiều series nguồn, chẳng hạn theo host/region, và gộp theo thời gian. Thay một trong hai có thể đổi ý nghĩa y. Giữ phạm vi và đơn vị nhất quán khi so sánh trước/sau một thay đổi cấu hình.

## 3. Ngưỡng phục hồi tạo khoảng cách giữa vào và ra cảnh báo

Recovery threshold là điều kiện bổ sung để monitor thoát trạng thái Alert hoặc Warn. Khi không đặt, monitor có thể phục hồi khi điều kiện cảnh báo không còn thỏa. [Recovery thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/)

Xét một monitor đơn giản chỉ có OK/Alert, không có warning, dữ liệu luôn hợp lệ và không có các cơ chế chuyển trạng thái khác:

```text
Vào Alert: y > 80.
Phục hồi:  y <= 70.
```

Từ 80 xuống 79 chưa đủ để kết luận đã trở lại vùng phục hồi theo thiết kế. Monitor đợi tới khi y đạt 70 hoặc thấp hơn.

Cách tách hai ranh giới này thường được gọi là hysteresis. Trong vùng `70 < y <= 80`, trạng thái còn phụ thuộc nó đã đi vào vùng từ phía nào:

- Nếu đang OK, y chưa vượt 80 nên tiếp tục OK.
- Nếu đã Alert, y chưa xuống tới 70 nên chưa phục hồi.

Sơ đồ cho ví dụ giới hạn ở hai trạng thái:

```mermaid
stateDiagram-v2
    [*] --> OK
    OK --> Alert: y lớn hơn 80
    Alert --> OK: y nhỏ hơn hoặc bằng 70
    OK --> OK: y chưa vượt ngưỡng cảnh báo
    Alert --> Alert: y chưa đạt ngưỡng phục hồi
```

Đây là mô hình giải thích khi các lần đánh giá hợp lệ. No Data, warning, auto-resolve hoặc đánh giá bị bỏ qua cần được xem xét riêng.

### 3.1. So sánh trên cùng một chuỗi kết quả đánh giá

Giả sử các y sau đã được tính cho cùng một nhóm. Chúng là kết quả sau tổng hợp, không phải tám mẫu raw dùng chung một cửa sổ:

| Lần đánh giá | y | Không có ngưỡng recovery riêng, Alert khi > 80 | Recovery riêng ở <= 70 |
|---|---:|---|---|
| T1 | 79 | OK | OK |
| T2 | 81 | Alert | Alert |
| T3 | 79 | OK | Alert |
| T4 | 82 | Alert | Alert |
| T5 | 78 | OK | Alert |
| T6 | 69 | OK | OK |
| T7 | 71 | OK | OK |
| T8 | 81 | Alert | Alert |

Cột cuối tránh những cặp phục hồi rồi cảnh báo lại khi y chỉ nhích qua lại quanh 80. Nó vẫn ghi nhận lần tăng mới sau khi đã xuống vùng phục hồi.

Đánh đổi là monitor giữ Alert lâu hơn trong giai đoạn 71–80 sau một lần vi phạm. Khoảng giữ này cần có ý nghĩa vận hành, không chỉ để bảng thông báo ít dòng hơn.

### 3.2. Phục hồi không khẳng định nguyên nhân gốc đã được sửa

Với ví dụ trên, recovery nói rằng y đã đạt điều kiện phục hồi của monitor. Nó không tự xác minh mọi host, mọi request hoặc nguyên nhân gây quá tải.

Thông báo nên mô tả đúng: “mức bận đánh giá đã xuống vùng phục hồi”, thay vì “toàn bộ hệ thống đã được sửa”. Nếu metric chỉ là một tín hiệu tài nguyên, cần đối chiếu ảnh hưởng dịch vụ trước khi đóng điều tra.

## 4. Chọn ngưỡng recovery đúng hướng và đúng toán tử

Khi cảnh báo vì giá trị quá cao, ngưỡng phục hồi thường thấp hơn ngưỡng vào. Khi cảnh báo vì giá trị quá thấp, ngưỡng phục hồi thường cao hơn. Điều kiện bằng tại ranh giới phụ thuộc toán tử.

Bảng quy tắc của Datadog:

| Điều kiện vào cảnh báo | Điều kiện phục hồi |
|---|---|
| y > H | y <= R |
| y >= H | y < R |
| y < H | y >= R |
| y <= H | y > R |

Trong đó H là ngưỡng cảnh báo, R là ngưỡng phục hồi được đặt. [Quy tắc biên của recovery threshold](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/#behavior)

### 4.1. Giá trị quá cao

```text
Alert:    y > 80.
Recovery: y <= 70.
```

y đúng bằng 80 chưa làm một nhóm OK vào Alert. Một nhóm đã Alert với y bằng 80 vẫn chưa đạt recovery 70. y đúng bằng 70 thỏa recovery trong cấu hình này.

### 4.2. Giá trị quá thấp

Giả sử y là lưu lượng xử lý trong một phép đo phù hợp:

```text
Alert:    y < 100.
Recovery: y >= 150.
```

Khi đã Alert, tăng lên 110 chưa đạt vùng phục hồi. y đạt 150 thì thỏa điều kiện recovery của ví dụ.

Các giá trị 100/150 chỉ minh họa. Với dịch vụ ít tải theo lịch, cần xác định liệu giảm lưu lượng có thật sự là sự cố trong khoảng đó hay không trước khi đặt khoảng hysteresis.

### 4.3. Đừng chọn một vùng phục hồi không thể đạt

Nếu mức bình thường của metric thường ở 75 nhưng recovery đặt xuống 10, monitor có thể ở Alert rất lâu sau khi ảnh hưởng đã giảm. Việc ít đổi trạng thái trong trường hợp này chưa chứng minh cấu hình tốt.

Ngược lại, nếu R chỉ cách H một lượng nhỏ hơn dao động bình thường của y, monitor vẫn có thể phục hồi rồi vào cảnh báo lại. Chọn khoảng cách dựa trên mức an toàn sau phục hồi và biên độ dao động quan sát được của **giá trị đã đánh giá**.

Với metric có giới hạn hoặc đơn vị khác nhau, kiểm tra thang số. Ngưỡng 0,05 của tỷ lệ E/N và ngưỡng 5 của phần trăm 100×E/N không thể dùng thay nhau. Một recovery sai thang có thể làm trạng thái không như dự đoán.
## 5. Cửa sổ và phép tổng hợp quyết định độ nhạy theo thời gian

Cửa sổ trả lời “lấy dữ liệu của khoảng nào?”. Phép tổng hợp trả lời “biến tập dữ liệu đó thành một giá trị y bằng cách nào?”. Chỉ nhìn con số `5 phút` chưa biết monitor phản ứng với một đỉnh ngắn hay với mức cao kéo dài.

Đối với phép đánh giá thông thường, Datadog có average, maximum, minimum và sum. Với cảnh báo dạng giá trị quá cao, max giữ lại một điểm cao trong cửa sổ, còn min chỉ vượt ngưỡng khi tất cả điểm được xét đều vượt ngưỡng. [Monitor aggregators](https://docs.datadoghq.com/monitors/guide/monitor_aggregators/)

### 5.1. Cùng dữ liệu, kết quả khác nhau

Giả sử năm điểm hợp lệ, cách đều nhau trong một ví dụ tính tay:

```text
30, 30, 100, 30, 30
```

Với H = 80, R = 70:

| Phép tổng hợp | y | Đủ điều kiện vào Alert với y > 80? | Đủ điều kiện phục hồi với y <= 70, nếu trước đó Alert? |
|---|---:|---|---|
| Average | 44 | Không | Có |
| Maximum | 100 | Có | Không |
| Minimum | 30 | Không | Có |

Bảng tách hai câu hỏi theo trạng thái trước đó; nó không có nghĩa một nhóm vừa OK sẽ phát ra recovery. Các số chỉ minh họa phép toán, không cam kết số điểm thực tế trong Datadog luôn bằng năm.

Chọn average có thể làm một đỉnh ngắn ít ảnh hưởng hơn. Nhưng nếu chính đỉnh đó gây lỗi hoặc làm request hết hạn, việc làm nó biến mất khỏi cảnh báo không phải một cải thiện. Phải biết loại ảnh hưởng cần phát hiện.

### 5.2. Maximum làm cảnh báo nhạy với đỉnh và phục hồi chậm hơn

Với điều kiện `max(window) > H`, chỉ một giá trị cao cũng có thể làm monitor vi phạm. Với recovery `max(window) <= R`, các giá trị được xét trong cửa sổ phải không còn cao hơn R.

Do đó, điểm mới nhất đã thấp nhưng một đỉnh cũ vẫn nằm trong cửa sổ có thể làm monitor chưa phục hồi. Đây là hành vi đúng theo phép max, không nhất thiết là một lỗi recovery.

Một cửa sổ max dài có thể phù hợp khi cần giữ sự cố cho tới khi hết đỉnh trong toàn khoảng theo dõi. Nó cũng có thể làm trạng thái Alert kéo dài hơn thời gian ảnh hưởng hiện tại, nên thông điệp cần mô tả rõ điều đang được đo.

### 5.3. Minimum chống đỉnh lẻ nhưng không tự tạo phục hồi kéo dài

Với điều kiện `min(window) > H`, mọi điểm hợp lệ được xét phải cao hơn H. Điều này có thể tránh việc một đỉnh đơn lẻ tạo Alert.

Tuy nhiên, recovery `min(window) <= R` có thể thỏa chỉ với một điểm thấp hơn hoặc bằng R. Vì thế, dùng min để yêu cầu mức cao kéo dài trước cảnh báo không tự làm điều kiện phục hồi cũng cần mức thấp kéo dài.

Đây là một hệ quả toán học quan trọng khi thiết kế. Không chọn min như một nút “chống nhiễu cho cả hai chiều” mà bỏ qua cách nó làm y giảm.

### 5.4. Với cảnh báo giá trị quá thấp, suy luận đổi hướng

Nếu Alert là `y < H` và recovery là `y >= R`, với R cao hơn H:

- `min(window)` có thể phát hiện một điểm thấp, nhưng muốn min đạt R thì các điểm được xét phải đạt R.
- `max(window)` chỉ dưới H nếu các điểm được xét đều dưới H, nhưng một điểm cao có thể làm max đạt R để phục hồi.

Hãy suy từ công thức y rồi áp ngưỡng, thay vì học thuộc “min luôn ít nhạy hơn max”. Hướng cảnh báo làm ý nghĩa khác đi.

Các phát biểu về “mọi điểm” ở đây chỉ nói về dữ liệu hợp lệ thật sự được đưa vào phép tính. Dữ liệu thiếu, bị lọc hoặc không được thu thập không tự được kiểm chứng bởi phép min/max.

## 6. Cửa sổ dài hơn có đánh đổi

Một cửa sổ average dài hơn có thể giảm tác động của dao động ngắn. Đồng thời, nó có thể làm phát hiện chậm hơn khi ảnh hưởng mới xuất hiện và làm phục hồi muộn hơn khi cửa sổ vẫn chứa nhiều giá trị xấu.

Với max, kéo dài cửa sổ giữ một đỉnh cũ lâu hơn. Với min, kéo dài cửa sổ có thể khiến một điểm bình thường cũ ngăn việc vào Alert khi các điểm mới đang cao. Vì vậy, cùng một thay đổi từ 1 phút sang 10 phút có tác động khác nhau tùy aggregator.

Không diễn giải:

```text
avg(last_5m) > 80
```

thành “mọi thời điểm đều lớn hơn 80 liên tục trong 5 phút”. Nó nói về trung bình của dữ liệu trong cửa sổ được đánh giá.

Một recovery threshold cũng không tự tạo một đồng hồ “đợi dưới 70 liên tục 10 phút”. Nó so y với R. Muốn yêu cầu thời gian ổn định riêng khi phục hồi, phải dùng tính năng hoặc thiết kế monitor thực sự hỗ trợ yêu cầu đó và kiểm thử nó.

### 6.1. Cửa sổ trượt có dữ liệu chồng lấp

Hai lần đánh giá liên tiếp có thể dùng phần lớn cùng dữ liệu, chỉ khác phần đầu và cuối. Một điểm cao đi vào hoặc ra khỏi cửa sổ có thể làm y vượt ranh giới, nhất là với max/min hoặc dữ liệu ít điểm.

Không coi mỗi lần đánh giá là một mẫu độc lập hoàn toàn khi tính chất lượng cảnh báo. Kiểm tra thời điểm điểm dữ liệu đi vào/ra, rollup và số điểm thực tế. Một mức trung bình dao động quanh biên có thể vẫn cần hysteresis sau khi đã chọn cửa sổ hợp lý.

### 6.2. Không đổi phép tổng hợp làm sai đại lượng

Với metric đếm lỗi, `sum` trong cửa sổ có thể là số lỗi thật cần xét. Đổi sang average chỉ để ít cảnh báo hơn có thể chuyển câu hỏi sang trung bình các điểm đếm, không còn tổng lỗi.

Với tỷ lệ lỗi dùng `as_count()`, tổng hợp số lỗi và tổng request trước khi chia có thứ tự riêng. Không đổi sang một average tùy ý để chống flapping rồi gọi kết quả là tỷ lệ toàn cửa sổ. [Thứ tự tổng hợp với as_count()](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

Chọn một cách làm mượt chỉ khi nó vẫn trả lời đúng câu hỏi vận hành. Nếu đại lượng đúng nhưng quá ít request, giải quyết điều kiện lưu lượng hoặc chính sách ảnh hưởng phù hợp thay vì đổi định nghĩa tỷ lệ một cách ngầm định.

## 7. Ví dụ cấu hình ngưỡng vào và ra

Giả sử môi trường học đã có gauge `learning.worker.busy_pct`, thang 0–100, một nguồn có thẩm quyền cho mỗi host. Truy vấn nền của monitor:

```text
avg(last_5m):avg:learning.worker.busy_pct{env:lab} by {host} > 80
```

Tên metric do bài học tự đặt; nó không tự xuất hiện trong tài khoản. Truy vấn dùng giá trị trung bình 5 phút cho từng host, không phải tỷ lệ lỗi request hoặc một metric CPU chuẩn được mặc định có cùng đơn vị.

Trong giao diện, đặt recovery threshold ở phần điều kiện cảnh báo nâng cao nếu loại monitor hỗ trợ. Qua API, các trường liên quan nằm trong `options.thresholds`, gồm `critical_recovery` và `warning_recovery`. [Các trường thresholds của metric monitor](https://docs.datadoghq.com/monitors/guide/monitor_api_options/#metric-alert-options)

Đoạn JSON sau minh họa một phần cấu hình, không phải payload tạo monitor đầy đủ:

```json
{
  "query": "avg(last_5m):avg:learning.worker.busy_pct{env:lab} by {host} > 80",
  "options": {
    "thresholds": {
      "critical": 80,
      "critical_recovery": 70
    }
  }
}
```

Giá trị critical trong options phải khớp điều kiện query. Đọc lại cấu hình đã lưu và kết quả preview, không chỉ dựa vào một nhãn mô tả “CPU > 80” trong tên monitor.

### 7.1. Warning cần được thiết kế cùng recovery

Một monitor có warning có nhiều hơn hai trạng thái. Ra khỏi Alert không nhất thiết đồng nghĩa về OK; nó có thể chuyển sang Warn. Datadog có biến thông báo riêng cho chuyển `Alert → Warning`, phân biệt với các trường hợp recovery. [Conditional variables cho chuyển trạng thái](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

Ví dụ một thiết kế cần xem xét:

```text
Critical: > 90, critical recovery ở 85.
Warning:  > 80, warning recovery ở 75.
```

Một giá trị đã xuống 84 vẫn còn cao hơn warning 80. Vì vậy, không viết thông điệp “hoàn toàn bình thường” chỉ vì đã rời mức critical. Kiểm thử đường đi qua cả Alert, Warn và OK theo điều kiện thật được lưu.

Với cấu hình có nhiều mức, cần kiểm tra các thứ tự ngưỡng hợp lệ mà editor/API yêu cầu. Không tự giả định bảng hai trạng thái ở phần 3 mô tả đủ mọi chuyển tiếp.

### 7.2. Chọn một thay đổi nhỏ có thể đánh giá

Nếu vấn đề chính là qua lại quanh ngưỡng, trước tiên giữ nguyên cửa sổ và thêm recovery có lý do. Nếu vấn đề chính là một đỉnh ngắn không liên quan ảnh hưởng, trước tiên xem lại window/aggregator trong một bản thử nghiệm.

Sau khi hiểu tác dụng riêng, mới kết hợp. Thay đồng thời ngưỡng cảnh báo, recovery, window, nhóm và message sẽ làm khó xác định việc giảm tiếng ồn đến từ đâu, cũng như những sự cố nào bị mất khả năng phát hiện.

## 8. Đừng nhầm các tùy chọn khác với hysteresis

| Tùy chọn hoặc hành động | Tác dụng cần hiểu |
|---|---|
| Recovery threshold | Đổi điều kiện thoát cảnh báo |
| Evaluation window và aggregator | Đổi dữ liệu cùng phép tính tạo y |
| Evaluation delay | Dịch cửa sổ về quá khứ để xử lý dữ liệu đến trễ |
| New group delay | Chờ trước khi đánh giá/cảnh báo nhóm mới theo hỗ trợ của monitor |
| Require full window | Điều kiện độ phủ để một lần đánh giá được thực hiện |
| Renotify | Nhắc lại một trạng thái chưa được giải quyết |
| Downtime/mute | Tạm ngưng thông báo trong phạm vi đã chọn |

Delay hữu ích khi dữ liệu tới trễ hoặc startup tạo tín hiệu đặc thù, nhưng không tự tạo khoảng cách ngưỡng vào/ra. Renotify và mute không sửa sự dao động trạng thái của metric. [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/)

Một monitor đang Alert có thể nhận nhiều tin do renotify mà không flap. Ngược lại, monitor có thể flap nhưng không gửi tin vì bị muted. Đánh giá chất lượng cần xem cả trạng thái và tác động của thông báo.

Nếu dữ liệu không đủ và một lần đánh giá bị bỏ qua, trạng thái trước có thể được giữ. Điều đó không chứng minh recovery đã đạt hoặc nguồn đang khỏe. [Sparse metrics và trạng thái giữ lại](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/)

Đừng điền 0 vào mọi khoảng trống để làm monitor phục hồi. Với metric lỗi hoặc sử dụng tài nguyên, một đường 0 có thể chỉ là nguồn ngừng gửi; với điều kiện cảnh báo giá trị thấp, điền 0 còn có thể tạo thêm Alert. Chính sách thiếu dữ liệu phải gắn với hợp đồng nguồn.
## 9. Quy trình điều chỉnh trên dữ liệu có bối cảnh

Mục tiêu là ít lần đổi trạng thái không cần hành động, đồng thời phát hiện đúng những sự cố cần xử lý. Không dùng số thông báo ít đi làm tiêu chí duy nhất.

### Bước 1: Chọn đúng nhóm đang flap

Với multi alert, giữ đúng host, queue, region hoặc tổ hợp tag. Màu trạng thái tổng có thể thay đổi do các nhóm khác nhau, không phải cùng một đối tượng liên tục hồi phục rồi lỗi lại.

Ghi ít nhất một đoạn lịch sử gồm nhiều lần chuyển trạng thái:

```text
Nhóm:
Thời điểm và múi giờ:
Cấu hình query tại giai đoạn đó:
Ngưỡng vào, warning nếu có:
Ngưỡng recovery:
Window, aggregator và delay:
Các lần chuyển OK/Alert/Warn/No Data:
Ảnh hưởng thực tế quan sát được:
```

Nếu một nhóm đổi định danh trong autoscaling, cần phân biệt nhóm cũ với nhóm mới. Việc thêm delay cho nhóm mới không giải thích được flapping của một nhóm cũ đang chạy ổn định.

### Bước 2: Xem y và dữ liệu nguồn riêng

Datadog có chế độ xem dữ liệu nguồn và dữ liệu đã đánh giá. Nguồn giúp biết điểm nào tới; kết quả đánh giá giúp biết giá trị nào được so với ngưỡng trong từng cửa sổ. [Preview dữ liệu nguồn và dữ liệu đánh giá](https://docs.datadoghq.com/monitors/configuration/#preview-graphs)

Nếu điểm raw cuối cùng đã dưới recovery mà y chưa dưới, kiểm tra cửa sổ đang giữ những điểm nào. Với max, hãy tìm đỉnh cũ; với average, xem tỷ trọng điểm cao còn nằm trong cửa sổ; với công thức, xem từng thành phần.

Nếu lịch sử được bổ sung dữ liệu muộn, biểu đồ hiện tại có thể khác dữ liệu đã khả dụng ở thời điểm monitor chạy. Kiểm tra đường thu thập và delay khi kết quả trông không khớp.

### Bước 3: Biết trạng thái ban đầu trước khi tái hiện

Hysteresis làm trạng thái có tính nhớ. Với y = 75, H = 80 và R = 70, nhóm đang OK và nhóm đã Alert có thể có kết quả khác nhau dù cùng y.

Vì vậy, bắt đầu phép đối chiếu từ một mốc có trạng thái đã biết. Nếu chỉ xem một đoạn ngắn nằm giữa vùng 70–80 mà không biết trạng thái trước đó, chưa đủ để kết luận monitor xử lý sai.

Khi cấu hình đã đổi giữa đoạn lịch sử, ghi lại điểm đổi. Không dùng ngưỡng recovery mới để giải thích chắc chắn mọi trạng thái được tạo bằng cấu hình cũ.

### Bước 4: Phân loại nguyên nhân

| Quan sát | Hướng xử lý cần cân nhắc |
|---|---|
| y chỉ nhích quanh một ngưỡng hợp lý | Tạo khoảng recovery phù hợp |
| Đỉnh raw rất ngắn, không tạo ảnh hưởng cần xử lý | Xem lại window/aggregator, kiểm chứng khả năng phát hiện |
| Dao động đi kèm lỗi thật hoặc hàng đợi tăng | Điều tra nguyên nhân; không chỉ làm mượt cảnh báo |
| Các lần đổi trạng thái trùng khoảng trống dữ liệu | Sửa thu thập, scope hoặc missing data |
| Cảnh báo từ nhóm mới trong startup | Kiểm tra nhận diện nhóm và new group delay |
| Một trạng thái Alert kéo dài nhưng nhiều tin | Xem renotify và định tuyến |
| Sau thêm recovery thì gần như không bao giờ OK | Recovery có khả thi với mức bình thường và window hiện tại không? |

Monitor Quality có thể giúp tìm monitor có nhiều cảnh báo hoặc mắc kẹt ở Alert, nhưng danh sách đó không tự xác định ranh giới vận hành đúng cho ứng dụng. [Monitor Quality](https://docs.datadoghq.com/monitors/quality/)

### Bước 5: Chọn thay đổi và ghi giả thuyết

Ví dụ:

```text
Quan sát: y dao động 78–83 trong vận hành bình thường; ảnh hưởng dịch vụ
không thay đổi rõ ở các lần vượt 80 ngắn.

Giả thuyết: recovery dùng chung ranh giới khiến Alert/OK đổi quá nhanh.
Thay đổi thử: giữ Alert > 80 và window hiện tại; recovery <= 70.
Điều cần kiểm tra: y có thể về 70 sau một lần phục hồi thật không;
monitor có giữ Alert quá lâu khi mức bình thường nằm quanh 75 không?
```

Ví dụ này cố tình đặt câu hỏi về mức recovery, không khẳng định 70 là đúng. Nếu mức bình thường sau phục hồi vẫn 75, cần xem lại lý do chọn R hoặc chính ngưỡng cảnh báo H.

## 10. Đo kết quả trước và sau theo cùng điều kiện

Một thay đổi có ích cần được kiểm tra trên các giai đoạn đại diện:

- Vận hành bình thường có dao động quanh biên.
- Một đỉnh ngắn không cần hành động, nếu hệ thống thực sự có dạng đó.
- Sự cố tăng dần hoặc vượt ngưỡng kéo dài.
- Phục hồi một phần rồi tái phát.
- Phục hồi hoàn toàn theo tiêu chí dịch vụ.
- Thiếu dữ liệu hoặc nhóm mới xuất hiện.

Không so một giờ cao tải trước thay đổi với một giờ không có traffic sau thay đổi rồi kết luận window mới đã giảm flapping. Giữ bối cảnh tương đương hoặc dùng cùng một đoạn dữ liệu lịch sử để đối chiếu ý nghĩa.

Những đại lượng đáng ghi:

| Đại lượng | Ý nghĩa |
|---|---|
| Số lần chuyển trạng thái của cùng nhóm | Có giảm những vòng Alert/OK ngắn không? |
| Thời gian từ ảnh hưởng đến phát hiện | Có trì hoãn quá mức phản ứng không? |
| Thời gian từ phục hồi thực tế đến recovery | Khoảng giữ Alert có còn hợp lý không? |
| Sự cố quan trọng được phát hiện hoặc bị bỏ sót | Đã đổi khả năng bảo vệ điều gì? |
| Thời gian ở Alert trong vận hành bình thường | Recovery có quá khó đạt không? |
| Số thông báo và hành động phát sinh | Người nhận có bớt việc không cần thiết không? |

Số chuyển trạng thái và số thông báo khác nhau vì renotify, warning, downtime và chính sách gửi có thể tác động. Ghi cả hai nếu mục tiêu của thay đổi liên quan tới tải công việc của người trực.

Giảm flapping cũng không phải bằng chứng hệ thống ổn định hơn. Nếu cùng dữ liệu nguồn nhưng monitor giữ một trạng thái dài hơn nhờ hysteresis, đó là thay đổi hành vi cảnh báo. Hãy phân biệt nó với việc nguyên nhân dao động đã được sửa.

## 11. Thông báo nên mô tả đúng trạng thái và phạm vi

Một message Alert hữu ích cần nêu đối tượng, đại lượng đánh giá, đơn vị, cửa sổ và bước kiểm tra. Message recovery cần thể hiện điều kiện nào đã đạt, tránh khẳng định quá rộng.

Với ví dụ metric mức bận:

```text
Alert:
Mức bận trung bình 5 phút của host đang vượt 80 trong monitor này.
Kiểm tra tải thực tế, số worker, hàng đợi và ảnh hưởng request.
Monitor chỉ phục hồi theo điều kiện đã cấu hình ở mức 70 hoặc thấp hơn.

Recovery:
Giá trị đánh giá của host đã đạt vùng phục hồi của monitor.
Đối chiếu ảnh hưởng dịch vụ và việc còn tồn đọng trước khi đóng điều tra.
```

Đây là mẫu nội dung, không phải cú pháp gửi thông báo. Trong monitor thật, dùng biến nhóm và liên kết nguồn được hỗ trợ, đồng thời kiểm tra message khi Alert, Warn, recovery hoặc No Data.

Nếu tách người nhận theo mức độ, kiểm tra đường gửi cho cả chuyển `Alert → Warning` và `Warning → OK`. Không để thông báo rời critical bị hiểu là mọi cảnh báo đã kết thúc khi nhóm vẫn ở Warn.

Thông báo cũng nên cho biết đây là điều kiện trên kết quả tổng hợp. Tránh câu “điểm mới nhất vẫn trên 80” nếu y thực sự là max hoặc average của cửa sổ và điểm mới nhất đã khác.

## 12. Bài thực hành: thêm hysteresis và kiểm thử cửa sổ

Dùng môi trường học, dữ liệu lịch sử có quyền xem hoặc bảng mô phỏng. Không cần thay monitor đang bảo vệ production hoặc gửi tin vào kênh trực thật.

### 12.1. Chuẩn bị hợp đồng metric

Ghi tên metric thật nếu có, đơn vị, miền giá trị, tần suất và nhóm. Chọn một mục tiêu có thể giải thích, chẳng hạn phát hiện mức bận cao kéo dài của worker.

Nếu dùng `learning.worker.busy_pct` như ví dụ, cần có nguồn thực hành tự tạo dữ liệu đó; chỉ gõ tên metric không làm nó tồn tại. Nếu dùng mô phỏng, đánh dấu mọi giá trị là giả định.

### 12.2. Kiểm tra ranh giới trước khi thêm cửa sổ phức tạp

Với mô hình chỉ có OK/Alert, H = 80, R = 70, dữ liệu hợp lệ và không có cơ chế chuyển trạng thái khác, hoàn thành bảng:

| Trạng thái trước | y | Kết quả dự kiến |
|---|---:|---|
| OK | 80 | OK, chưa thỏa y > 80 |
| OK | 81 | Alert |
| Alert | 80 | Chưa đạt recovery 70 |
| Alert | 71 | Chưa đạt recovery 70 |
| Alert | 70 | OK theo điều kiện recovery <= 70 |
| OK | 70 | OK |

Sau đó đổi toán tử Alert thành `>= 80` và kiểm tra lại điều kiện recovery tương ứng theo bảng Datadog. Bài tập này buộc bạn xử lý đúng dấu bằng, không chỉ hiểu khái quát “xuống thấp hơn”.

### 12.3. So sánh ba cách tạo y

Dùng cùng tập raw `30, 30, 100, 30, 30` hoặc một tập đã có trong môi trường học. Tính average, max và min; viết điều kiện vào/ra với H/R như trên.

Trả lời:

1. Cách nào phát hiện đỉnh đơn lẻ?
2. Cách nào cần tất cả điểm được xét đều cao trước khi vào Alert?
3. Cách nào có thể phục hồi sau một điểm thấp?
4. Cách nào phải đợi đỉnh cũ ra khỏi cửa sổ trước khi y đạt vùng thấp?
5. Câu hỏi nào khớp với ảnh hưởng mà bạn muốn bảo vệ?

Không kết luận một aggregator tốt hơn chỉ từ việc nó không Alert trong tập ví dụ. Cần biết đỉnh 100 là tín hiệu vô hại hay ảnh hưởng cần phát hiện.

### 12.4. Thay riêng recovery rồi thay riêng window

Tạo bản cấu hình học tập hoặc hai mô tả đối chiếu:

```text
Cấu hình A: threshold và window ban đầu, không recovery riêng.
Cấu hình B: cùng query/window, thêm recovery có lý do.
Cấu hình C: giữ ngưỡng B, điều chỉnh window hoặc aggregator có lý do.
```

Đối chiếu trên cùng dữ liệu và trạng thái ban đầu đã biết. Ghi số vòng Alert/OK, các sự cố được phát hiện, thời gian phát hiện và recovery. Nếu chưa có công cụ hoặc dữ liệu để kiểm chứng một trường hợp, ghi đó là dự đoán chưa được xác nhận.

Nếu editor có preview, kiểm tra cả dữ liệu nguồn và dữ liệu đánh giá theo cấu hình hiện tại. Xác nhận giá trị recovery đã lưu và đúng đơn vị; không chỉ đọc tên monitor.

### 12.5. Kiểm tra một tình huống không phải flapping ngưỡng

Chọn ít nhất một trường hợp:

- Giữ Alert lâu nhưng renotify tạo nhiều tin.
- Thiếu dữ liệu làm đánh giá bị bỏ qua.
- Nhiều nhóm Alert gần nhau do cùng một phụ thuộc.
- Nhóm mới có giai đoạn startup.

Giải thích vì sao chỉ đổi recovery threshold chưa xử lý đủ vấn đề đó. Điều này giúp tránh dùng hysteresis như một giải pháp chung cho mọi loại tiếng ồn.

### 12.6. Ghi quyết định cuối

```text
Mục tiêu bảo vệ:
Nhóm và phạm vi:
Dấu hiệu flapping đã quan sát:
Giá trị được đánh giá y được tính thế nào:
Ngưỡng vào, toán tử và đơn vị:
Ngưỡng recovery cùng lý do:
Window/aggregator cùng lý do:
Hành vi Warning và No Data:
Kết quả kiểm tra biên:
Kết quả phát hiện/phục hồi trên các tình huống:
Giới hạn và việc chưa kiểm chứng:
```

## 13. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Điểm raw dưới recovery thì monitor phải OK ngay | Recovery so với y đã tổng hợp, còn phụ thuộc trạng thái và cấu hình |
| Recovery cùng ranh giới Alert luôn đủ chống flapping | Dao động quanh một biên có thể tiếp tục tạo vòng OK/Alert |
| Recovery càng xa Alert càng tốt | Vùng khó đạt có thể làm monitor giữ Alert không hợp lý |
| Window 5 phút nghĩa là vi phạm liên tục đủ 5 phút | Cần xem aggregator và dữ liệu thật sự được xét |
| Min chống đỉnh lẻ nên recovery cũng luôn chậm | Với cảnh báo quá cao, một điểm thấp có thể làm min đạt recovery |
| Max phục hồi chậm nghĩa là monitor hỏng | Đỉnh cũ có thể vẫn còn trong cửa sổ |
| Ra Alert là hoàn toàn OK | Có thể còn Warn hoặc ảnh hưởng ngoài phạm vi metric |
| Mute hoặc giảm renotify là sửa flapping | Chúng tác động thông báo, không nhất thiết sửa chuyển trạng thái |
| Ít tin hơn là đã cải thiện | Cần kiểm tra phát hiện, phục hồi và sự cố bị bỏ sót |

Một cấu hình giảm flapping tốt giữ ranh giới cảnh báo gắn với hành động, đặt vùng phục hồi có thể đạt và chọn cửa sổ đúng với dạng ảnh hưởng. Khi dữ liệu dao động thật, tiếp tục điều tra hệ thống; khi monitor quá nhạy với dao động không có ích, điều chỉnh từng yếu tố và chứng minh kết quả trên cùng bối cảnh.