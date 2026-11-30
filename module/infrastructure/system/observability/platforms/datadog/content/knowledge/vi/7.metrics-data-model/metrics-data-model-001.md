# Metric name, điểm dữ liệu, timestamp, tags và chuỗi thời gian

Một biểu đồ metrics không chỉ là danh sách các con số. Mỗi giá trị cần có đại lượng, thời gian và ngữ cảnh để biết nó mô tả điều gì. Trong Datadog, tên metric giúp nhận diện đại lượng; timestamp đặt dữ liệu trên trục thời gian; tags và thông tin nguồn phân biệt những chuỗi thuộc các phạm vi khác nhau.

Hiểu mô hình này giúp viết truy vấn đúng, giải thích vì sao một metric có nhiều đường, nhận ra dữ liệu thiếu và kiểm soát cardinality. Đây cũng là nền tảng để xây dashboard hoặc monitor có ý nghĩa vận hành.

Bài học dùng metric `shop.queue.depth`, biểu diễn số công việc đang chờ trong hàng đợi, làm ví dụ. Các số và nguồn đều là minh họa.

## 1. Năm thành phần của một phép đo

Có thể mô tả một phép đo như sau:

```text
Metric name: shop.queue.depth
Source: worker-host-a
Timestamp: 2026-11-29T03:00:00Z
Value: 7
Tags:
  env:prod
  service:checkout-api
  region:ap-southeast-1
  queue:payment
Meaning: số công việc đang chờ tại thời điểm nguồn đo
Unit: job
Type: gauge
```

| Thành phần | Vai trò |
| --- | --- |
| Metric name | Nhận diện đại lượng cần quan sát |
| Value | Giá trị số của phép đo hoặc phép tổng hợp nguồn |
| Timestamp | Đặt giá trị vào thời gian |
| Tags | Mô tả các chiều phân loại của dữ liệu |
| Source/context | Giúp phân biệt tài nguyên hoặc nguồn phát trong mô hình thu thập |

Kiểu metric và đơn vị giúp diễn giải giá trị. Số `7` có nghĩa khác nhau nếu là 7 job đang chờ, 7 request trong một khoảng hay 7 mili giây.

Không phải mọi loại metric đều được lưu và xử lý như một scalar đơn giản. Dữ liệu phân bố có thể giữ thông tin tổng hợp của nhiều quan sát theo cơ chế riêng. Mô hình điểm và chuỗi trong bài trước hết giúp hiểu các metric scalar thông dụng, sau đó cần kết hợp với kiểu dữ liệu cụ thể.

## 2. Metric name: tên của đại lượng

### 2.1. Một tên cần có nghĩa ổn định

`shop.queue.depth` trả lời “đang đo đại lượng nào”, không trả lời toàn bộ “đo ở đâu”. Phần môi trường, service, region và queue có thể nằm trong tags.

Hợp đồng tên metric cần mô tả:

```text
Tên: shop.queue.depth
Ý nghĩa: số công việc đang chờ
Loại: gauge
Đơn vị: job
Phạm vi nguồn: một hàng đợi theo thiết kế thu thập
```

Nếu một lần gửi là số công việc đang chờ, lần khác là số công việc đã xử lý từ lúc khởi động, cùng tên đó sẽ chứa hai ý nghĩa không tương thích.

### 2.2. Tách danh tính đại lượng khỏi giá trị biến động

Một cách tổ chức có cấu trúc:

```text
shop.queue.depth
shop.queue.oldest_job_age
shop.checkout.requests
```

Có thể dùng quy ước tên bằng chữ, số, dấu chấm và gạch dưới phù hợp với đường thu thập. Cần kiểm tra quy tắc tên và chuẩn hóa thực tế được Datadog hỗ trợ.

Không nối mỗi request ID, customer ID hoặc timestamp vào tên metric. Những giá trị riêng lẻ sẽ tạo nhiều tên không có lợi cho truy vấn tổng hợp và làm số lượng metric khó quản lý.

### 2.3. Tên giống nhau chưa chứng minh cùng đơn vị

Hai nguồn cùng phát `shop.request.duration` nhưng một nguồn gửi giây, nguồn kia gửi mili giây sẽ tạo dữ liệu khó diễn giải. Nếu các nguồn cùng một ngữ cảnh, vấn đề còn khó thấy hơn vì các giá trị có thể nằm trên cùng chuỗi.

Thống nhất đơn vị tại hợp đồng nguồn. Thay nhãn hiển thị đơn vị không tự chuyển đổi các số đã được gửi.

### 2.4. Đổi tên tạo ra danh tính mới

Nếu chuyển từ `shop.queue.depth` sang `shop.queue.pending_jobs`, các truy vấn và monitor theo tên cũ không tự hiểu đây là cùng đại lượng.

Khi đổi tên, cần kế hoạch chuyển cấu hình và cách đọc lịch sử. Không mặc định dữ liệu cũ sẽ được đổi tên hồi tố chỉ vì ứng dụng đã phát tên mới.

## 3. Điểm dữ liệu: giá trị gắn với thời gian

Với một metric scalar, có thể hình dung điểm dữ liệu là:

```text
(timestamp, value)
```

Ví dụ:

```text
(03:00:00Z, 7)
(03:00:10Z, 2)
(03:00:20Z, 9)
```

Ba điểm này thuộc cùng một chuỗi nếu tên metric, nguồn và ngữ cảnh nhận diện của chúng không đổi.

### 3.1. Một điểm không nhất thiết là một sự kiện

Giá trị CPU có thể là một thống kê trên một khoảng đo. Một count có thể đếm nhiều sự kiện trong khoảng. Một điểm phân bố có thể đại diện nhiều giá trị quan sát.

Vì vậy, đếm số điểm trên biểu đồ không cho ra số request. Mỗi loại dữ liệu cần có hợp đồng về cách hình thành giá trị.

| Ví dụ giá trị | Ý nghĩa cần biết |
| --- | --- |
| Gauge `7` | Trạng thái đo được, như 7 job đang chờ |
| Count `20` trong một khoảng | Có 20 lần xảy ra theo định nghĩa nguồn |
| Rate `2` request/giây | Tốc độ đã được chuẩn hóa theo thời gian |
| Giá trị percentile | Một thống kê của phân bố được xác định |

Không chia một rate cho thời gian thêm lần nữa chỉ vì nó xuất hiện ở một điểm có timestamp. Tương tự, không coi một count của cả khoảng là giá trị mỗi giây nếu chưa có phép chuyển phù hợp.

### 3.2. Giá trị 0 là dữ liệu có nghĩa

Với queue depth, giá trị 0 nói rằng nguồn đã đo và thấy không có công việc chờ theo phạm vi của nó.

Không có điểm mới có thể là nguồn ngừng, đường thu thập lỗi, không phát dữ liệu hoặc chính sách nguồn chỉ gửi trong một số điều kiện. Nó không tự mang nghĩa hàng đợi trống.

### 3.3. Giá trị không hợp lệ cần được xử lý tại nguồn

Dữ liệu thiếu, chuỗi không phải số hoặc các giá trị không hữu hạn không nên được biến thành 0 một cách tùy ý. Hành vi chấp nhận hoặc loại dữ liệu phụ thuộc đường tiếp nhận, nhưng nguồn phải có chính sách rõ.

Một custom check không đọc được queue nên báo vấn đề thu thập thay vì gửi gauge 0 để làm biểu đồ có điểm. Metric khỏe giả nguy hiểm hơn một khoảng trống được nhận diện đúng.

## 4. Timestamp: đặt dữ liệu vào đúng thời điểm

### 4.1. Thời điểm đo và thời điểm đến khác nhau

Một phép đo có thể trải qua:

```text
Thời điểm nguồn đo
  → thời điểm Agent đọc hoặc nhận
  → thời điểm được gửi
  → thời điểm Datadog tiếp nhận
  → thời điểm có thể truy vấn
```

Timestamp của dữ liệu và thời điểm dữ liệu xuất hiện trong giao diện có thể khác. Retry hoặc backlog có thể làm dữ liệu đến muộn.

Khi so sánh với logs, traces hoặc sự kiện deploy, cần biết nguồn timestamp và mức độ tin cậy của đồng hồ.

### 4.2. Dùng thời gian không mơ hồ

Dạng ISO 8601 có chỉ rõ UTC hoặc offset giúp trao đổi rõ ràng:

```text
2026-11-29T03:00:00Z
2026-11-29T10:00:00+07:00
```

Hai cách viết trên biểu diễn cùng một thời điểm. Giao diện có thể hiển thị theo múi giờ của người dùng mà không làm thay đổi thời điểm thực.

Một API hoặc thư viện có thể yêu cầu Unix timestamp với đơn vị riêng. Nhầm giây với mili giây làm số timestamp lệch hệ số 1.000. Phải dùng định dạng và đơn vị mà đường tiếp nhận yêu cầu.

### 4.3. Đồng hồ lệch làm dữ liệu khó tìm

Nếu nguồn đặt timestamp vào tương lai hoặc quá khứ ngoài dự kiến, dữ liệu có thể nằm ngoài cửa sổ truy vấn hoặc bị đường tiếp nhận từ chối theo giới hạn tương ứng.

Không mặc định mọi API metrics cho phép gửi lại dữ liệu lịch sử tùy ý. Khả năng backfill và giới hạn timestamp phụ thuộc loại dữ liệu, sản phẩm cùng phương thức tiếp nhận.

Khi vừa gửi mà không thấy metric, ngoài mạng và xác thực, cần kiểm tra cả đồng hồ, timestamp và thời gian đang xem.

### 4.4. Thứ tự đến không nhất thiết là thứ tự thời gian

Một điểm có timestamp cũ có thể đến sau điểm mới vì retry hoặc nhiều đường truyền. Hệ thống có cách xử lý dữ liệu đến muộn theo khả năng của nó.

Cũng không mặc định nhiều điểm cùng timestamp sẽ luôn được giữ thành nhiều bản ghi riêng hoặc theo một quy tắc ghi đè duy nhất. Khi thiết kế nguồn có khả năng gửi lặp, cần hiểu ngữ nghĩa của đường thu thập và kiểu metric.

## 5. Tags: các chiều của dữ liệu

Tags cung cấp ngữ cảnh dạng `key:value`:

```text
env:prod
service:checkout-api
region:ap-southeast-1
queue:payment
```

Tên metric xác định đại lượng, còn tags chia đại lượng thành các nhóm có nghĩa. Cùng metric queue depth có thể có nhiều queue, region hoặc môi trường.

### 5.1. Một tag cần nghĩa rõ

`env` mô tả môi trường, không nên khi thì là `prod`, khi thì là tên cluster. `queue` mô tả tên hàng đợi được đo, không phải mã từng job.

Tập giá trị có quy ước giúp truy vấn đáng tin. Nếu cùng môi trường có các giá trị `prod`, `production` và `prd`, người dùng phải biết mọi biến thể hoặc sẽ bỏ sót dữ liệu.

### 5.2. Thứ tự tag không tạo ra nghĩa khác

Hai tập sau có cùng nội dung ngữ cảnh:

```text
env:prod,service:checkout-api,queue:payment
queue:payment,env:prod,service:checkout-api
```

Không dùng thứ tự trong danh sách để nhận diện nguồn hoặc biểu diễn ưu tiên nghiệp vụ. Danh tính phụ thuộc nội dung ngữ cảnh, không phải cách trình bày của một dòng ví dụ.

### 5.3. Thay đổi giá trị tag có thể tạo chuỗi khác

`version:release-42` và `version:release-43` phân biệt hai ngữ cảnh. Khi phiên bản mới phát dữ liệu, nó có thể tạo các chuỗi tương ứng; dữ liệu cũ vẫn mang ngữ cảnh trước đó theo chính sách lưu giữ.

Một đổi tên team, queue hoặc service cũng có thể ảnh hưởng truy vấn và lịch sử. Không coi đổi tag chỉ là sửa nhãn của mọi điểm đã tồn tại.

### 5.4. Không gán tag khi quan hệ không có cơ sở

Một host có nhiều service không nên bị coi là CPU của một service duy nhất. Một metric toàn bộ database dùng chung không tự thuộc namespace của một ứng dụng đang gọi nó.

Gán tag sai làm kết quả trông cụ thể nhưng không chính xác. Tốt hơn là giữ phạm vi nguồn rõ và liên hệ qua các chiều phù hợp.

## 6. Chuỗi thời gian: các điểm của cùng một danh tính

Trong mô hình scalar thông dụng, có thể hình dung danh tính chuỗi gồm:

```text
Metric name + nguồn/host liên quan + tập tags
```

Chi tiết nguồn và ngữ cảnh phụ thuộc đường thu thập. Một số dữ liệu không gắn host theo cùng cách; không phải mọi metric đều phải có một máy vật lý.

Ví dụ ba chuỗi:

| Chuỗi | Tên | Nguồn | Tags phân biệt |
| --- | --- | --- | --- |
| S1 | `shop.queue.depth` | `worker-host-a` | `env:prod`, `queue:payment` |
| S2 | `shop.queue.depth` | `worker-host-b` | `env:prod`, `queue:payment` |
| S3 | `shop.queue.depth` | `worker-host-a` | `env:prod`, `queue:email` |

S1 và S2 khác nguồn; S1 và S3 khác queue. Chúng có cùng tên metric nhưng không phải cùng chuỗi.

### 6.1. Nhiều điểm không có nghĩa nhiều chuỗi

Nếu S1 gửi giá trị mỗi 10 giây trong một giờ, số điểm tăng nhưng danh tính chuỗi vẫn giữ nguyên.

Nếu mỗi điểm lại được gắn một request ID mới làm tag, danh tính thay đổi liên tục và số chuỗi có thể tăng. Đây là khác biệt giữa độ dày dữ liệu theo thời gian và cardinality.

### 6.2. Một điểm trên biểu đồ có thể gộp nhiều chuỗi

Giả sử dữ liệu:

| Timestamp UTC | S1 | S2 |
| --- | --- | --- |
| 03:00:00 | 7 | 3 |
| 03:00:10 | 2 | 4 |
| 03:00:20 | 9 | 5 |

Nếu lấy trung bình giữa S1 và S2 tại mỗi thời điểm theo mô hình minh họa, có các giá trị 5, 3 và 7. Nếu lấy tổng, có 10, 6 và 14.

Cả hai phép toán đều đúng về số học nhưng trả lời hai câu hỏi khác nhau. Tính đúng về cú pháp hoặc số học chưa bảo đảm đúng nghĩa vận hành.

### 6.3. Hiểu nguồn có bị đo lặp không

Nếu S1 và S2 cùng đọc một hàng đợi dùng chung, tổng có thể đếm lặp backlog. Nếu chúng đo hai hàng đợi độc lập, tổng có thể là đại lượng cần dùng.

Cần biết mỗi chuỗi đại diện tài nguyên nào trước khi chọn phép tổng hợp. Tags giúp phân biệt, nhưng không tự chứng minh hai nguồn độc lập.

## 7. Hai trục tổng hợp: giữa các chuỗi và theo thời gian

### 7.1. Tổng hợp giữa các chuỗi

Đây là việc gộp các nguồn trong cùng phạm vi truy vấn. Ví dụ:

```text
avg:shop.queue.depth{env:prod,service:checkout-api}
```

Phạm vi chọn mọi chuỗi khớp env/service rồi dùng phép trung bình theo ngữ nghĩa truy vấn. Nếu phân nhóm theo region:

```text
avg:shop.queue.depth{env:prod,service:checkout-api} by {region}
```

Kết quả có thể là nhiều đường, mỗi đường tổng hợp một nhóm region.

Tag dùng để phân nhóm phải có trên dữ liệu theo cách được hỗ trợ. Thiếu tag không tự có nghĩa nguồn thuộc một region mặc định.

### 7.2. Tổng hợp theo thời gian

Một biểu đồ dài cần gộp nhiều điểm vào các khoảng rộng hơn để hiển thị và truy vấn. Với ba giá trị của S1 là 7, 2, 9:

| Phép toán trên tập minh họa | Kết quả | Ý nghĩa có thể đọc |
| --- | --- | --- |
| Trung bình | 6 | Mức trung bình của ba mẫu có trọng số bằng nhau trong ví dụ |
| Lớn nhất | 9 | Đỉnh trong những mẫu được quan sát |
| Giá trị cuối | 9 | Mẫu cuối của tập theo thời gian |
| Tổng số học | 18 | Tổng các snapshot, không tự là số job khác nhau |

Bảng giải thích ý nghĩa số học, không quy định mọi lựa chọn truy vấn đều có cùng cách áp dụng. Với dữ liệu thật, khoảng đo, trọng số và kiểu metric quyết định phép tổng hợp phù hợp.

Cộng các snapshot queue depth theo thời gian thường không cho số công việc đã xử lý. Một job có thể còn chờ trong nhiều lần đo và bị tính nhiều lần.

### 7.3. Biểu đồ đổi khi cửa sổ đổi

Khi chuyển từ 15 phút sang nhiều ngày, độ rộng tổng hợp có thể thay đổi. Một đỉnh ngắn có thể bị làm phẳng trong trung bình rộng, trong khi max giúp giữ đỉnh nhưng không mô tả thời lượng tác động.

Trước khi kết luận hệ thống đã khác, kiểm tra cửa sổ, rollup, phép tổng hợp và phạm vi tag.

### 7.4. Group by không thay dữ liệu nguồn

Bỏ group by làm biểu đồ có ít đường hơn, nhưng không tự giảm số chuỗi nguồn đã được phát. Đổi `avg` thành `sum` cũng không đổi hợp đồng metric ở ứng dụng.

Phân biệt tối ưu hiển thị/truy vấn với thay đổi thu thập hoặc quản lý dữ liệu. Chúng tác động ở những chặng khác nhau.

## 8. Cardinality: số danh tính chuỗi khác nhau

Cardinality liên quan đến số giá trị phân biệt và tổ hợp ngữ cảnh. Với metric scalar, càng nhiều tổ hợp tên/nguồn/tags xuất hiện, càng có thể tạo nhiều chuỗi.

Giả sử một tên metric có:

```text
2 môi trường × 4 service × 3 queue
```

Nếu mọi tổ hợp đều được phát, riêng ba chiều này có thể tạo tối đa 24 tổ hợp trước khi xét nguồn và các chiều khác. Số thực tế có thể thấp hơn vì không phải service nào cũng có mọi queue hoặc môi trường.

Không nhân mọi chiều một cách máy móc nếu giữa chúng có quan hệ phụ thuộc. Cần đo số tổ hợp thực sự xuất hiện.

### 8.1. So sánh hai thiết kế

| Thiết kế | Hành vi |
| --- | --- |
| Metric ổn định, tag env/service/queue có danh mục | Có thể so sánh qua thời gian và phân nhóm có chủ đích |
| Tên chứa request ID hoặc tag mới mỗi request | Số danh tính tăng liên tục, khó dùng cho tổng hợp thông thường |

Những định danh chi tiết có thể hữu ích trong logs/traces. Chúng không cần trở thành một chiều của mọi metric.

### 8.2. Số điểm, số chuỗi và chi phí là các đại lượng riêng

Tăng nhịp đo có thể tăng số điểm. Thêm tag có nhiều giá trị có thể tăng số chuỗi. Cách ghi nhận sử dụng hoặc chi phí còn phụ thuộc sản phẩm và cấu hình thực tế.

Không ước lượng chỉ bằng số tên metric. Một tên có thể tạo rất nhiều chuỗi; nhiều điểm của một chuỗi cũng không tương đương với nhiều tên khác nhau.

## 9. Từ dữ liệu nguồn đến điểm có thể truy vấn

Một chuỗi điển hình có thể qua:

```text
Nguồn đo
  → thư viện hoặc integration
  → Agent/collector
  → gom và chuyển đổi theo kiểu dữ liệu
  → gửi đến Datadog
  → lưu và phục vụ truy vấn
```

Một thông điệp nguồn không nhất thiết tương ứng một điểm hiển thị. Ví dụ, nhiều lần gửi gauge trong một khoảng xử lý có thể được rút gọn theo ngữ nghĩa gauge; counter có thể được chuẩn hóa theo thời gian; dữ liệu phân bố có cách tổng hợp riêng.

Vì vậy, khi giá trị biểu đồ khác số vừa gửi, cần kiểm tra cả kiểu metric, nhịp gửi, gom lô, ngữ cảnh nguồn và truy vấn. Không chỉ kiểm tra mạng.

### Hợp đồng dữ liệu ở mỗi chặng

Một mô tả khái niệm có thể như sau:

```yaml
metric_contract:
  name: shop.queue.depth
  type: gauge
  unit: job
  meaning: jobs_currently_waiting
  required_context:
    - env
    - service
    - queue
  source_scope: one_defined_queue_per_measurement
  missing_data: not_equivalent_to_zero
```

Đây là tài liệu thiết kế, không phải payload API Datadog. Nó giúp ứng dụng, Agent và người viết truy vấn cùng hiểu một ý nghĩa.

## 10. Cách đọc một biểu đồ có phương pháp

Trước khi dùng biểu đồ để quyết định, kiểm tra:

1. **Tên:** đại lượng nào đang được đo?
2. **Kiểu và đơn vị:** giá trị là snapshot, count, rate hay một thống kê khác?
3. **Nguồn:** host, container, service hoặc tài nguyên nào?
4. **Tags:** bộ lọc có đúng môi trường và phạm vi không?
5. **Thời gian:** timestamp, múi giờ và độ trễ có được hiểu đúng không?
6. **Giữa chuỗi:** đang sum, avg hay phân nhóm thế nào?
7. **Theo thời gian:** đang gộp trên cửa sổ nào?
8. **Dữ liệu thiếu:** khoảng trống và nội suy có thể che điều gì?
9. **Ngữ nghĩa:** các nguồn có đo lặp cùng một tài nguyên không?
10. **Giới hạn:** có sampling, tổng hợp hoặc phần dữ liệu nào chưa thấy không?

Không cần ghi cả mười mục cho mọi lần xem. Khi một kết quả bất thường hoặc dùng cho cảnh báo quan trọng, các câu hỏi này giúp kiểm tra nền tảng của kết luận.

## 11. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu phù hợp |
| --- | --- |
| Một metric name là một chuỗi duy nhất | Một tên có thể có nhiều nguồn và tổ hợp tags |
| Mỗi điểm là một request | Điểm có thể tổng hợp nhiều quan sát hoặc là trạng thái |
| Không có điểm nghĩa là 0 | Dữ liệu thiếu có nhiều nguyên nhân |
| Gửi 7 thì mọi biểu đồ phải hiện đúng 7 | Có gom theo thời gian, nhiều nguồn và phép tổng hợp |
| Đổi đơn vị hiển thị là đổi giá trị nguồn | Cần chuyển đổi số theo hợp đồng phù hợp |
| Đổi tag sẽ sửa toàn bộ lịch sử | Dữ liệu cũ có thể giữ ngữ cảnh cũ |
| Có nhiều đường nghĩa metric bị lặp lỗi | Có thể là các chuỗi khác nhau hợp lệ; cần xem nguồn |
| Bỏ group by làm giảm cardinality đã thu | Nó thay cách trình bày, không tự thay nguồn dữ liệu |
| Trung bình mọi tỷ lệ/p95 tạo tổng thể | Tỷ lệ và percentile cần cách gộp đúng |
| Timestamp là thời điểm dữ liệu đến màn hình | Nó có thể mô tả thời điểm đo trước đó |

## 12. Bài thực hành xây và đọc chuỗi thời gian

Chọn một metric tổng hợp hoặc nguồn được phép quan sát.

1. Viết tên, kiểu, đơn vị và ý nghĩa của metric.
2. Ghi ít nhất ba điểm cùng danh tính với timestamp rõ ràng.
3. Thêm một nguồn hoặc một giá trị tag khác để tạo chuỗi thứ hai.
4. Chỉ ra những phần giống và khác trong danh tính hai chuỗi.
5. Viết truy vấn lọc đúng môi trường và service.
6. So sánh một kết quả tổng hợp chung với kết quả phân nhóm.
7. Thay cửa sổ thời gian hoặc phép tổng hợp và giải thích khác biệt.
8. Nêu một tình huống thiếu dữ liệu khác với giá trị 0.
9. Ước lượng các tổ hợp tag có thể có và đối chiếu với tổ hợp thực tế.
10. Chọn một tag chi tiết không nên thêm vào metric, giải thích nơi phù hợp hơn để giữ nó.

Kết quả cần thể hiện được một điểm thuộc chuỗi nào, tại thời điểm nào và phép truy vấn đã biến các chuỗi thành biểu đồ ra sao. Khi nắm mô hình này, người học có thể đọc metrics trong Datadog với đầy đủ ngữ cảnh thay vì diễn giải một con số tách khỏi nguồn, thời gian và cách tổng hợp.