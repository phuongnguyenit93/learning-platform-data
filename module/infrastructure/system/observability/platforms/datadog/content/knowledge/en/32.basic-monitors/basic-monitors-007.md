# Evaluation delay, new group delay và require full window

Một monitor có thể dùng đúng metric và đúng ngưỡng nhưng vẫn báo khó hiểu: dữ liệu cloud vừa xuất hiện trên biểu đồ mà trước đó monitor đã báo thiếu dữ liệu; container khởi động luôn gây cảnh báo; hoặc một metric chỉ phát sinh khi có lỗi lại hiếm khi được đánh giá. Những tình huống này cần xem cách monitor lựa chọn thời gian và điều kiện đánh giá.

Ba tùy chọn thường gặp là `evaluation_delay`, `new_group_delay` và `require_full_window`. Chúng trả lời ba câu hỏi khác nhau:

| Tùy chọn | Câu hỏi chính | Mục đích điển hình |
|---|---|---|
| Evaluation delay | Tại thời điểm hiện tại, đánh giá khoảng dữ liệu kết thúc ở đâu trong quá khứ? | Cho dữ liệu đến trễ thêm thời gian xuất hiện |
| New group delay | Nhóm vừa xuất hiện đã được bắt đầu đánh giá chưa? | Cho đối tượng mới có thời gian khởi động |
| Require full window | Cửa sổ có đủ dữ liệu theo quy tắc để được đánh giá không? | Hạn chế đánh giá khi độ phủ dữ liệu chưa đạt yêu cầu |

Bài này tập trung vào cách suy luận và kiểm tra các tùy chọn trong Datadog, đặc biệt với metric monitor. Không phải mọi loại monitor đều hỗ trợ cùng các trường. Các con số, dịch vụ và tên metric minh họa đều là giả định; cần kiểm tra dữ liệu thực tế trước khi chọn giá trị vận hành.

## 1. Bốn khái niệm thời gian cần giữ riêng

Trước khi cấu hình delay, phân biệt:

1. **Timestamp của điểm dữ liệu:** mốc mà giá trị metric đại diện.
2. **Thời điểm dữ liệu khả dụng:** khi điểm đó đã tới Datadog và có thể được truy vấn.
3. **Thời điểm monitor đánh giá:** lúc hệ thống thực hiện một lần đánh giá.
4. **Cửa sổ đánh giá:** khoảng timestamp của dữ liệu được đưa vào phép tính tại lần đánh giá đó.

Ví dụ một điểm có timestamp 11:58 nhưng đến 12:01 mới khả dụng. Khi mở lại biểu đồ lúc 12:05, bạn có thể thấy điểm nằm ở 11:58. Điều đó không chứng minh monitor lúc 11:59 đã có thể nhìn thấy điểm ấy.

Sự khác biệt này rất quan trọng với dữ liệu backfill: nguồn gửi dữ liệu muộn nhưng giữ timestamp cũ. Cần đánh giá tình trạng dữ liệu tại lúc monitor chạy, không chỉ xem một biểu đồ lịch sử đã được bổ sung về sau.

Cũng phân biệt **evaluation window** với **evaluation delay**. Window dài 5 phút nghĩa là lấy một khoảng dữ liệu dài 5 phút; delay 2 phút nghĩa là dịch khoảng đó về trước 2 phút. Tăng window và thêm delay không phải cùng một thao tác.

## 2. Evaluation delay: dịch cửa sổ dữ liệu về quá khứ

`evaluation_delay` là số giây trì hoãn cửa sổ được đánh giá. Ví dụ chính thức của Datadog cho thấy một cửa sổ `last_5m` với delay 300 giây, được đánh giá lúc 07:00, dùng dữ liệu từ 06:50 đến 06:55. [Evaluation delay trong Monitor API](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/)

Với một cửa sổ trượt thông thường, có thể dùng công thức sau để hiểu khoảng thời gian:

```text
T = thời điểm đánh giá
W = độ dài cửa sổ
D = evaluation delay

Đầu cửa sổ  = T - D - W
Cuối cửa sổ = T - D
```

Công thức giúp xác định khoảng cần đối chiếu. Nó không quy định chính xác lịch chạy từng lần đánh giá, cách lấy biên timestamp hoặc mọi kiểu lịch tùy chỉnh.

### 2.1. Ví dụ cửa sổ 5 phút với delay 2 phút

Giả sử monitor đánh giá lúc 12:00, mọi mốc cùng múi giờ:

| Cấu hình | Khoảng timestamp được xét |
|---|---|
| Window 5 phút, delay 0 | Khoảng 11:55–12:00 |
| Window 5 phút, delay 2 phút | Khoảng 11:53–11:58 |
| Window 10 phút, delay 0 | Khoảng 11:50–12:00 |

Hai hàng cuối có cùng thời điểm bắt đầu trong một số ví dụ khác cũng không làm chúng tương đương. Thêm delay loại phần dữ liệu gần hiện tại ra khỏi cửa sổ tại lần đánh giá này; kéo dài window vẫn có thể bao gồm phần gần hiện tại đó.

```text
Thời gian:     11:53        11:55        11:58        12:00
Delay 2 phút: [=========================]             T
Delay 0:                    [========================]
```

Hình minh họa chỉ mô tả cửa sổ trượt, không phải một ảnh chụp kết quả thật từ Datadog.

### 2.2. Khi delay giải quyết đúng vấn đề

Giả sử metric từ một nguồn ngoài thường khả dụng muộn khoảng 60–90 giây. Không delay, phần cuối cửa sổ có thể thiếu những điểm chưa đến. Delay 120 giây là một giá trị thử nghiệm có lý do trong tình huống giả định này: cửa sổ kết thúc trước hiện tại 2 phút để dữ liệu có thêm thời gian tới.

Cần kiểm tra độ trễ của chính nguồn đang dùng thay vì suy từ một lần quan sát. Độ trễ có thể thay đổi theo nhà cung cấp, cách tích hợp, loại metric, giới hạn API hoặc thời điểm hệ thống bận.

Datadog nêu dữ liệu lấy qua cloud crawler có độ trễ và khuyến nghị cân nhắc cửa sổ cùng evaluation delay; tài liệu cũng mô tả CloudWatch Metric Streams như một đường thu thập khác với crawler. Vì vậy, không áp một số delay cố định cho mọi nguồn chỉ vì đều mang tên cloud metric. [Cloud Metric Delay](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/)

Một bản ghi quyết định có thể là:

```text
Nguồn: metric được crawler lấy từ provider trong môi trường thử nghiệm.
Window: 5 phút.
Quan sát: điểm có timestamp t thường khả dụng muộn hơn t.
Delay thử nghiệm: chọn sau khi đo nhiều cửa sổ bình thường và cao tải.
Đánh đổi: đánh giá dữ liệu cũ hơn để giảm tình trạng thiếu phần cuối.
Cần kiểm tra: sự cố ngắn có còn được phát hiện trong thời gian yêu cầu?
```

### 2.3. Delay không sửa được nguồn dữ liệu bị mất

Evaluation delay không làm một metric chưa được gửi tự xuất hiện. Nó cũng không sửa được tag sai, truy vấn sai phạm vi, đường thu thập hỏng hoặc dữ liệu bị loại vĩnh viễn.

Nếu metric không báo trong một giờ vì collector ngừng chạy, lùi cửa sổ thêm vài phút chỉ có thể làm bạn nhìn dữ liệu cũ lâu hơn. Cần giám sát khả năng thu thập hoặc thiết kế missing data phù hợp, thay vì tăng delay liên tục để monitor ngừng phản ánh vấn đề.

Tương tự, nếu timestamp bị gán sai do đồng hồ hoặc đơn vị thời gian, delay có thể làm triệu chứng khó nhận biết hơn. Kiểm tra timestamp và đường đi dữ liệu trước khi điều chỉnh thời gian đánh giá.

### 2.4. Delay tạo thêm độ trễ phát hiện và khôi phục

Một sự cố vừa xảy ra có thể chưa nằm trong cửa sổ đã lùi. Sau khi hệ thống phục hồi, cửa sổ đó cũng có thể tiếp tục chứa dữ liệu lúc còn lỗi. Đây là đánh đổi cần chấp nhận có chủ đích.

Không mô tả độ trễ gửi thông báo bằng một công thức cộng đơn giản trong mọi trường hợp. Ngoài evaluation delay còn có cửa sổ, phép tổng hợp, nhịp dữ liệu, lịch đánh giá, điều kiện khôi phục và đường gửi thông báo.

Ví dụ, một điều kiện theo `max` có thể phản ứng khác điều kiện theo `avg` trên cùng cửa sổ. Nếu phần lớn điểm vẫn bình thường, giá trị trung bình có thể chưa vượt ngưỡng dù cửa sổ đã chứa một điểm rất cao.

## 3. New group delay: chờ cho nhóm mới

`new_group_delay` là số giây bỏ qua đánh giá cho nhóm mới. Nó hữu ích với đối tượng cần thời gian khởi động; tùy chọn này dùng trong multi alert. Theo tài liệu cấu hình hiện tại, cơ chế nhóm mới xét các nhóm chưa được thấy trong 24 giờ gần nhất. [New group delay](https://docs.datadoghq.com/monitors/configuration/#new-group-delay)

Nhóm được nhận diện qua những chiều phân nhóm của monitor. Ví dụ:

```text
Truy vấn nhóm theo host:
  host:worker-a
  host:worker-b

Truy vấn nhóm theo service,region:
  service:checkout-worker,region:ap-southeast-1
```

Hai cách phân nhóm có cách nhận biết đối tượng mới khác nhau. Khi thêm một host vào dịch vụ, nhóm `host:worker-new` có thể mới. Nhưng nhóm `service:checkout-worker,region:ap-southeast-1` có thể đã tồn tại trước khi host đó xuất hiện.

### 3.1. Ví dụ worker khởi động

Giả sử một metric gauge minh họa là `learning.worker.busy_pct`, từ 0 đến 100, gửi theo host. Trong môi trường học, worker mới có giai đoạn khởi động khoảng một phút với mức bận cao rồi trở lại mức nền.

```text
Mục tiêu: phát hiện worker bận cao kéo dài trong vận hành.
Nhóm: host.
New group delay thử nghiệm: 120 giây.
Lý do: tránh đánh giá nhóm ngay trong giai đoạn khởi động dự kiến.
```

Đây không phải ngưỡng khuyến nghị chung. Giá trị phải dựa vào đặc điểm khởi động thật và yêu cầu phát hiện sự cố. Nếu khởi động thất bại cũng là một sự cố cần phát hiện sớm, cần tín hiệu phù hợp cho tình huống đó.

Khi thời gian chờ kết thúc, monitor vẫn phải đánh giá theo truy vấn, cửa sổ và các điều kiện còn lại. `new_group_delay` không tự xóa các điểm bất thường đã nằm trong cửa sổ. Vì vậy, không bảo đảm rằng hết thời gian chờ thì mọi ảnh hưởng của startup cũng đã ra khỏi phép tính.
### 3.2. New group delay không trì hoãn toàn bộ monitor

Nếu worker-a đã tồn tại và đang lỗi, sự xuất hiện của worker-b không nên được hiểu là làm mọi nhóm có thêm 120 giây chờ. Ý nghĩa của tùy chọn là xử lý nhóm mới, không tạm dừng toàn bộ monitor mỗi khi có thay đổi hạ tầng.

Cũng không đồng nhất “ứng dụng restart” với “nhóm mới”. Nếu nhóm theo host và hostname không thay đổi, lần restart ứng dụng có thể vẫn nằm trong cùng một nhóm đã được thấy. Ngược lại, nếu nhóm theo pod có tên luôn thay đổi, mỗi lần triển khai có thể tạo nhiều nhóm mới.

Vì vậy, chọn chiều nhóm trước khi chọn thời gian chờ. Nếu mỗi request có một ID mới và được dùng làm nhóm, delay không còn đang giải quyết một giai đoạn khởi động có ý nghĩa. Đó là dấu hiệu cần xem lại thiết kế nhóm.

### 3.3. Không dùng thời gian chờ để bỏ qua lỗi khởi động cần xử lý

Có hai câu hỏi khác nhau:

```text
A. Worker đã sẵn sàng hoạt động nhưng đang sử dụng tài nguyên quá cao?
B. Worker không bao giờ hoàn tất khởi động hoặc không trở nên sẵn sàng?
```

New group delay có thể hỗ trợ giảm nhiễu cho A, nhưng trì hoãn A không tự tạo khả năng phát hiện B. Một dịch vụ có thể cần dữ liệu readiness, trạng thái triển khai hoặc một check khác để quan sát khởi động thất bại.

Ghi rõ điều kiện chấp nhận: “nhóm mới được chờ tối đa bao lâu trong thiết kế cảnh báo này?” và “tín hiệu nào phát hiện việc không khởi động được?”. Như vậy, giảm nhiễu không trở thành một khoảng mù không ai chịu trách nhiệm.

## 4. Require full window: điều kiện để được đánh giá

`require_full_window` áp dụng cho metric monitor và quyết định có cần một cửa sổ dữ liệu được coi là đầy đủ trước khi đánh giá hay không. Tài liệu API hiện tại nêu mặc định là `false` và khuyến nghị không yêu cầu full window với sparse metrics để tránh bỏ qua một số lần đánh giá. [Tùy chọn require_full_window](https://docs.datadoghq.com/monitors/guide/monitor_api_options/#metric-alert-options)

Điều cần phân biệt:

- **Đủ điều kiện đánh giá:** dữ liệu có vượt qua yêu cầu về cửa sổ không?
- **Vi phạm ngưỡng:** phép tính trên dữ liệu có thỏa điều kiện cảnh báo không?

Full window thuộc câu hỏi thứ nhất. Nó không thay `avg` thành `min`, không đếm số lần lỗi liên tiếp và không bảo đảm dữ liệu nói lên đúng mục tiêu nghiệp vụ.

### 4.1. Khi không yêu cầu full window

Monitor có thể đánh giá trên dữ liệu chưa phủ kín toàn cửa sổ, miễn các điều kiện cần thiết khác được đáp ứng. Tài liệu metric monitor mô tả chế độ này có thể đánh giá ngay cả khi chỉ có một điểm trong cửa sổ. [Data window của Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/#data-window)

Điều đó hữu ích khi metric vốn thưa, chẳng hạn một nguồn chỉ tạo điểm khi một sự kiện xảy ra. Tuy nhiên, số điểm ít có thể khiến kết quả nhạy với một quan sát đơn lẻ. Cần kiểm tra ý nghĩa metric và phép tổng hợp thay vì cho rằng đánh giá được thì kết quả luôn ổn định.

Ví dụ đơn giản hóa sau xử lý truy vấn chỉ còn một điểm hợp lệ có giá trị 95 trong cửa sổ. Một phép trung bình trên tập một điểm có kết quả 95. Không yêu cầu full window có thể cho phép đánh giá giá trị đó; nó không có nghĩa đã quan sát thấy 95 trong mọi phút của cửa sổ.

Ngoài ra, `false` không tạo điểm 0 cho phần thiếu dữ liệu. Hành vi nội suy, fill, chuyển đổi count/rate và thiếu dữ liệu thuộc những quyết định khác của truy vấn hoặc monitor. Muốn coi khoảng không phát sinh sự kiện là 0 phải có cơ sở dữ liệu và cấu hình tương ứng.

### 4.2. Quy tắc full window không có nghĩa mọi khoảng đều phải có điểm

Theo tài liệu hiện tại, Datadog chia cửa sổ thành bucket nhỏ hơn. Cửa sổ theo phút dùng bucket 1 phút; cửa sổ theo giờ dùng bucket 10 phút. Cửa sổ được coi là full khi bucket sớm nhất có ít nhất một điểm và tổng số bucket rỗng không quá ba. Nếu không đạt, lần đánh giá bị hủy và trạng thái monitor giữ nguyên. [Quy tắc full window](https://docs.datadoghq.com/monitors/types/metric/#data-window)

Ví dụ suy ra từ quy tắc cho cửa sổ 2 giờ, gồm 12 bucket 10 phút:

| Tình huống | Bucket sớm nhất | Tổng bucket rỗng | Đạt điều kiện full window? |
|---|---|---:|---|
| A | Có dữ liệu | 0 | Có |
| B | Không có dữ liệu | 1 | Không |
| C | Có dữ liệu | 3 | Có |
| D | Có dữ liệu | 4 | Không |

Bảng chỉ đánh giá điều kiện dữ liệu, chưa nói kết quả sẽ Alert hay OK. Nếu tình huống C đạt điều kiện, phép tính và ngưỡng vẫn quyết định trạng thái phù hợp.

Quy tắc trên cũng cho thấy “full” không tương đương “không thiếu một mẫu nào”. Không dùng tên tùy chọn để khẳng định rằng mọi phút, mọi host hoặc mọi request đều đã được quan sát. Điều kiện được áp dụng lên dữ liệu của truy vấn và nhóm tương ứng, theo cơ chế đánh giá của monitor.

### 4.3. Bị bỏ qua không có nghĩa là OK

Nếu một lần đánh giá bị hủy do thiếu điều kiện full window, không có kết luận mới rằng hệ thống bình thường. Monitor có thể giữ trạng thái trước đó. Với dữ liệu thưa, điều này có thể làm một trạng thái cũ tồn tại lâu hơn dự kiến.

Ví dụ:

```text
Lần trước: nhóm đang Alert.
Lần hiện tại: cửa sổ không đạt điều kiện full window.
Không được kết luận: lần hiện tại đã xác nhận nhóm phục hồi.
Cần kiểm tra: evaluation bị bỏ qua, dữ liệu thiếu hay logic missing data khác?
```

Tương tự, một monitor đang OK nhưng không được đánh giá trong các cửa sổ tiếp theo chưa chứng minh dịch vụ tiếp tục khỏe. Kiểm tra dữ liệu nguồn và các lần đánh giá thực tế khi điều tra. [Sparse metrics và trạng thái monitor](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/)

### 4.4. Khi nên cân nhắc yêu cầu full window

Một metric báo đều, có tần suất rõ và phép tính cần đủ độ phủ là ứng viên để cân nhắc. Nhưng vẫn phải kiểm tra khi collector restart, một nhóm mới xuất hiện hoặc nguồn tạm ngắt.

Với metric thưa hoặc backfill không đều, yêu cầu full window có thể làm giảm số lần đánh giá hữu ích. Datadog hướng dẫn cân nhắc `Do not require` cho sparse hoặc delayed metrics, đồng thời điều chỉnh cửa sổ và evaluation delay theo nguyên nhân. [Điều chỉnh đánh giá metric đến trễ hoặc thưa](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/)

Không bật full window như một cách chống mọi cảnh báo sai. Nếu lỗi nằm ở metric bị gửi sai đơn vị, ngưỡng quá thấp hoặc nhóm sai phạm vi, điều kiện về độ phủ dữ liệu không sửa được các vấn đề đó.

## 5. Ba tùy chọn phối hợp nhưng không thay thế cho nhau

Có thể hình dung một lần đánh giá qua các câu hỏi logic sau. Đây là mô hình giải thích, không phải khẳng định thứ tự triển khai nội bộ của Datadog:

```mermaid
flowchart TD
    A[Thời điểm đánh giá T] --> B[Xác định cửa sổ theo W và evaluation delay]
    B --> C[Xác định nhóm thuộc phạm vi]
    C --> D{Nhóm mới còn trong new group delay?}
    D -->|Có| E[Chưa đánh giá nhóm theo tùy chọn này]
    D -->|Không| F{Có yêu cầu full window?}
    F -->|Không| H[Đánh giá dữ liệu hợp lệ theo truy vấn]
    F -->|Có| G{Cửa sổ đạt quy tắc đầy đủ?}
    G -->|Không| I[Bỏ qua lần đánh giá vì điều kiện cửa sổ]
    G -->|Có| H
    H --> J[Đối chiếu ngưỡng và cập nhật trạng thái theo cấu hình]
```

Một metric cloud đến trễ nhưng thuộc nhóm đã hoạt động lâu cần xem evaluation delay; thêm new group delay có thể không tác động vào vấn đề đó.

Một container có dữ liệu gửi rất nhanh nhưng hành vi khởi động khác thường cần xem nhóm mới và startup; lùi cửa sổ của mọi nhóm có thể trì hoãn cả việc phát hiện lỗi trên container đã chạy ổn định.

Một metric chỉ có vài điểm sự kiện trong nhiều giờ cần xem sparse data và full window; delay dữ liệu không tự làm các khoảng không có sự kiện trở thành bucket có dữ liệu.

### 5.1. Không cộng ba giá trị thành một thời gian chờ cố định

Giả sử một cấu hình có window 5 phút, evaluation delay 2 phút và new group delay 2 phút. Không thể kết luận chắc chắn rằng mọi cảnh báo xuất hiện sau đúng 9 phút.

Các câu hỏi cần kiểm tra riêng:

- Nhóm này thực sự mới hay đã tồn tại?
- Sự cố bắt đầu ở đâu trong cửa sổ trượt?
- Điểm bất thường có làm phép tính vượt ngưỡng chưa?
- Dữ liệu đã khả dụng khi monitor đánh giá chưa?
- Cửa sổ có đạt điều kiện full window nếu tùy chọn được bật không?
- Lịch đánh giá và điều kiện khôi phục đang áp dụng thế nào?

Thời gian phát hiện là kết quả của toàn bộ chuỗi này. Cần đo trong tình huống đại diện thay vì dùng một tổng số duy nhất để cam kết thời gian phản ứng.

### 5.2. Ví dụ cấu hình có cả ba trường

Với metric và nhóm đã tồn tại trong môi trường học, một truy vấn minh họa là:

```text
avg(last_5m):avg:learning.worker.busy_pct{env:lab} by {host} > 80
```

Phần options tương ứng có thể được mô tả như sau:

```json
{
  "options": {
    "evaluation_delay": 120,
    "new_group_delay": 120,
    "require_full_window": false
  }
}
```

Đây chỉ là một đoạn cấu hình giải thích, không phải payload tạo monitor hoàn chỉnh. Metric là tên tự đặt, không tự có trong tài khoản. Các giá trị 120 và 80 đều là minh họa; phải chọn theo nguồn dữ liệu, startup và mục tiêu của môi trường thật.

Đọc cấu hình này theo ba ý độc lập: cửa sổ dữ liệu lùi 120 giây; nhóm mới có thời gian chờ riêng; không đặt điều kiện full window trước khi đánh giá metric. Những hành vi khác như thiếu dữ liệu, khôi phục hoặc thông báo vẫn cần được thiết kế.
## 6. Chọn cấu hình theo đặc điểm dữ liệu

Bảng sau là hướng suy luận, không phải bộ giá trị mặc định bắt buộc:

| Đặc điểm quan sát được | Tùy chọn cần xem trước | Điều cần kiểm chứng |
|---|---|---|
| Nhóm cũ, dữ liệu thường tới muộn | Evaluation delay | Điểm timestamp cũ khả dụng sau bao lâu; độ trễ phát hiện có chấp nhận được? |
| Nhóm mới có startup khác trạng thái vận hành | New group delay | Nhóm nào thực sự mới; startup kéo dài bao lâu; ai phát hiện khởi động thất bại? |
| Metric gửi đều và phép tính cần độ phủ ổn định | Require full window | Cửa sổ có đạt quy tắc trong bình thường, restart và mất dữ liệu không? |
| Metric chỉ phát sinh khi có sự kiện | Do not require full window, rồi kiểm tra nghĩa dữ liệu | Không có điểm có nghĩa là không có sự kiện hay nguồn ngừng gửi? |
| Có rollup lớn so với cửa sổ | Rollup, window và delay | Bucket có hoàn tất và có ít nhất một bucket phù hợp để đánh giá không? |
| Dữ liệu có trên dashboard nhưng monitor không đánh giá | Phạm vi, nhóm, thời gian và độ đầy đủ | Dashboard có đang hiển thị tập dữ liệu hoặc phép tính khác không? |
| Cảnh báo biến mất sau khi tăng delay rất lớn | Độ mới dữ liệu và ảnh hưởng bị che | Monitor đang nhìn quá khứ xa đến mức bỏ lỡ yêu cầu phản ứng hiện tại không? |

Có thể có đồng thời nhiều nguyên nhân. Chẳng hạn, một metric cloud vừa tới trễ vừa chỉ phát sinh khi có lỗi. Khi đó, evaluation delay xử lý thời điểm dữ liệu khả dụng; `require_full_window=false` có thể giúp tránh bỏ qua các cửa sổ thưa; chính sách không có điểm vẫn cần được làm rõ riêng.

Không suy ra rằng một nguồn luôn thưa chỉ từ một cửa sổ trống. Có thể nguồn phải gửi đều nhưng đang hỏng. Hợp đồng dữ liệu cần nói rõ có gửi 0 khi không có sự kiện hay không, tần suất dự kiến và nơi nào tạo timestamp.

## 7. Điều tra vì sao monitor đánh giá khác dự kiến

Khi thấy “trên biểu đồ có điểm nhưng monitor không báo” hoặc “đã hết lỗi mà monitor chưa phục hồi”, đi từ nguồn dữ liệu tới điều kiện đánh giá. Không thay cả ba tùy chọn cùng lúc vì sẽ khó biết thay đổi nào có tác dụng.

### Bước 1: Giữ nguyên mốc thời gian và nhóm đang điều tra

Ghi lại một lần đánh giá cụ thể:

```text
Monitor:
Nhóm:
Thời điểm đánh giá và múi giờ:
Window:
Evaluation delay đã lưu:
New group delay đã lưu:
Require full window đã lưu:
Trạng thái trước và sau:
```

Lấy giá trị đã lưu trong monitor, không chỉ giá trị đang được đề xuất ở giao diện chỉnh sửa. Tài liệu cloud metric delay lưu ý giá trị delay gợi ý trong Edit chưa được lưu cho đến khi Save; có thể kiểm tra JSON đã xuất để xác nhận `evaluation_delay`. [Kiểm tra delay được lưu cho cloud metrics](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/)

### Bước 2: Tính đúng cửa sổ dữ liệu

Nếu đánh giá lúc 12:00, window 5 phút và delay 2 phút, đối chiếu khoảng 11:53–11:58. Không chỉ nhìn năm phút kết thúc lúc 12:00 rồi kết luận monitor bỏ qua điểm.

Khi có evaluation delay, thời gian trên đồ thị đánh giá và dữ liệu lịch sử không đối chiếu một-một nếu nhìn cùng vị trí thời gian mà không tính phần dịch. Datadog hướng dẫn chú ý sự khác biệt này khi so sánh history và evaluation graphs. [History và Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/)

Nếu một điểm lỗi vừa xuất hiện sau 11:58, nó chưa nằm trong cửa sổ của lần đánh giá minh họa. Điều đó khác với việc điểm đã nằm trong cửa sổ nhưng chưa khả dụng do ingest trễ.

### Bước 3: Kiểm tra tập nhóm và tuổi nhóm

Đối chiếu những tag đang được dùng trong `group by`. Đối tượng vừa thay hostname hoặc pod name có thể nằm trong nhóm khác. Một tiến trình restart trên cùng nhóm có thể không kích hoạt cơ chế chờ nhóm mới như bạn tưởng.

Ghi “nhóm mới được monitor nhận biết lúc nào” theo thông tin có thể quan sát, thay vì chỉ lấy giờ khởi động máy trong một hệ thống khác làm bằng chứng chắc chắn. Nếu không đủ dữ liệu để biết, đánh dấu đó là phần chưa xác minh.

### Bước 4: Kiểm tra dữ liệu sau truy vấn, không chỉ các điểm nguồn

Filter, nhóm, rollup, phép toán và xử lý khoảng trống đều có thể ảnh hưởng tập điểm được đánh giá. Một dashboard có đường nối liên tục chưa chứng minh nguồn đã gửi đủ mọi điểm thật trong cùng cửa sổ.

Rollup chia dữ liệu thành các bucket thời gian; bucket có thể chưa hoàn tất tại lúc đánh giá. Tài liệu Datadog lưu ý rollup căn theo UNIX time, không nhất thiết theo biên bắt đầu/kết thúc truy vấn, nên rollup và cửa sổ không phù hợp có thể gây No Data. [Rollup và No Data](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/)

Nếu truy vấn dùng công thức chia, kiểm tra cả tử số và mẫu số. Một thành phần chưa tới hoặc không có dữ liệu có thể làm kết quả không hợp lệ dù thành phần còn lại có điểm. Thêm delay có thể giúp khi nguyên nhân là lệch thời điểm đến, nhưng không bảo đảm mẫu số luôn khác 0.

### Bước 5: Xác định có thực sự được đánh giá không

Phân biệt ít nhất ba tình huống:

| Tình huống | Diễn giải |
|---|---|
| Có kết quả đánh giá hợp lệ và không vượt ngưỡng | Lần đó không thỏa điều kiện cảnh báo |
| Lần đánh giá bị bỏ qua do một điều kiện dữ liệu hoặc nhóm | Chưa có kết luận mới từ lần đánh giá ấy |
| Đánh giá xử lý thiếu dữ liệu theo cấu hình | Cần đọc chính sách missing data và trạng thái tương ứng |

Sau đó mới kiểm tra chuyển trạng thái và thông báo. Không nhận được tin nhắn có thể do monitor chưa chuyển trạng thái, bị mute, không có người nhận hoặc đường gửi có vấn đề. Ba tùy chọn thời gian trong bài không phải công cụ sửa mọi sự cố thông báo.

## 8. Hai tình huống đối chiếu

### Tình huống A: cloud metric đến trễ ở nhóm đã tồn tại

Nhóm database-prod đã có từ lâu. Metric có timestamp 10:00 nhưng thường chỉ khả dụng sau đó nhiều phút; monitor dùng cửa sổ gần hiện tại và thường thiếu phần cuối.

Hướng điều tra:

1. Xác minh độ trễ giữa timestamp và thời điểm có thể truy vấn trên nhiều điểm.
2. Xác định nguồn là crawler hay đường thu thập khác.
3. Thử evaluation delay có cơ sở, kiểm tra lại cửa sổ được lùi.
4. Kiểm tra liệu yêu cầu full window có làm bỏ qua cửa sổ vì nguồn vẫn thưa.
5. Đo thời gian phát hiện và khôi phục sau điều chỉnh.

New group delay không phải lựa chọn đầu tiên vì nhóm đã tồn tại. Tăng thời gian chờ cho nhóm mới không giải thích được dữ liệu đến trễ của nhóm cũ.

Kết quả cần ghi không chỉ là “hết No Data”, mà là “monitor đánh giá được dữ liệu đúng cửa sổ và vẫn phát hiện sự cố trong thời gian yêu cầu”.

### Tình huống B: worker mới bận cao trong startup, metric gửi nhanh

Metric từ ứng dụng tới nhanh; mỗi host mới báo mức bận cao ngắn hạn rồi ổn định. Nhóm theo host tạo cảnh báo trong những lần mở rộng quy mô bình thường.

Hướng điều tra:

1. Xác minh giai đoạn startup là bình thường và không làm mất khả năng phục vụ vượt mức chấp nhận.
2. Xem chiều nhóm có tương ứng với đối tượng mới không.
3. Chọn new group delay thử nghiệm phù hợp với startup thực tế.
4. Kiểm tra cửa sổ đánh giá sau delay còn bao nhiêu điểm startup.
5. Kiểm tra worker không bao giờ sẵn sàng được phát hiện bằng cách nào.

Không cần lùi cửa sổ của mọi host chỉ vì host mới khởi động. Nếu thêm evaluation delay lớn cho toàn monitor, lỗi thật của host cũ cũng có thể được phát hiện muộn hơn.

Hai tình huống cho thấy cùng biểu hiện “cảnh báo gây phiền” có thể cần những điều chỉnh hoàn toàn khác. Cần tìm nguyên nhân trước khi tăng thời gian chờ.

## 9. Bài thực hành: đối chiếu dự đoán với đánh giá thực tế

Dùng môi trường học, dữ liệu lịch sử đã có hoặc nguồn mô phỏng được kiểm soát. Bài tập không yêu cầu gây sự cố production, sửa monitor đang bảo vệ hệ thống thật hoặc gửi thử vào kênh trực.

### 9.1. Chuẩn bị một hồ sơ nguồn dữ liệu

Chọn một metric và ghi:

```text
Tên metric và đơn vị:
Loại dữ liệu và cách báo khi không có sự kiện:
Nguồn tạo timestamp:
Tần suất gửi dự kiến:
Độ trễ quan sát được:
Tag dùng để lọc và nhóm:
Startup dự kiến của nhóm mới:
```

Nếu chưa có metric thật, có thể dùng bảng timestamp/giá trị/thời điểm khả dụng để tính trên giấy. Ghi rõ đó là mô phỏng; không coi kết quả tính tay là xác nhận hành vi trong tài khoản Datadog.

### 9.2. Thử riêng evaluation delay

Giữ metric, ngưỡng, cửa sổ, nhóm và các tùy chọn khác không đổi. So sánh delay 0 với một giá trị thử nghiệm đã có lý do.

Với ít nhất ba thời điểm đánh giá, điền:

| Thời điểm đánh giá | Delay | Đầu cửa sổ | Cuối cửa sổ | Điểm đã khả dụng lúc đánh giá | Dự đoán |
|---|---:|---|---|---|---|
| T1 | 0 | T1 − W | T1 | Ghi từ nguồn | Chưa điền |
| T1 | D | T1 − D − W | T1 − D | Ghi từ nguồn | Chưa điền |
| T2 | D | T2 − D − W | T2 − D | Ghi từ nguồn | Chưa điền |

Kiểm tra cả lúc lỗi bắt đầu và sau khi phục hồi. Dùng cùng múi giờ trong toàn bộ bảng.

### 9.3. Thử riêng new group delay

Chọn một nhóm mới và một nhóm đã tồn tại. Dự đoán nhóm nào chịu tác động của tùy chọn; sau đó đối chiếu với dữ liệu và các lần đánh giá có thể quan sát.

Nếu chỉ có dữ liệu lịch sử của nhóm cũ, đừng tự kết luận rằng thay new group delay đã được kiểm chứng. Ghi giới hạn: chưa có nhóm mới đại diện để thử nghiệm.

### 9.4. Thử riêng require full window

Chọn một cửa sổ dữ liệu đều và một cửa sổ có khoảng trống. Với cửa sổ 2 giờ trong mô phỏng, chia thành 12 bucket 10 phút và xác định bucket đầu cùng tổng số bucket rỗng.

So sánh:

- Cửa sổ có đủ điều kiện full window không?
- Nếu đủ điều kiện, phép tính có vượt ngưỡng không?
- Nếu không đủ điều kiện, trạng thái trước đó cần được diễn giải thế nào?
- Khi tắt yêu cầu full window, số điểm còn lại có đủ ý nghĩa cho mục tiêu cảnh báo không?

Trong giao diện, chú ý cách diễn đạt `Require` và `Do not require`. Nếu quản lý cấu hình qua API, đọc lại Boolean đã lưu; đừng suy từ vị trí một checkbox hoặc giá trị bạn nhớ đã chọn trước đó.

### 9.5. Ghi lại quyết định cuối

```text
Vấn đề cần xử lý:
Bằng chứng về dữ liệu trễ / startup / dữ liệu thưa:
Window và phép tổng hợp:
Evaluation delay đã chọn và lý do:
New group delay đã chọn và lý do:
Require full window và lý do:
Cách xử lý thiếu dữ liệu:
Kết quả kiểm tra phát hiện:
Kết quả kiểm tra khôi phục:
Giới hạn hoặc tình huống chưa thử:
```

Đánh giá bài thực hành bằng khả năng giải thích monitor đang nhìn khoảng dữ liệu nào, nhóm nào được đánh giá và vì sao một lần đánh giá có thể bị bỏ qua. Việc chỉ có một thông báo thử nghiệm gửi thành công không kiểm chứng đủ ba điều đó.

## 10. Những nhầm lẫn cần tránh

| Nhận định | Cách hiểu đúng |
|---|---|
| Delay 5 phút nghĩa là kéo dài window thêm 5 phút | Evaluation delay dịch window về quá khứ; độ dài window vẫn là cấu hình riêng |
| New group delay áp dụng sau mọi lần restart | Nó phụ thuộc nhận diện nhóm và việc nhóm có thực sự mới theo cơ chế monitor |
| Hết new group delay thì mọi điểm startup bị bỏ khỏi cửa sổ | Dữ liệu startup vẫn có thể còn trong khoảng được đánh giá |
| Full window nghĩa là mọi điểm phải vượt ngưỡng | Nó là điều kiện dữ liệu để được đánh giá; ngưỡng và phép tổng hợp là phần riêng |
| Full window nghĩa là không thiếu một mẫu nào | Datadog dùng quy tắc bucket cụ thể, không chỉ dựa vào tên tùy chọn |
| Tắt full window nghĩa là tự điền 0 vào chỗ trống | Không; cần xem xử lý dữ liệu thiếu và phép biến đổi riêng |
| Đánh giá bị bỏ qua nghĩa là hệ thống OK | Không có kết luận mới từ lần bị bỏ qua; phải xem trạng thái và dữ liệu |
| Biểu đồ lịch sử có điểm thì monitor trước đó đã thấy điểm | Điểm có thể tới muộn với timestamp cũ |
| Tăng mọi delay luôn làm monitor tốt hơn | Nó có thể làm phát hiện và khôi phục chậm hơn hoặc che khuất khoảng mù |

Chọn evaluation delay theo thời điểm dữ liệu khả dụng, new group delay theo vòng đời nhóm và require full window theo đặc điểm độ phủ metric. Khi ba quyết định có bằng chứng riêng và được kiểm thử cả lúc lỗi lẫn lúc phục hồi, monitor sẽ có hành vi dễ giải thích hơn trong vận hành.