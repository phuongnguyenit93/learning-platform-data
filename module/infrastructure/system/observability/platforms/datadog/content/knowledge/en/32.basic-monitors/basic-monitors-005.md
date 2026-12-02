# Simple alert và multi alert theo nhóm

Một monitor có thể theo dõi nhiều host, queue, region hoặc dịch vụ. Câu hỏi cần trả lời không chỉ là “ngưỡng bao nhiêu?” mà còn là “mỗi đối tượng được đánh giá riêng hay cùng nhau?” và “khi nhiều đối tượng có vấn đề, nhóm vận hành cần một thông báo chung hay các cảnh báo riêng?”.

Datadog dùng simple alert và multi alert để điều khiển mức độ gộp cảnh báo. Hiểu đúng hai cách này giúp phát hiện được sự cố cục bộ mà vẫn giữ số thông báo ở mức có thể xử lý. Điều quan trọng là không nhầm gộp thông báo với thay đổi phép tính trên dữ liệu.

Các tên metric, tên đối tượng, con số và ngưỡng trong bài là ví dụ giả định. Không có thao tác gửi thông báo thật hoặc tạo monitor trong tài khoản từ nội dung bài học này.

## 1. Ba lớp cấu hình cần phân biệt

Trước khi chọn simple hay multi alert, tách ba lớp sau:

| Lớp | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Phạm vi dữ liệu | Dữ liệu nào được đưa vào truy vấn? | Chỉ lấy `env:prod` và `service:checkout-worker` |
| Phân nhóm và tính toán | Mỗi kết quả số đại diện cho đối tượng nào? | Tính kết quả riêng theo `region,queue` |
| Nhóm cảnh báo | Đơn vị nào cần có cảnh báo và thông báo riêng? | Mỗi `region,queue`, chỉ mỗi `region`, hoặc một cảnh báo chung |

Một nhóm truy vấn là một tổ hợp giá trị của các chiều phân nhóm thực sự xuất hiện trong dữ liệu. Ví dụ:

```text
region:ap-southeast-1, queue:payment
region:ap-southeast-1, queue:refund
region:eu-west-1, queue:payment
```

Nếu truy vấn nhóm theo `region` và `queue`, ba tổ hợp trên là ba nhóm khác nhau. Chúng không phải ba monitor cấu hình riêng. Một monitor có thể dùng chung ngưỡng, cửa sổ và thông điệp cho cả ba.

Tag gắn vào đối tượng monitor để quản lý, tìm kiếm hoặc phân công không tự thay thế điều kiện trong truy vấn. Ví dụ, gắn tag quản lý `env:prod` cho monitor không bảo đảm truy vấn đã loại staging. Muốn giới hạn dữ liệu, kiểm tra bộ lọc thực sự của nguồn đang được đánh giá.

Cũng không nhầm `group by` với phép tổng hợp theo thời gian. Trong truy vấn metric, “trung bình của 5 phút gần nhất” nói về cửa sổ thời gian; “theo từng host” nói về những đối tượng có kết quả riêng. Hai quyết định này cùng ảnh hưởng đến điều kiện phát hiện.

## 2. Simple alert và multi alert khác nhau ở đâu?

Simple alert gộp cảnh báo thành một cảnh báo chung. Multi alert có thể tạo cảnh báo riêng cho từng tổ hợp nhóm được chọn. Datadog cũng cho phép giảm số chiều dùng để thông báo trong một truy vấn có nhiều chiều. [Alert aggregation](https://docs.datadoghq.com/monitors/guide/alert_aggregation/)

| Cấu hình | Ý nghĩa cần hiểu |
|---|---|
| Truy vấn không phân nhóm, simple alert | Một kết quả tổng hợp được đánh giá và một cảnh báo chung |
| Truy vấn có nhóm, simple alert | Một cảnh báo chung khi một hoặc nhiều nhóm thỏa điều kiện |
| Truy vấn có nhóm, multi alert theo đủ chiều | Cảnh báo riêng cho từng tổ hợp nhóm vi phạm |
| Truy vấn có nhóm, thông báo theo một tập con chiều | Giữ độ chi tiết truy vấn nhưng gộp cảnh báo theo chiều thông báo đã chọn |

Theo tài liệu cấu hình, truy vấn không có nhóm mặc định dùng simple alert; truy vấn có chiều phân nhóm chuyển sang multi alert. Hãy kiểm tra phần alert aggregation của loại monitor đang dùng, vì cách trình bày trong giao diện có thể khác nhau. [Cấu hình nhóm cảnh báo](https://docs.datadoghq.com/monitors/configuration/#set-alert-aggregation)

“Simple” không có nghĩa là chỉ gửi đúng một tin trong suốt vòng đời monitor. Sau khi khôi phục, một lần vi phạm mới có thể tạo thông báo mới. Cấu hình nhắc lại, chuyển trạng thái, warning hoặc thiếu dữ liệu cũng có thể ảnh hưởng các thông báo được gửi.

“Multi” không có nghĩa mỗi lần đánh giá đều gửi một thông báo mới cho mọi nhóm đang lỗi. Cần phân biệt trạng thái của nhóm, thời điểm chuyển trạng thái và chính sách thông báo. Điều cần thiết kế ở đây là **đơn vị có cảnh báo riêng**, không phải một cam kết về số tin nhắn tuyệt đối.

## 3. Đừng dùng việc bỏ group by để thay thế gộp thông báo

Giả sử đã có custom gauge `learning.worker.busy_pct`, đơn vị phần trăm từ 0 đến 100. Mỗi host báo một giá trị có cùng ý nghĩa và nhịp gửi. Trong cửa sổ minh họa, ba host có giá trị ổn định:

| Host | Giá trị trong ví dụ |
|---|---:|
| worker-a | 95 |
| worker-b | 35 |
| worker-c | 20 |

Ngưỡng minh họa là lớn hơn 80.

### 3.1. Gộp dữ liệu thành trung bình chung

```text
avg(last_5m):avg:learning.worker.busy_pct{env:prod} > 80
```

Trong điều kiện đơn giản hóa của ví dụ, trung bình ba host là 50. Truy vấn không phân nhóm theo host nên đang trả lời câu hỏi về mức trung bình chung. Nó không vượt ngưỡng 80 dù worker-a có giá trị 95.

Kết quả đó có thể đúng với mục tiêu “mức bận trung bình của cả tập worker”, nhưng không đáp ứng yêu cầu “bất kỳ worker nào quá bận đều phải được phát hiện”.

### 3.2. Đánh giá từng host

```text
avg(last_5m):avg:learning.worker.busy_pct{env:prod} by {host} > 80
```

Truy vấn giữ kết quả riêng cho mỗi host. Trong ví dụ, worker-a vi phạm, worker-b và worker-c không vi phạm.

Sau đó có thể chọn:

- Multi alert theo `host` nếu từng host cần cảnh báo riêng.
- Simple alert trên truy vấn có nhóm, khi giao diện và loại monitor hỗ trợ, nếu cần một cảnh báo chung khi có host vi phạm.

Ở lựa chọn thứ hai, không cần biến phép tính thành trung bình toàn đội chỉ để giảm thông báo. Điều kiện “có một host vi phạm” và điều kiện “trung bình mọi host vượt ngưỡng” là hai yêu cầu khác nhau.

### 3.3. Gộp dữ liệu cũng có thể đúng mục tiêu

Không phải mọi truy vấn không phân nhóm đều có nguy cơ sai. Chẳng hạn, mục tiêu là tổng số tác vụ thất bại của toàn dịch vụ trong 5 phút thì tổng hợp các nguồn tương ứng có thể phù hợp. Cần kiểm tra việc đếm và tránh trùng, nhưng không nhất thiết cần cảnh báo riêng từng host.

Một cách kiểm tra ý nghĩa nhanh là viết lại câu hỏi:

```text
A. Có đối tượng nào vượt ngưỡng không?
B. Đại lượng của toàn tập có vượt ngưỡng không?
C. Cần biết riêng đối tượng nào và xử lý độc lập không?
```

Câu A ảnh hưởng cách giữ nhóm và đánh giá; câu B ảnh hưởng phép tổng hợp dữ liệu; câu C ảnh hưởng cách tổ chức cảnh báo. Chúng liên quan nhưng không thay thế cho nhau.

## 4. Ví dụ xuyên suốt: độ sâu queue theo region và queue

Giả sử hệ thống có metric `learning.checkout.queue_depth`, đơn vị là số tác vụ còn chờ. Metric có tag `env`, `region`, `queue`, với một nguồn đo có thẩm quyền cho mỗi queue trong mỗi region.

Truy vấn minh họa:

```text
avg(last_5m):max:learning.checkout.queue_depth{env:prod} by {region,queue} > 500
```

Truy vấn giữ kết quả cho từng cặp `region,queue`. Phép `max:` gộp những series thuộc cùng cặp tại một thời điểm; `avg(last_5m)` tổng hợp theo thời gian. Nếu có nhiều nguồn đo, cần xác minh chúng là bản sao cùng số đo hay những phần công việc khác nhau; phép `max` không tự xử lý mọi kiểu dữ liệu trùng.

Giả sử các kết quả sau đã được tính cho cùng cửa sổ:

| Region | Queue | Kết quả đánh giá | So với ngưỡng 500 |
|---|---|---:|---|
| ap-southeast-1 | payment | 850 | Vi phạm |
| ap-southeast-1 | refund | 720 | Vi phạm |
| eu-west-1 | payment | 630 | Vi phạm |
| eu-west-1 | refund | 140 | Không vi phạm |

Cùng một bảng dữ liệu này có thể được dùng cho các chính sách cảnh báo khác nhau. Lựa chọn phụ thuộc ai nhận việc và cần tách việc xử lý đến mức nào.

### Phương án A: một cảnh báo chung

Nhóm vận hành trung tâm nhận một cảnh báo khi có ít nhất một cặp queue/region vi phạm. Họ mở trạng thái monitor hoặc dashboard để xem toàn bộ nhóm bị ảnh hưởng.

Phương án này phù hợp nếu cùng một nhóm xử lý và hành động đầu tiên là đánh giá sự cố chung. Tuy nhiên, không nên kỳ vọng một thông báo đơn lẻ chứa đầy đủ mọi nhóm đang lỗi. Nội dung cần dẫn người đọc tới danh sách nhóm hoặc nguồn điều tra.

### Phương án B: cảnh báo riêng từng cặp region/queue

Ba tổ hợp đang vi phạm có ba đơn vị cảnh báo riêng. Một queue có thể được xử lý và khôi phục trong khi queue khác còn tồn đọng.

Phương án này hữu ích nếu mỗi queue là một phạm vi xử lý độc lập. Đổi lại, nếu một lỗi dùng chung làm hàng chục queue cùng tăng, nhiều nhóm có thể chuyển trạng thái gần nhau.

### Phương án C: cảnh báo theo region

Giữ truy vấn chi tiết theo `region,queue`, nhưng chỉ chọn `region` làm chiều thông báo. Hai queue vi phạm ở ap-southeast-1 được gộp trong một phạm vi cảnh báo theo region; eu-west-1 là phạm vi khác.

Cách này phù hợp khi đội phụ trách xử lý ở cấp region nhưng cần giữ chi tiết queue để điều tra. Những chiều truy vấn không dùng để gộp thông báo xuất hiện như subgroups trong giao diện. [Notification grouping](https://docs.datadoghq.com/monitors/configuration/#notification-grouping)
## 5. Dùng notify_by để diễn đạt chính sách thông báo

Khi quản lý monitor qua API hoặc công cụ cấu hình, `notify_by` điều khiển độ chi tiết cảnh báo của monitor có phân nhóm. Các chiều trong `notify_by` phải là tập con của những chiều phân nhóm trong truy vấn. Giá trị đặc biệt `["*"]` cấu hình thông báo theo simple alert. [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/)

Với truy vấn nhóm theo `region,queue` ở phần trước, ba đoạn sau minh họa **phần options**, không phải payload tạo monitor đầy đủ:

```json
{
  "options": {
    "notify_by": ["*"]
  }
}
```

Một cảnh báo chung cho các nhóm vi phạm.

```json
{
  "options": {
    "notify_by": ["region", "queue"]
  }
}
```

Cảnh báo riêng cho từng cặp region/queue.

```json
{
  "options": {
    "notify_by": ["region"]
  }
}
```

Cảnh báo ở cấp region, với queue là chiều chi tiết bên dưới.

Không đặt `notify_by: ["host"]` nếu truy vấn chỉ nhóm theo `region,queue`. Có tag `host` trong dữ liệu hoặc trong metadata của monitor chưa làm nó trở thành chiều nhóm hợp lệ của truy vấn. Tương tự, chỉ lọc `env:prod` không có nghĩa `env` đã nằm trong danh sách `group by`.

Dấu `*` ở đây là giá trị đặc biệt của **tùy chọn thông báo**. Nó không phải lệnh xóa bộ lọc truy vấn, không phải yêu cầu lấy toàn bộ môi trường và không thay đổi phép `avg` hoặc `max` trong truy vấn.

Khi sửa monitor hiện có, kiểm tra đồng thời truy vấn, nhóm thông báo và thông điệp. Nếu bỏ `queue` khỏi nhóm thông báo nhưng thông điệp vẫn nói “queue duy nhất đang lỗi là ...”, nội dung có thể trở nên gây hiểu nhầm dù cấu hình được chấp nhận.

## 6. Giữ đúng ý nghĩa tỷ lệ khi đổi cách nhóm

Với metric queue depth, mỗi kết quả là một số tác vụ. Với tỷ lệ lỗi, thay cách tổng hợp còn có thể thay đổi tử số và mẫu số.

Xét một ví dụ riêng về hai queue trong cùng region:

| Queue | Số request lỗi | Tổng request | Tỷ lệ lỗi |
|---|---:|---:|---:|
| payment | 1 | 10 | 10% |
| refund | 9 | 990 | Khoảng 0,91% |

Tỷ lệ lỗi toàn region là:

```text
(1 + 9) / (10 + 990) × 100 = 1%
```

Trung bình hai tỷ lệ theo queue là khoảng 5,45%. Đó là một phép tính khác vì hai queue được cho trọng số bằng nhau dù lưu lượng chênh lệch lớn.

Với ngưỡng minh họa 5%:

- Theo từng queue, payment vượt ngưỡng.
- Theo tỷ lệ tổng request của region, kết quả 1% không vượt ngưỡng.
- Giữ đánh giá từng queue nhưng gộp thông báo theo region vẫn nhằm phát hiện queue vi phạm trong region đó; nó không tự biến phép tính thành tỷ lệ lỗi toàn region.

Cần xác định rõ mục tiêu:

```text
A. Phát hiện bất kỳ queue nào có tỷ lệ lỗi cao.
B. Phát hiện tỷ lệ lỗi của mọi request cộng lại trong region cao.
```

Nếu mục tiêu là A, giữ tập nhóm cần thiết và chọn mức thông báo phù hợp. Nếu mục tiêu là B, thiết kế tử số và mẫu số cho toàn region. Không đổi `notify_by` rồi cho rằng ý nghĩa tỷ lệ đã thay đổi theo.

Khi monitor dùng nhiều truy vấn hoặc công thức, kiểm tra các thành phần có cùng bộ lọc, nhóm, đơn vị và cửa sổ phù hợp. Một tử số theo region/queue chia cho mẫu số toàn dịch vụ cần có lý do rõ ràng; đó không mặc nhiên là tỷ lệ lỗi của từng queue.

## 7. Chọn chiều nhóm theo đơn vị có thể xử lý

Một chiều nhóm hữu ích khi kết quả của nó tương ứng với đối tượng có thể xác định và hành động. Những lựa chọn thường gặp gồm dịch vụ, region, cluster, queue hoặc host; lựa chọn đúng phụ thuộc kiến trúc và cách phân công.

| Chiều dự kiến | Khi có ích | Điểm cần cân nhắc |
|---|---|---|
| service | Nhóm xử lý theo dịch vụ | Tag phải có trên nguồn dữ liệu thực tế |
| region | Cần nhận biết ảnh hưởng theo khu vực | Có thể gộp nhiều đối tượng có hành vi khác nhau |
| queue | Queue là đơn vị xử lý độc lập | Tên queue cần ổn định và hữu hạn |
| host | Có thể can thiệp từng máy | Autoscaling có thể làm nhóm xuất hiện, biến mất liên tục |
| pod hoặc container | Điều tra tài nguyên ngắn hạn | Độ biến động lớn; chưa chắc phù hợp để thông báo khẩn cấp riêng |
| request ID hoặc trace ID | Lần theo một bản ghi cụ thể | Thường quá ngắn hạn và quá nhiều giá trị để làm nhóm cảnh báo liên tục |

Một monitor theo host có thể thay cho nhiều monitor giống nhau chỉ khác tên host. Điều này giữ ngưỡng và thông điệp nhất quán khi số host thay đổi. Tuy vậy, chỉ gom các đối tượng thực sự có cùng mục tiêu, ngưỡng và cách phản ứng. Hai dịch vụ có giới hạn hoàn toàn khác nhau không nhất thiết nên dùng chung một monitor chỉ để giảm số cấu hình. [Thực hành dùng multi alert](https://docs.datadoghq.com/monitors/guide/monitor_best_practices/)

### 7.1. Ước lượng số nhóm trước khi lưu

Nếu có 2 region, 20 queue và 10 shard, tối đa có thể có 400 tổ hợp nếu mọi tổ hợp đều tồn tại. Số nhóm thực tế phụ thuộc các tổ hợp được gửi, không chỉ tích số giá trị của từng tag.

Cần xem cả:

- Số nhóm đang có dữ liệu ở một thời điểm.
- Số nhóm mới xuất hiện trong một ngày.
- Số nhóm có thể cùng vi phạm trong một sự cố phụ thuộc dùng chung.
- Số phạm vi cảnh báo sau khi gộp theo `notify_by`.

Giữ 400 nhóm đánh giá nhưng thông báo theo 2 region có thể giảm số đơn vị cảnh báo, song không xóa nhu cầu hiểu 400 nhóm dữ liệu. Nếu 400 nhóm là do ID ngắn hạn không cần thiết, cần sửa thiết kế nhóm thay vì chỉ gộp thông báo.

### 7.2. Thiếu tag có thể làm mất đối tượng cần theo dõi

Nếu truy vấn cần `region` và `queue`, kiểm tra nguồn gửi có đủ cả hai. Với metric monitor, các nhóm `N/A` do thiếu tag không được đưa vào monitor như trong một số biểu đồ dashboard. Có dữ liệu trên dashboard chưa bảo đảm monitor đang đánh giá đủ cùng những đối tượng đó. [Khắc phục thiếu tag và No Data](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/)

Ví dụ, một collector mới gửi queue depth nhưng quên tag `region`. Việc thêm `region` vào `group by` để tăng chi tiết có thể làm số nhóm quan sát được giảm ngoài ý muốn. Trước khi kết luận hệ thống đã khỏe hơn, đối chiếu tập đối tượng dự kiến với các nhóm thực sự xuất hiện.

Nhóm chưa từng gửi dữ liệu cũng khác nhóm đã báo rồi ngừng. Monitor dựa trên dữ liệu quan sát không tự biết mọi giá trị queue mà tổ chức dự định phải có. Nếu cần phát hiện thiếu một tập đối tượng cố định, cần có danh mục hoặc tín hiệu kỳ vọng tương ứng để kiểm tra độ bao phủ.

### 7.3. Giới hạn nhóm khác nhau theo loại monitor

Không áp một con số giới hạn cho mọi loại monitor. Logs monitor có cơ chế top values và giới hạn nhóm phụ thuộc cấu hình phân nhóm; khi thêm nhiều chiều, không được mặc định mọi tổ hợp đều được đánh giá. [Group by trong Log Monitor](https://docs.datadoghq.com/monitors/types/log/#define-the-search-query)

Ví dụ, cần bảo vệ một queue ít lưu lượng nhưng quan trọng. Nếu truy vấn chỉ chọn những nhóm đứng đầu theo lượng log, queue đó có thể không nằm trong tập quan sát ở một thời điểm. Xem trước những nhóm được trả về và cân nhắc tách phạm vi rõ cho đối tượng quan trọng, thay vì chỉ tin vào tổng số kết quả lớn.

## 8. Theo dõi chuyển trạng thái ở đúng cấp nhóm

Một monitor có thể đang ở trạng thái cảnh báo vì một phần các nhóm vi phạm. Đọc mỗi dòng tổng quan “Alert” chưa đủ để biết mọi host hoặc queue đều có vấn đề.

Với multi alert, theo dõi từng nhóm cảnh báo. Với simple alert, trạng thái được theo dõi ở một nhóm chung. Kết quả đánh giá và trạng thái monitor cũng không phải luôn là cùng một khái niệm, nhất là khi thiếu dữ liệu hoặc có tùy chọn khôi phục. [Cách Datadog theo dõi trạng thái monitor](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/)

Xét diễn tiến giả định chỉ có hai queue, cùng một region. Bảng mô tả cách suy luận về phạm vi xử lý, không dự đoán số thông báo thật khi có renotify, warning, downtime hoặc missing data:

| Mốc | payment | refund | Điều cần hiểu |
|---|---|---|---|
| T0 | Bình thường | Bình thường | Chưa có vi phạm ở hai nhóm |
| T1 | Vi phạm | Bình thường | Có một nhóm cần xử lý |
| T2 | Vi phạm | Vi phạm | Số nhóm bị ảnh hưởng tăng; simple alert vẫn là một phạm vi chung |
| T3 | Bình thường | Vi phạm | payment phục hồi không chứng minh refund đã phục hồi |
| T4 | Bình thường | Bình thường | Kiểm tra điều kiện khôi phục của phạm vi cảnh báo đã chọn |

Nếu chọn multi alert theo `region,queue`, người trực có thể theo dõi riêng vòng đời xử lý của payment và refund. Nếu chọn theo `region`, họ cần xem các subgroup để biết queue nào còn ảnh hưởng. Nếu chọn simple alert, thông báo chung cần dẫn tới danh sách nhóm để tránh kết luận “mọi thứ đã ổn” từ một đối tượng vừa hồi phục.

Khi kiểm tra trạng thái, giữ cùng cửa sổ và nhóm với sự kiện đang điều tra. Trang trạng thái monitor có các chế độ xem dữ liệu đánh giá, dữ liệu nguồn và chuyển trạng thái để hỗ trợ đối chiếu. [Monitor Status Page](https://docs.datadoghq.com/monitors/status/status_page/)

Một đối tượng biến mất khỏi danh sách nhóm không tự chứng minh đã sửa xong. Nó có thể ngừng gửi và bị loại khỏi trạng thái sau thời gian lưu nhóm. Ghi rõ đang quan sát “có dữ liệu bình thường”, “không có dữ liệu” hay “không còn được theo dõi trong danh sách hiện tại”.
## 9. Nhóm mới, nhóm mất dữ liệu và nhắc lại cảnh báo

Các hệ thống autoscaling tạo và hủy đối tượng thường xuyên. Nếu phân nhóm theo host, pod hoặc container, cần xem hành vi của nhóm mới và nhóm ngừng báo dữ liệu trước khi đưa monitor vào sử dụng.

### 9.1. New group delay

`new_group_delay` cho phép chờ trước khi cảnh báo với nhóm mới, chẳng hạn để ứng dụng có thời gian khởi động. Đây là tùy chọn theo nhóm; nó khác `evaluation_delay`, vốn dịch khoảng thời gian dữ liệu được đánh giá về trước. [Các tùy chọn delay của monitor](https://docs.datadoghq.com/monitors/guide/monitor_api_options/)

Ví dụ, một worker mới có thể tăng mức bận trong giai đoạn khởi động. Nếu hiện tượng đó bình thường và không gây ảnh hưởng, một khoảng chờ phù hợp có thể giảm cảnh báo không có ích. Nhưng nếu mỗi lần lỗi lại tạo ra một host mới, delay quá dài có thể làm giảm khả năng phát hiện những lỗi tồn tại ngắn.

Đừng đổi chiều nhóm liên tục rồi đánh giá chất lượng monitor chỉ qua việc “hết thông báo”. Kiểm tra nhóm nào đã thành nhóm mới, nhóm nào không còn có dữ liệu và những đối tượng nào chưa được đánh giá như trước.

### 9.2. Group retention không phải thời gian giữ metric

Group retention nói về việc giữ nhóm trong trạng thái monitor sau khi nhóm ngừng báo dữ liệu; nó không phải retention của metrics, logs hay traces. Khả năng tùy chỉnh phụ thuộc loại monitor và lựa chọn missing data. [Group retention time](https://docs.datadoghq.com/monitors/configuration/#group-retention-time)

Nếu một queue biến mất khỏi nguồn, cần biết đó là thay đổi hợp lệ hay mất telemetry. Việc nhóm còn hiển thị, bị gỡ khỏi trạng thái hoặc được tự khôi phục phải được diễn giải theo cấu hình thực tế. Không dùng việc dọn nhóm khỏi giao diện như bằng chứng rằng công việc trong queue đã được xử lý xong.

### 9.3. Renotify là quyết định khác với simple hay multi

Renotify điều khiển việc nhắc lại khi cảnh báo chưa được giải quyết. Vì vậy, giảm số nhóm thông báo không tự loại bỏ mọi tin lặp; một cảnh báo chung vẫn có thể được nhắc lại theo cấu hình. [Tùy chọn renotify](https://docs.datadoghq.com/monitors/guide/monitor_api_options/)

Hãy thiết kế theo nhu cầu phản ứng: nhóm nào cần cảnh báo riêng, khi nào cần nhắc lại và ai chịu trách nhiệm. Nếu không có ai có thể hành động theo queue, tạo hàng trăm đơn vị cảnh báo queue rồi nhắc lại thường xuyên sẽ không giúp giải quyết sự cố nhanh hơn.

## 10. Nội dung thông báo phải khớp với nhóm cảnh báo

Với multi alert, thông báo nên cho biết đối tượng nào đang vi phạm và bước kiểm tra tiếp theo. Biến tag/thuộc tính lấy ngữ cảnh từ nhóm đã cấu hình; hãy dùng danh sách biến được giao diện cung cấp và kiểm tra giá trị thực tế. [Biến thông báo của Datadog](https://docs.datadoghq.com/monitors/notify/variables/)

### 10.1. Thông điệp cho từng region/queue

Giả sử truy vấn và nhóm thông báo đều giữ `region,queue`, có thể dùng mẫu minh họa:

```text
{{#is_alert}}
Queue {{queue.name}} tại {{region.name}} đang có backlog vượt điều kiện.

Kiểm tra:
- Tốc độ đưa công việc vào và tốc độ consumer xử lý.
- Tuổi công việc cũ nhất và lỗi consumer.
- Các phụ thuộc liên quan trong cùng cửa sổ.
{{/is_alert}}

{{#is_recovery}}
Phạm vi queue {{queue.name}} tại {{region.name}} đã chuyển sang khôi phục
trong monitor này. Xem lại cửa sổ dữ liệu và công việc còn chờ.
{{/is_recovery}}
```

Mẫu không chứa địa chỉ người nhận hoặc liên kết giả. Trong cấu hình thật, thêm runbook và dashboard của nhóm khi đã có. Các điều kiện message không thay thế việc cấu hình threshold, missing data hoặc định tuyến thông báo.

### 10.2. Thông điệp khi chỉ thông báo theo region

Nếu chỉ giữ `region` làm nhóm cảnh báo, dùng cách diễn đạt phù hợp:

```text
Một hoặc nhiều queue tại {{region.name}} đang vi phạm điều kiện backlog.
Mở trạng thái monitor để xem subgroup queue đang ảnh hưởng.
Đánh giá phạm vi chung của region trước khi xử lý từng queue.
```

Không viết “queue duy nhất đang lỗi” trong thông báo gộp. Cũng không hứa luôn hiển thị một queue cụ thể nếu ngữ cảnh hiện tại đại diện cho nhiều queue. Muốn liệt kê đầy đủ nhóm ảnh hưởng, kiểm tra trang trạng thái thay vì suy luận từ một giá trị được render trong tin nhắn.

Với simple alert toàn phạm vi, thông điệp có thể là “Có nhóm queue/region vi phạm; xem danh sách nhóm và cửa sổ đánh giá”. Người nhận phải biết đây là thông báo tổng hợp, không phải khẳng định tất cả đối tượng đều đang lỗi.

### 10.3. Kiểm tra cả thông báo khôi phục và thiếu dữ liệu

Một message đẹp ở trạng thái Alert chưa đủ. Nếu monitor khôi phục khi không có dữ liệu phù hợp, phần dữ liệu kèm thông báo có thể khác lúc cảnh báo. Kiểm tra biến nhóm và cách diễn đạt ở cả recovery; tài liệu Datadog lưu ý các message khôi phục do thiếu dữ liệu không chứa cùng dữ liệu sự kiện như lúc có bản ghi. [Biến nhóm và recovery](https://docs.datadoghq.com/monitors/notify/variables/#attribute-and-tag-variables)

Không dùng một thông báo “đã khôi phục” để khẳng định đã xác minh nguyên nhân gốc. Nó chỉ phản ánh trạng thái theo logic monitor và cấu hình đã chọn. Người vận hành vẫn cần kiểm tra ảnh hưởng thực tế và dữ liệu hỗ trợ.

## 11. Chọn mức gộp theo câu hỏi và người xử lý

Có thể quyết định qua ba câu hỏi tuần tự:

1. **Cần giữ kết quả riêng đến mức nào để không bỏ sót ảnh hưởng?** Câu này quyết định nhóm truy vấn.
2. **Những đối tượng nào cần được xử lý độc lập?** Câu này giúp chọn nhóm cảnh báo.
3. **Người nhận cần chi tiết gì để bắt đầu hành động?** Câu này quyết định thông điệp và liên kết điều tra.

| Tình huống | Cách cân nhắc |
|---|---|
| Nhiều queue cùng đội phụ trách, hành động đầu tiên giống nhau | Giữ nhóm đánh giá nếu cần, gộp thông báo chung hoặc theo region |
| Mỗi queue có đội phụ trách và vòng đời xử lý riêng | Multi alert theo queue cùng chiều nhận diện cần thiết |
| Sự cố cục bộ phải phát hiện dù lưu lượng nhỏ | Tránh chỉ dựa vào số tổng hoặc trung bình toàn tập |
| Nhóm là ID ngắn hạn, nhiều giá trị | Xem lại thiết kế nhóm trước khi chỉnh renotify |
| Các đối tượng có ngưỡng hoặc quy trình hoàn toàn khác | Cân nhắc các monitor riêng với phạm vi và mục tiêu rõ |
| Cần theo dõi một region độc lập | Lọc hoặc nhóm theo region; giữ các chiều chi tiết thật sự cần |

Simple alert phù hợp khi một phạm vi chung có thể đại diện cho công việc vận hành. Multi alert phù hợp khi cần phân biệt và xử lý riêng những nhóm có cùng logic đánh giá. Chọn đúng mức chi tiết giúp thông báo ít hơn mà vẫn giữ bằng chứng cần thiết.

Ví dụ, khi cùng một phụ thuộc làm mười queue cùng backlog, gộp theo region có thể phù hợp với cách phối hợp xử lý. Nhưng nếu một queue chứa tác vụ có thời hạn riêng rất nghiêm ngặt, nó có thể cần một monitor hoặc chính sách riêng. Không dùng một cấu hình chung để che mất khác biệt quan trọng của nghiệp vụ.

## 12. Thực hành với cùng dữ liệu và ba cách thông báo

Thực hành trong môi trường học với metric đã có hoặc dữ liệu mô phỏng được chuẩn bị trước. Không cần gây lỗi production hoặc gửi cảnh báo vào kênh trực thật.

### Bước 1: Xác định hợp đồng dữ liệu

Dùng một metric gauge có các tag ổn định như `env`, `region`, `queue`. Ghi rõ:

```text
Metric thực tế:
Đơn vị:
Nguồn có thẩm quyền cho mỗi đối tượng:
Tag bắt buộc:
Tập region/queue dự kiến:
Tần suất gửi và độ trễ quan sát được:
```

Nếu dùng tên metric minh họa của bài, phải tự có nguồn tạo metric đó trong môi trường thực hành; chỉ dán truy vấn không làm dữ liệu xuất hiện.

### Bước 2: Cố định ý nghĩa truy vấn

Chọn phạm vi, cửa sổ, phép tổng hợp và nhóm theo `region,queue`. Dùng một cửa sổ có nhóm bình thường và nhóm vi phạm, hoặc chuẩn bị một bảng kết quả mô phỏng tương tự phần 4.

Ghi số nhóm thực sự xuất hiện. Đối chiếu với đối tượng dự kiến, bao gồm trường hợp thiếu tag. Chưa xác nhận độ bao phủ thì chưa dùng số “không có cảnh báo” để kết luận hệ thống bình thường.

### Bước 3: So sánh ba chính sách

Giữ truy vấn không đổi, lần lượt mô tả hoặc thử trong monitor học tập:

| Chính sách | Đơn vị cảnh báo dự kiến với dữ liệu phần 4 |
|---|---|
| Simple alert | Một phạm vi chung có vi phạm |
| Multi alert theo region/queue | Ba tổ hợp vi phạm có đơn vị cảnh báo riêng |
| Multi alert theo region | Hai region có phạm vi cảnh báo; queue vẫn là chi tiết điều tra |

Đây là số **đơn vị cảnh báo theo dữ liệu minh họa**, không phải số tin nhắn phải xuất hiện trong mọi lần kiểm thử. Khi thử thông báo thật trong môi trường đã thống nhất, ghi cả trạng thái ban đầu, chuyển trạng thái, renotify và các điều kiện mute/downtime liên quan.

### Bước 4: Kiểm tra phục hồi từng phần

Dùng lịch sử hoặc dữ liệu mô phỏng để kiểm tra tình huống một queue trở lại bình thường còn queue khác vẫn vi phạm. Trả lời:

- Phạm vi nào đã phục hồi?
- Phạm vi nào còn cần xử lý?
- Thông điệp có diễn đạt đúng mức gộp hiện tại không?
- Người đọc có tìm được các subgroup đang ảnh hưởng không?

Một lần gửi test message thành công chỉ xác minh đường gửi và nội dung ở một mức nhất định. Nó chưa chứng minh monitor đánh giá đúng mọi nhóm hoặc khôi phục đúng theo dữ liệu.

### Bước 5: Kiểm tra thay đổi nhóm

Thử phân tích ba tình huống bổ sung trong môi trường học:

1. Một nhóm mới xuất hiện và đang trong giai đoạn khởi động.
2. Một nhóm đã có ngừng gửi dữ liệu.
3. Một nguồn gửi thiếu một tag bắt buộc.

Ghi monitor dự kiến xử lý thế nào và quan sát thực tế nếu có thể kiểm thử. Nếu chỉ mô phỏng trên giấy, đánh dấu đó là dự đoán chưa kiểm chứng, không ghi thành kết quả đã đo từ Datadog.

### Bước 6: Lưu quyết định vận hành

```text
Câu hỏi cần phát hiện:
Phạm vi dữ liệu:
Nhóm truy vấn:
Phép tổng hợp và cửa sổ:
Nhóm cảnh báo / notify_by:
Lý do cần mức gộp này:
Biến thông báo đã kiểm tra:
Cách xử lý nhóm mới và thiếu dữ liệu:
Người nhận và hành động đầu tiên, nếu đã thống nhất:
Giới hạn độ bao phủ và số nhóm:
Kết quả kiểm thử theo từng tình huống:
```

## 13. Những dấu hiệu cho thấy cần xem lại cách nhóm

| Dấu hiệu | Điểm cần kiểm tra trước |
|---|---|
| Một host rất xấu nhưng monitor tổng vẫn bình thường | Truy vấn có đang lấy trung bình toàn tập thay vì đánh giá từng host? |
| Có nhiều thông báo gần giống nhau | Chiều thông báo có quá chi tiết so với cách xử lý? |
| Tăng group by thì một số đối tượng biến mất | Nguồn có thiếu tag, bị giới hạn nhóm hoặc không còn khớp bộ lọc? |
| Một nhóm phục hồi nhưng sự cố chưa hết | Đang xem trạng thái nhóm con hay cả phạm vi gộp? |
| Không thấy nhóm nào dù dashboard có dữ liệu | Cùng bộ lọc, thời gian và tag bắt buộc chưa; có nhóm N/A không? |
| Tin nhắn hiển thị thiếu tên queue | Biến có phù hợp với nhóm cảnh báo và ngữ cảnh chuyển trạng thái không? |
| Chuyển sang simple vẫn còn tin lặp | Kiểm tra renotify, chuyển trạng thái và các monitor trùng mục tiêu |
| Giảm số chiều mà kết quả số thay đổi | Đã thay nhóm truy vấn thay vì chỉ thay nhóm thông báo? |

Một cấu hình tốt giữ được đúng đơn vị đánh giá và gửi thông tin ở mức người nhận có thể hành động. Hãy bắt đầu từ ý nghĩa dữ liệu, giữ các nhóm cần thiết để phát hiện ảnh hưởng, rồi chọn simple hoặc multi alert cùng mức gộp thông báo phù hợp. Khi cần giảm tiếng ồn, kiểm tra ba lớp cấu hình riêng để tránh làm mất khả năng phát hiện sự cố cục bộ.