# Biến mẫu theo trạng thái và theo nhóm bị ảnh hưởng

Một monitor theo dõi nhiều queue có thể dùng cùng một mẫu thông báo nhưng cần nêu đúng queue, region và trạng thái của từng cảnh báo. Nội dung lúc Alert phải giúp người nhận bắt đầu điều tra; nội dung lúc thiếu dữ liệu cần hướng tới kiểm tra telemetry; nội dung phục hồi phải mô tả đúng điều kiện đã thay đổi.

Datadog hỗ trợ biến và các block điều kiện trong thông báo. Dùng chúng có cấu trúc giúp thông điệp có ngữ cảnh và định tuyến phù hợp với nhóm bị ảnh hưởng. Tuy nhiên, một biến không có dữ liệu có thể hiển thị rỗng, và một nhánh điều kiện sai có thể làm nội dung hoặc người nhận không xuất hiện như dự kiến.

Bài dùng một ví dụ queue trong môi trường học. Các tên, giá trị và người phụ trách là giả định. Những đoạn mẫu tập trung vào nội dung và logic; không có thao tác gửi thông báo thật trong bài.

## 1. Tách ba lớp: điều kiện monitor, ngữ cảnh nhóm và mẫu thông báo

| Lớp | Vai trò | Ví dụ |
|---|---|---|
| Điều kiện monitor | Quyết định trạng thái từ dữ liệu | Backlog trung bình vượt một ngưỡng |
| Nhóm cảnh báo | Xác định đối tượng mà trạng thái đang nói tới | Một cặp `region,queue` |
| Mẫu thông báo | Biến trạng thái và ngữ cảnh thành nội dung/người nhận | Ghi tên queue, chọn đoạn Alert, thêm bước xử lý |

Viết `{{#is_alert}}` trong message không tạo ngưỡng Alert. Viết tên queue trong message cũng không làm query tự nhóm theo queue. Muốn mẫu có nghĩa, cấu hình nguồn và nhóm phải được xác định trước.

Giả sử monitor học tập có hợp đồng:

```text
Đại lượng: độ sâu queue, đơn vị tác vụ đang chờ.
Phạm vi: môi trường lab.
Nhóm truy vấn và nhóm thông báo: region,queue.
Ví dụ một nhóm: region=ap-southeast-1, queue=payment.
Giá trị đánh giá minh họa: 850 tác vụ.
Điều kiện Alert minh họa: lớn hơn 500 trong cửa sổ đã chọn.
```

Tên tag và metric phải tồn tại trong nguồn thật. Ở đây, mỗi thông báo được giả sử có ngữ cảnh một cặp region/queue rõ ràng. Nếu gộp thông báo thành một phạm vi lớn hơn, mẫu cũng cần đổi cách diễn đạt.

Thông báo trong Datadog hỗ trợ Markdown và biến, nhưng khả năng hiển thị khác nhau giữa các kênh nhận. Chọn nội dung đủ dễ đọc ngay cả khi kênh chỉ hỗ trợ định dạng cơ bản. [Notifications của Datadog](https://docs.datadoghq.com/monitors/notify/)

## 2. Biến giá trị và block điều kiện khác nhau

Một biến nội suy đưa một giá trị vào nội dung:

```text
Queue: {{queue.name}}
Region: {{region.name}}
Giá trị đánh giá: {{value}}
```

Một block điều kiện quyết định có hiển thị một đoạn hay không:

```text
{{#is_alert}}
Đoạn này dùng khi ngữ cảnh thông báo thỏa điều kiện Alert.
{{/is_alert}}
```

Cấu trúc cần nhớ:

- `{{...}}` nội suy biến được hỗ trợ.
- `{{#...}}` mở block điều kiện.
- `{{/...}}` đóng đúng block đó.
- `{{^...}}` là nhánh phủ định của điều kiện được hỗ trợ.

Cú pháp này phải theo Datadog, không phải một trình chạy JavaScript hoặc một ngôn ngữ template bất kỳ. Không tự viết biểu thức như `if status == "Alert"` vào message rồi kỳ vọng nó được thực thi.

Một lỗi thường gặp là mở `{{#is_alert}}` nhưng đóng bằng `{{/is_warning}}`. Khi xây mẫu dài, giữ mỗi block ngắn và thụt lề nhất quán để dễ nhìn cặp mở/đóng.

## 3. Chọn nội dung theo trạng thái hoặc chuyển trạng thái

Những điều kiện thường dùng:

| Điều kiện | Mục đích khi viết mẫu |
|---|---|
| `is_alert` | Đoạn cho cảnh báo Alert |
| `is_warning` | Đoạn cho mức Warning |
| `is_no_data` | Đoạn khi monitor phát hiện thiếu dữ liệu theo cấu hình |
| `is_recovery` | Đoạn cho phục hồi từ trạng thái trước đó |
| `is_alert_to_warning` | Đoạn dành cho chuyển từ Alert xuống Warning |
| `is_no_data_recovery` | Đoạn dành cho phục hồi từ No Data |
| `is_renotify` | Đoạn cho một lần nhắc lại |

Mỗi điều kiện phải có cặp mở/đóng và dùng theo ngữ cảnh được Datadog hỗ trợ. Các block trạng thái như Alert và Warning cần đứng riêng; không lồng chúng như thể một monitor đồng thời ở cả hai trạng thái. [Conditional variables](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

### 3.1. Mẫu cơ bản với thông điệp khác nhau

Ví dụ sau giả định `region`, `queue` có trong ngữ cảnh nhóm và `value` phù hợp với metric monitor. Nó chưa định nghĩa người nhận:

```text
Phạm vi: queue {{queue.name}} tại {{region.name}}.

{{#is_alert}}
ALERT: Backlog đã vi phạm điều kiện cảnh báo.
Giá trị đánh giá: {{value}} tác vụ.
Kiểm tra tốc độ consumer, lượng công việc mới và lỗi phụ thuộc.
{{/is_alert}}

{{#is_warning}}
WARNING: Backlog đang ở mức cần chú ý.
Theo dõi xu hướng và xác minh khả năng xử lý của consumer.
{{/is_warning}}

{{#is_no_data}}
NO DATA: Chưa có đủ dữ liệu theo logic monitor.
Kiểm tra nguồn metric, tag nhóm và đường thu thập.
Không suy ra queue đã rỗng chỉ từ việc thiếu dữ liệu.
{{/is_no_data}}

{{#is_recovery}}
RECOVERY: Nhóm này đã đạt điều kiện phục hồi của monitor.
Đối chiếu dữ liệu hiện tại và công việc còn tồn đọng trước khi đóng điều tra.
{{/is_recovery}}
```

Đoạn chung đầu tiên xuất hiện ở các ngữ cảnh mà message được tạo. Từng block thêm nội dung tương ứng. Nếu nhóm được gộp hoặc trường dữ liệu không có trong một loại sự kiện, cần điều chỉnh phần chung thay vì để nó khẳng định một queue duy nhất trong mọi trường hợp.

### 3.2. Phủ định Alert không đồng nghĩa Recovery

Đoạn sau nói “không ở điều kiện Alert”, không nói riêng “vừa phục hồi”:

```text
{{^is_alert}}
Đoạn dành cho những ngữ cảnh không thỏa is_alert.
{{/is_alert}}
```

Nó có thể bao gồm các ngữ cảnh khác mà bạn không định gửi lời báo phục hồi. Vì vậy, không đặt câu “sự cố đã được khắc phục” trong nhánh phủ định Alert chỉ vì muốn có một nhánh else đơn giản.

Chọn điều kiện recovery hoặc chuyển trạng thái cụ thể theo mục tiêu. Nếu cần tách Alert xuống Warning với trạng thái OK, dùng các điều kiện được hỗ trợ và kiểm thử từng đường đi.

### 3.3. Recovery từ No Data cần diễn đạt riêng

Một lần phục hồi từ thiếu dữ liệu cho biết ngữ cảnh monitor đã rời trạng thái đó theo cấu hình. Nó không tự chứng minh nguyên nhân của một lỗi ứng dụng đã được sửa.

Có thể dùng đoạn chuyên biệt trong một thiết kế message tương ứng:

```text
{{#is_no_data_recovery}}
Dữ liệu của phạm vi monitor đã trở lại điều kiện phục hồi.
Kiểm tra xem có khoảng trống cần điều tra hoặc xử lý bù không.
{{/is_no_data_recovery}}
```

Đây là một phương án để xử lý đường chuyển riêng. Nếu ghép nó với một block recovery chung, kiểm tra những đoạn nào cùng được render để tránh lặp hoặc mô tả trái nhau. Không coi mọi đoạn mẫu trong bài là các phần phải dán cùng nhau.

## 4. Đưa đúng nhóm bị ảnh hưởng vào tiêu đề và nội dung

Với multi alert theo tag, dạng biến thường dùng là `{{key.name}}` cho chiều nhóm được cấu hình. Ví dụ monitor nhóm theo region và queue có thể dùng `{{region.name}}` và `{{queue.name}}`. [Multi alert variables](https://docs.datadoghq.com/monitors/notify/variables/#multi-alert-variables)

Tiêu đề minh họa:

```text
[lab] Backlog queue {{queue.name}} tại {{region.name}}
```

Với nhóm giả định `queue:payment,region:ap-southeast-1`, phần ngữ cảnh được render thành:

```text
[lab] Backlog queue payment tại ap-southeast-1
```

Tránh ghi cứng một tên nhóm trong mẫu dùng chung. Nếu tiêu đề luôn viết “payment tại ap-southeast-1” nhưng query theo nhiều queue, người nhận có thể xử lý sai phạm vi.

### 4.1. Kiểm tra ngữ cảnh thực tế, không suy từ tên tag

Có một tag trong nguồn hoặc trong metadata quản lý monitor chưa đủ để khẳng định mọi notification có biến đó theo đúng cách bạn muốn. Dùng bộ chọn biến mà editor cung cấp và kiểm tra trên đúng nhóm.

Monitor tags dùng để quản lý monitor khác với metric tags được gửi từ nguồn. Thêm tag đội sở hữu cho đối tượng monitor không tự tạo một chiều dữ liệu riêng cho từng nhóm. [Metadata và aggregation của notifications](https://docs.datadoghq.com/monitors/notify/)

Một số loại monitor còn có metadata hoặc biến riêng. Đừng đoán tên biến bằng cách nối chuỗi từ tên cột nhìn thấy trên dashboard.

### 4.2. Gộp thông báo thì thay đổi cách diễn đạt

Nếu query nhóm theo `region,queue` nhưng chỉ thông báo theo region, một cảnh báo có thể đại diện cho nhiều queue. Nếu chọn simple alert, nó có thể đại diện cho nhiều nhóm vi phạm.

Trong trường hợp đó, viết:

```text
Một hoặc nhiều queue trong phạm vi này đang vi phạm.
Mở trạng thái monitor để xem các nhóm đang ảnh hưởng.
```

thay vì khẳng định một queue duy nhất. Datadog cho phép giảm các chiều dùng để gộp notification trên một query có nhóm; phải kiểm tra phần notification grouping cùng lúc với message. [Alert aggregation trong cấu hình monitor](https://docs.datadoghq.com/monitors/configuration/#set-alert-aggregation)

Biến hiển thị một danh sách hoặc một ngữ cảnh tổng hợp không thay thế danh sách đầy đủ những đối tượng cần điều tra. Với thông báo tổng hợp, liên kết đến nơi xem nhóm thường hữu ích hơn một tiêu đề chứa nhiều giá trị khó đọc.
## 5. So khớp nhóm để chọn nhánh nội dung

Dùng điều kiện so khớp khi muốn một đoạn dành riêng cho một giá trị nhóm. Ví dụ:

```text
{{#is_exact_match "region.name" "ap-southeast-1"}}
Phạm vi xử lý: đội phụ trách khu vực ap-southeast-1.
{{else}}
Phạm vi xử lý: xác minh đội phụ trách region {{region.name}}.
{{/is_exact_match}}
```

Tham số đầu là tên biến được so sánh, không phải một chuỗi có thêm `{{...}}` bên trong. Đừng viết lại nó thành `"{{region.name}}"` nếu cú pháp yêu cầu `"region.name"`.

`is_match` tìm chuỗi con; `is_exact_match` so khớp giá trị chính xác. Chọn theo ý nghĩa định tuyến. [So khớp trong conditional variables](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

Ví dụ, so khớp chuỗi con `prod` có thể khớp một tên như `preprod`. Nếu chính sách chỉ dành cho giá trị canonical `prod`, một phép khớp chính xác sẽ dễ kiểm tra hơn. Không dùng một phép match rộng để thay cho việc chuẩn hóa giá trị tag.

### 5.1. Lồng điều kiện thuộc tính trong một block trạng thái

Có thể tổ chức một nhánh theo trạng thái rồi theo nhóm:

```text
{{#is_alert}}
{{#is_exact_match "region.name" "ap-southeast-1"}}
ALERT cho khu vực ap-southeast-1: mở quy trình điều tra của đội khu vực.
{{else}}
ALERT cho region {{region.name}}: dùng quy trình tiếp nhận mặc định.
{{/is_exact_match}}
{{/is_alert}}
```

Ở đây chỉ lồng điều kiện thuộc tính trong một block trạng thái. Không lồng `is_warning` bên trong `is_alert` để yêu cầu cả hai trạng thái cùng đúng.

Mỗi tầng lồng thêm làm mẫu khó đọc hơn. Nếu cần phân nhánh hàng chục region, đội và mức độ, cân nhắc quản lý định tuyến bằng một cơ chế tập trung thay vì biến message thành một chương trình dài.

### 5.2. Phân biệt thiếu giá trị và giá trị chưa biết

Hai tình huống khác nhau:

- `region` rỗng hoặc không có trong ngữ cảnh.
- `region` có giá trị mới nhưng chưa nằm trong danh sách định tuyến.

Một fallback chỉ kiểm tra rỗng chưa bảo vệ trường hợp region mới. Một nhánh `else` sau phép so khớp có thể bao phủ giá trị khác, nhưng cần biết nó sẽ tới đúng nơi tiếp nhận mặc định.

Datadog hỗ trợ so khớp chuỗi rỗng bằng `is_exact_match` để kiểm tra biến rỗng hoặc không tồn tại. Ví dụ nội dung dự phòng:

```text
{{#is_exact_match "queue.name" ""}}
Chưa xác định được tên queue trong ngữ cảnh thông báo.
Mở monitor và kiểm tra group by cùng các nhóm đang báo dữ liệu.
{{else}}
Queue bị ảnh hưởng: {{queue.name}}.
{{/is_exact_match}}
```

Đây là cách giúp thông điệp còn đọc được, không phải cách sửa thiếu tag ở nguồn. Sau khi tiếp nhận, vẫn cần tìm vì sao biến không có giá trị.

## 6. Đặt người nhận trong đúng nhánh và giữ đường phục hồi

Nội dung điều kiện chỉ thật sự kiểm soát người nhận khi các notification handle nằm trong đúng phạm vi điều kiện hoặc được cơ chế định tuyến tương ứng xử lý. Một handle đặt ở phần chung có thể được gọi ở những lần chuyển trạng thái ngoài nhánh bạn định dùng. [Phạm vi block và notification handles](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

Mẫu dưới thể hiện **vị trí đặt người nhận**, với marker trong ngoặc vuông là chỗ điền thủ công, không phải cú pháp Datadog và không phải người nhận thật:

```text
{{#is_alert}}
{{#is_exact_match "region.name" "ap-southeast-1"}}
Queue {{queue.name}} tại {{region.name}} đang ở Alert.
[HANDLE_ALERT_CUA_DOI_KHU_VUC]
{{else}}
Queue/region cần được tiếp nhận theo tuyến mặc định.
[HANDLE_ALERT_MAC_DINH]
{{/is_exact_match}}
{{/is_alert}}

{{#is_recovery}}
{{#is_exact_match "region.name" "ap-southeast-1"}}
Điều kiện monitor của queue {{queue.name}} đã phục hồi.
[HANDLE_RECOVERY_CUA_DOI_KHU_VUC]
{{else}}
Phạm vi monitor đã chuyển sang phục hồi; kiểm tra nhóm và tình trạng dịch vụ.
[HANDLE_RECOVERY_MAC_DINH]
{{/is_exact_match}}
{{/is_recovery}}
```

Khi triển khai một mẫu thật, thay marker bằng handle từ người nhận hoặc integration đã được xác nhận và thử nghiệm trong môi trường phù hợp. Một dòng ghi tên đội trong message không tự trở thành một notification handle.

### 6.1. Đừng chỉ thiết kế đường Alert

Nếu Alert tới đội khu vực nhưng recovery chỉ tới một nơi khác, người đang xử lý có thể không biết monitor đã rời điều kiện cảnh báo. Tương tự, nếu Warning và No Data cần cách phản ứng khác, viết rõ người nhận và nội dung cho chúng.

Có thể lập bảng chính sách trước khi viết template:

| Ngữ cảnh | Nội dung chính | Người nhận cần thống nhất |
|---|---|---|
| Alert, region đã biết | Đối tượng, giá trị, bước điều tra | Đội phụ trách region |
| Alert, region mới hoặc thiếu | Phạm vi chưa đủ để chọn tuyến chuyên biệt | Đầu mối mặc định |
| Warning | Dấu hiệu cần theo dõi và kiểm tra | Đội theo dõi đã phân công |
| No Data | Kiểm tra thu thập và scope | Đội có thể xử lý mất telemetry |
| Recovery | Điều kiện đã phục hồi và việc cần xác nhận | Đội đang theo dõi vòng đời cảnh báo |
| Renotify | Trạng thái chưa được xử lý và bước tiếp theo | Tuyến nhắc lại đã thống nhất |

Không mặc định ai nhận Alert cũng nên nhận mọi Warning hoặc mọi sự kiện thiếu dữ liệu. Đó là quyết định vận hành cần được thể hiện nhất quán trong mẫu hoặc chính sách routing.

### 6.2. Template không tự tạo đích nhận

Một chuỗi render thành tên kênh không bảo đảm kênh đó được kết nối và có quyền nhận. Nếu tạo handle động từ tag, cần kiểm tra giá trị canonical, integration thật và fallback. Đối với bài học này, các nhánh tường minh theo region giúp thấy logic rõ trước khi cân nhắc dạng động.

Không dùng một tag do nhiều nguồn đặt tùy ý để ghép tên đích nhận mà không kiểm tra. Sai chính tả hoặc giá trị mới có thể làm thông điệp không tới nơi dự kiến dù biến vẫn render thành một chuỗi không rỗng.

### 6.3. Xem cả Notification Rules của tổ chức

Datadog còn có Notification Rules định tuyến theo tagset và điều kiện. Nhiều rule có thể cùng khớp; người nhận từ các rule phù hợp được hợp nhất và loại trùng theo cơ chế của sản phẩm. Vì vậy, đọc riêng marker/handle trong message chưa đủ để biết mọi nơi sẽ nhận thông báo. [Notification Rules](https://docs.datadoghq.com/monitors/notify/notification_rules/)

Nếu tổ chức dùng rule tập trung, giữ trách nhiệm rõ: message cung cấp ngữ cảnh và hành động, rule quyết định tuyến theo chính sách đã thống nhất. Tránh duy trì hai danh sách phân công khác nhau mà không biết chúng bổ sung hay mâu thuẫn nhau.

## 7. Dấu chấm trong key và biến từ facet

Khi một tag key có dấu chấm là một phần của tên key, dùng cú pháp bracket được tài liệu hỗ trợ. Ví dụ với tag literal `team.owner`, nếu nó là chiều nhóm phù hợp:

```text
{{[team.owner].name}}
```

Nó khác việc tự suy mọi dấu chấm là một đường truy cập đối tượng lồng nhau. Dùng tên và cú pháp được bộ chọn biến trong editor xác nhận.

Với loại monitor hỗ trợ facet và đã nhóm theo facet `@payment.provider`, dạng minh họa là:

```text
Provider: {{[@payment.provider].name}}
```

Phần `@` và bracket ở đây thuộc cú pháp facet có dấu chấm. Không bỏ chúng chỉ vì trên một màn hình khác tên cột được hiển thị ngắn hơn. [Tag key có dấu chấm và group by facet](https://docs.datadoghq.com/monitors/notify/variables/#multi-alert-variables)

Nếu nhóm có nhiều giá trị cho cùng một key, kết quả hiển thị có thể là danh sách thay vì một giá trị đơn. Một phép so khớp chính xác với một tên đơn cần được kiểm thử trong tình huống đó; đừng dùng nội dung nhiều giá trị như bằng chứng rằng nhóm chỉ có một owner.

Không thêm các ID biến đổi nhanh vào group by chỉ để đưa chúng vào tiêu đề. Request ID, trace ID hoặc session ID có thể tạo rất nhiều nhóm ngắn hạn. Chọn nhóm theo đơn vị cảnh báo có thể hành động, rồi dùng liên kết điều tra hoặc dữ liệu đại diện khi cần chi tiết.

## 8. Biến dữ liệu phụ thuộc loại monitor và nguồn có sẵn

Một số dạng ngữ cảnh minh họa:

| Loại dữ liệu | Biến có thể dùng theo hỗ trợ và ngữ cảnh | Cần kiểm tra |
|---|---|---|
| Metric query monitor | `{{value}}` | Đơn vị và thang số thực tế |
| Logs monitor | `{{log.message}}`, `{{log.link}}` | Có bản ghi khớp trong sự kiện không? |
| Trace Analytics | `{{span.link}}` và thuộc tính được hỗ trợ | Đang dẫn đến tập span nào? |
| Service check | `{{check_message}}` | Check có gửi message không? |
| Composite | `{{a.value}}`, `{{a.status}}` | Nhãn a hiện tham chiếu đúng thành phần nào? |

Không coi bảng này là danh sách mọi biến được hỗ trợ. Chọn từ tài liệu và editor của loại monitor thật, rồi thử đúng chuyển trạng thái. [Biến theo thuộc tính, check và composite](https://docs.datadoghq.com/monitors/notify/variables/)

### 8.1. Giá trị phải có đơn vị và cách hiểu

Nếu `{{value}}` là E/N thì 0,05 là 5%. Chỉ thêm ký tự `%` sau biến sẽ khiến nội dung trông thành 0,05% nếu chưa có nhân 100 trong phép tính.

Nếu giá trị là average của cửa sổ, đừng mô tả nó là điểm mới nhất. Nếu là số log, đừng gọi là số request trừ khi quan hệ đếm đã được xác minh. Biến hiển thị số không tự mang theo định nghĩa nghiệp vụ.

### 8.2. Dữ liệu một sự kiện không phải mọi đối tượng ảnh hưởng

Một log message hoặc trace link có thể giúp bắt đầu điều tra, nhưng không bảo đảm đại diện cho mọi lỗi trong cửa sổ. Nếu monitor tổng hợp nhiều bản ghi, thông điệp nên nói rõ đó là dữ liệu hỗ trợ hoặc một lối vào để xem phạm vi.

Không sao chép toàn bộ payload vào thông báo nếu chỉ cần mã lỗi và liên kết. Điều này vừa giữ nội dung dễ đọc vừa tránh phân phối những trường không cần thiết tới mọi kênh.

### 8.3. Recovery và No Data có thể thiếu dữ liệu sự kiện

Tài liệu Datadog lưu ý recovery từ tình huống không có sự kiện phù hợp không có cùng dữ liệu bản ghi như lúc Alert. Các tag nhóm phù hợp có thể giữ ngữ cảnh tốt hơn một thuộc tính chỉ có trên log đang khớp. [Ngữ cảnh khi recovery không có dữ liệu sự kiện](https://docs.datadoghq.com/monitors/notify/variables/#attribute-and-tag-variables)

Vì thế, tránh thiết kế lời phục hồi chỉ có `{{log.message}}` hoặc một link từ sự kiện vốn không còn tồn tại trong lần render đó. Giữ câu tóm tắt và đường về monitor; thêm dữ liệu tùy điều kiện sẵn có đã kiểm thử.
## 9. Renotify có nội dung riêng nhưng không tự tạo lịch nhắc

`is_renotify` giúp viết đoạn cho lần nhắc lại. Điều kiện này chỉ điều khiển phần message; lịch nhắc, trạng thái nào được nhắc và số lần nhắc là cấu hình monitor riêng.

Ví dụ một thành phần nội dung:

```text
Phạm vi: queue {{queue.name}} tại {{region.name}}.

{{#is_renotify}}
NHẮC LẠI: Kiểm tra người đang phụ trách và tiến độ xử lý tình trạng monitor.
Đối chiếu dữ liệu mới trước khi thực hiện bước tiếp theo trong runbook.
{{/is_renotify}}

{{^is_renotify}}
Đây không phải lần nhắc lại theo điều kiện is_renotify.
Đọc nội dung trạng thái tương ứng để biết hành động cần thực hiện.
{{/is_renotify}}
```

Nhánh phủ định renotify không đồng nghĩa “lần Alert đầu tiên”. Nó còn có thể xuất hiện trong các thông báo khác không phải nhắc lại, nên không gắn một ý nghĩa quá hẹp cho nó.

Nếu muốn nhắc tới một đội khác, đặt logic người nhận theo chính sách đã thống nhất và kiểm tra fallback. Việc render một đoạn “escalation” không tự tạo một quy trình leo thang ở dịch vụ nhận.

Đừng trộn các mẫu của nhiều mục mà không đọc phạm vi block. Một đoạn chung có thể lặp ở mọi lần, còn một đoạn điều kiện có thể chỉ xuất hiện khi match. Hãy quyết định phần nào luôn cần cho người đọc và phần nào dành riêng từng ngữ cảnh.

## 10. Giữ thông điệp đọc được qua các kênh

Dùng cấu trúc ít phụ thuộc bố cục:

```text
Trạng thái và phạm vi.
Giá trị, đơn vị và cửa sổ liên quan.
Ảnh hưởng hoặc điều cần xác minh.
Hai đến ba bước đầu tiên.
Liên kết monitor, dashboard hoặc runbook thật.
```

Datadog lưu ý mức hỗ trợ Markdown khác nhau giữa Slack, email và các phương thức gửi. Chẳng hạn, bảng hoặc heading có thể không được render như trong editor. [Định dạng notification](https://docs.datadoghq.com/monitors/notify/#constructing-effective-titles-and-messages)

Vì vậy, đừng đặt thông tin quan trọng duy nhất trong một bảng nhiều cột. Một thông điệp vẫn cần hiểu được khi dòng xuống hàng hoặc phần định dạng không hiển thị như mong đợi.

### 10.1. Biến và ký tự escape

Nội dung biến được HTML-encode theo mặc định; triple braces cho đầu ra raw khi thực sự cần. Tài liệu Datadog đưa ví dụ URL trong check message có thể chịu ảnh hưởng của ký tự `&` được encode. [Character escape](https://docs.datadoghq.com/monitors/notify/variables/#character-escape)

Ví dụ cú pháp:

```text
Dạng mặc định: {{check_message}}
Dạng raw:     {{{check_message}}}
```

Đây là lựa chọn cách render nội dung, không sửa biến thiếu hoặc một URL có query parameter được xây sai. Không đổi mọi biến sang triple braces theo thói quen. Kiểm tra kết quả trên kênh thật và dùng dữ liệu cần thiết, đã hiểu nguồn gốc.

Nếu dùng đường dẫn động, ưu tiên liên kết ngữ cảnh có sẵn của sản phẩm khi phù hợp. Việc nối thẳng một tag vào URL chưa chắc tạo query parameter hợp lệ; dấu cách hoặc ký tự đặc biệt vẫn cần được xử lý đúng bởi cơ chế tạo link.

## 11. Kiểm thử theo ma trận trạng thái và nhóm

Một mẫu chạy được cho một nhóm Alert không chứng minh nó đúng ở Recovery, No Data hoặc region mới. Lập ma trận trước khi gửi thử:

| Trạng thái/ngữ cảnh | Nhóm minh họa | Nội dung phải kiểm tra | Tuyến cần kiểm tra |
|---|---|---|---|
| Alert | ap-southeast-1/payment | Tên queue/region, giá trị, bước xử lý | Nhánh đội khu vực |
| Alert | region khác đã biết | Tên nhóm đúng và hướng xử lý phù hợp | Nhánh tương ứng hoặc mặc định |
| Alert | region chưa được khai báo | Nội dung không giả định owner sai | Fallback có người tiếp nhận |
| Alert | thiếu queue trong ngữ cảnh | Thông điệp vẫn tự đủ nghĩa | Không mất người nhận do biến rỗng |
| Warning | cùng queue | Không dùng lời khẳng định critical | Tuyến Warning đã thống nhất |
| Alert xuống Warning | cùng queue | Phân biệt giảm mức với hoàn toàn OK | Người đang theo dõi nhận đúng nội dung |
| Recovery | cùng queue | Lời phục hồi theo điều kiện monitor | Vòng đời Alert/Recovery liền mạch |
| No Data | nguồn không có bản ghi phù hợp | Không dùng giá trị rỗng như bằng chứng khỏe | Tuyến xử lý mất dữ liệu |
| No Data recovery | dữ liệu trở lại | Không phụ thuộc log message cũ | Đúng nhóm theo dõi |
| Renotify | nhóm còn cần xử lý | Nội dung nhắc lại không gây hiểu là sự cố mới | Tuyến nhắc đã thống nhất |

Các nhóm trong bảng là tình huống học tập. Mỗi loại monitor có những trạng thái và biến sẵn có khác nhau; chỉ kiểm thử trạng thái được cấu hình và được sản phẩm hỗ trợ.

### 11.1. Kiểm tra render trước, rồi kiểm tra gửi

Trước hết đọc mẫu và đối chiếu cặp mở/đóng. Xác nhận biến nhóm từ editor, điều kiện exact match và nhánh mặc định.

Nếu giao diện có preview, xem message cùng người nhận dự kiến cho cấu hình hiện tại. Không suy ra chỉ từ việc nhìn thấy text trong editor rằng phần đó sẽ xuất hiện trong mọi thông báo.

Khi thực hành gửi thật trong môi trường đã thống nhất, dùng `Test Notifications`, chọn chuyển trạng thái và group khi giao diện hỗ trợ. `Run Test` gửi tới người và dịch vụ trong cấu hình; đây không chỉ là nút xem trước nội dung. [Test notifications](https://docs.datadoghq.com/monitors/notify/#test-notifications)

Bài này không thực hiện bước gửi đó. Trong môi trường học, chuẩn bị đích nhận thử đã được thống nhất và đối chiếu đúng nhóm được render, thay vì gửi thử vào một tuyến đang trực production.

### 11.2. Kiểm tra kết quả nhận được

Xác nhận riêng:

- Tiêu đề có nói đúng phạm vi không?
- Đúng đoạn trạng thái xuất hiện chưa?
- Có đoạn thừa, lặp hoặc câu trái ngữ cảnh không?
- Giá trị có đúng đơn vị và thang số không?
- Link có mở đúng phạm vi và người nhận có thể truy cập không?
- Có tới đúng đích không, kể cả các đích bổ sung từ rule tập trung?
- Recovery và fallback có đến nơi theo thiết kế không?

Thông báo test được nhận chưa chứng minh monitor sẽ phát hiện đúng sự cố. Nó kiểm tra đường render/gửi theo ngữ cảnh test; query, threshold, grouping và dữ liệu thực tế vẫn là phần đánh giá riêng.

Nếu xem sự kiện test trong Datadog, phân biệt sự kiện tổng hợp với ngữ cảnh nhóm chi tiết khi cần kiểm tra biến tag. Một phần tóm tắt tổng hợp không nhất thiết chứa cùng nội dung đã render cho từng nhóm. [Sự kiện và biến trong test notifications](https://docs.datadoghq.com/monitors/notify/#events)

## 12. Điều tra mẫu không hoạt động như dự kiến

Đi từ ngữ cảnh tới nội dung, rồi tới người nhận:

### Bước 1: Xác định monitor thật đã có chuyển trạng thái chưa

Không có message Alert có thể do monitor chưa Alert hoặc không có nhóm phù hợp, chứ chưa chắc do template. Kiểm tra trạng thái và lần đánh giá đúng nhóm trước.

No Data phải được monitor phát hiện theo cấu hình; thêm một block `is_no_data` vào message không tự bật việc báo thiếu dữ liệu. Renotify cũng cần cấu hình lịch nhắc riêng.

### Bước 2: Xác minh tên biến và nguồn

Dùng bộ chọn biến của loại monitor. Kiểm tra `region.name` và `queue.name` trong đúng ngữ cảnh, cú pháp bracket cho key có dấu chấm, và biến event có bản ghi nguồn hay không.

Nếu biến rỗng, đừng đổi ngẫu nhiên giữa `{{queue}}`, `{{queue.name}}` và một thuộc tính tự đoán. Xác định tag/facet/metadata nào đang được cung cấp và vì sao nó thiếu.

### Bước 3: Kiểm tra điều kiện và cặp block

Đối chiếu giá trị thật với chuỗi so sánh, bao gồm chính tả và cách chuẩn hóa. `is_match` và `is_exact_match` có ý nghĩa khác nhau.

Kiểm tra cả biến rỗng lẫn giá trị ngoài danh sách. Một chuỗi render không rỗng nhưng không khớp nhánh nào vẫn có thể làm mất đoạn người nhận nếu không có fallback.

### Bước 4: Kiểm tra scope của người nhận

Nếu một handle nằm ngoài block, nó có thể nhận nhiều chuyển trạng thái hơn dự kiến. Nếu chỉ nằm trong Alert mà không có đường recovery tương ứng, người nhận có thể chỉ thấy lúc bắt đầu.

Đọc cả chính sách Notification Rules và các integration liên quan. Điều kiện trong message không phải nơi duy nhất có thể bổ sung người nhận.

### Bước 5: Kiểm tra đường gửi

Nếu nội dung và người nhận dự kiến đã đúng nhưng kênh không nhận, xem cấu hình integration, người nhận, mute/downtime và sự kiện lỗi gửi. Datadog hướng dẫn kiểm tra lỗi integration trong Events Explorer khi điều tra missing notifications. [Troubleshooting notification issues](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/#notification-issues)

Không sửa điều kiện monitor hoặc tên tag chỉ để chữa một lỗi kết nối của kênh nhận khi ngữ cảnh render đã đúng.

## 13. Bài thực hành: một mẫu dùng cho nhiều nhóm

Dùng monitor học tập hoặc mô tả cấu hình với dữ liệu mô phỏng. Không cần phát sinh sự cố production hoặc gửi tới người nhận thật để học cách đọc logic mẫu.

### 13.1. Xác định hợp đồng nhóm

Chọn hai chiều ổn định, ví dụ region và queue. Ghi nhóm có dữ liệu, nhóm thông báo, trạng thái được cấu hình và biến được editor hỗ trợ.

Nếu monitor thực tế gộp thông báo chỉ theo region, điều chỉnh mục tiêu thành “một hoặc nhiều queue trong region”; không dùng mẫu khẳng định một queue duy nhất.

### 13.2. Viết mẫu tối thiểu

Bắt đầu với tiêu đề theo nhóm và bốn đoạn Alert, Warning, No Data, Recovery như phần 3. Chưa thêm các nhánh phân công phức tạp.

Điền kết quả render dự kiến cho hai nhóm khác nhau. Giải thích giá trị nào thay đổi theo nhóm và đoạn nào thay đổi theo trạng thái. Nếu thiếu dữ liệu, ghi rõ phần nào chưa xác minh thay vì tự điền tên nhóm.

### 13.3. Thêm một điều kiện exact match và fallback

Viết một nhánh dành cho region được biết, cùng nhánh mặc định. Dùng nội dung mô tả đội phụ trách hoặc marker như trong bài để kiểm tra logic mà chưa cần gửi.

Thử ít nhất ba giá trị: region đã biết, region mới và chuỗi rỗng. Xác nhận tất cả đều có một đường tiếp nhận được định nghĩa trước khi bổ sung handle thật.

### 13.4. Kiểm tra một đường recovery và một biến thiếu

Dùng một tình huống recovery không có log message hoặc giá trị sự kiện đại diện. Mẫu phải còn trả lời được monitor/phạm vi nào đã thay đổi và người nhận cần kiểm tra gì.

Nếu chọn một block recovery chuyên biệt, xác định nó thay thế hay bổ sung block chung. Kiểm tra mọi đoạn có thể cùng render để tránh trùng lời hoặc mâu thuẫn.

### 13.5. Ghi hồ sơ ngắn

```text
Loại monitor và mục tiêu:
Query/group by và nhóm thông báo:
Các biến được dùng cùng nguồn:
Các block trạng thái:
Điều kiện theo nhóm:
Fallback cho rỗng và giá trị chưa biết:
Người nhận của Alert/Warning/Recovery/No Data nếu đã thống nhất:
Notification Rules hoặc cơ chế routing bổ sung:
Kết quả render theo từng tình huống:
Kết quả gửi thử, nếu đã thực hiện trong môi trường học:
Giới hạn hoặc trường hợp chưa kiểm chứng:
```

Một mẫu tốt cho phép người khác giải thích đúng đoạn nào xuất hiện, giá trị lấy từ đâu và ai cần nhận theo mỗi ngữ cảnh. Giữ riêng trạng thái, nhóm và đường gửi giúp thông báo rõ ràng khi hệ thống mở rộng, khi dữ liệu thiếu hoặc khi một đội tiếp nhận thêm phạm vi mới.