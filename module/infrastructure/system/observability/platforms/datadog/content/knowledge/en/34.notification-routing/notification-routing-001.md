# Thiết kế thông báo có tác động, bằng chứng và bước xử lý

Một monitor phát hiện đúng điều kiện nhưng gửi thông báo “CPU cao, kiểm tra ngay” vẫn để người trực tự tìm lại hầu hết bối cảnh. Họ cần biết tài nguyên nào, phạm vi nào, dữ liệu đang nói gì, tác động có thể là gì và nên mở bằng chứng nào trước.

Thông báo tốt rút ngắn đoạn đường từ “có cảnh báo” tới “có người hiểu và xử lý đúng việc”. Trong Datadog, nội dung có thể kết hợp tên monitor, biến dữ liệu, điều kiện theo trạng thái và liên kết điều tra. Thiết kế cần giữ ba phần rõ ràng: tác động, bằng chứng và bước xử lý.

Bài học hướng dẫn viết thông báo có thể dùng khi trực ca, kèm một mẫu cho API tăng HTTP 5xx. Ví dụ chỉ là nội dung và thiết kế để điều chỉnh; không tạo monitor, thay routing hay gửi tin tới một kênh thật.

Sau bài học, bạn có thể:

- Viết tiêu đề cho biết điều kiện và phạm vi.
- Phân biệt tác động đã quan sát với tác động mới là giả thuyết.
- Đưa giá trị, đơn vị, cửa sổ và nhóm vào phần bằng chứng.
- Chọn vài bước điều tra đầu tiên có mục đích.
- Dùng biến và conditional blocks để nội dung phù hợp trạng thái.
- Tạo liên kết giữ đúng ngữ cảnh và thời gian.
- Kiểm tra thông báo trên kênh nhận và duy trì nội dung cùng cấu hình monitor.

## 1. Thông báo là một giao diện làm việc

Người nhận thường đọc thông báo trong bối cảnh thiếu thời gian. Họ có thể không phải tác giả monitor, chưa nhớ kiến trúc dịch vụ và đang xem trên điện thoại.

Trong vài dòng đầu, họ cần trả lời được:

| Câu hỏi | Thông tin thông báo cần cung cấp |
| --- | --- |
| Chuyện gì đang được phát hiện? | Trạng thái, điều kiện hoặc triệu chứng |
| Ở đâu? | Service, environment và nhóm cụ thể |
| Có thể ảnh hưởng điều gì? | Chức năng, người dùng hoặc năng lực vận hành liên quan |
| Bằng chứng nào? | Giá trị đánh giá, ngưỡng, đơn vị, khoảng thời gian |
| Làm gì trước? | Một số bước xác minh có thứ tự |
| Ai chịu trách nhiệm? | Đội hoặc vai trò nhận việc |
| Mở đâu? | Monitor, dashboard, Explorer và runbook phù hợp |

Không phải thông báo nào cũng cần cùng số dòng. Một cảnh báo tác động người dùng có thể cần mô tả chức năng; một NO DATA quan trọng cần giải thích khả năng quan sát đang mất.

Datadog dùng Monitor Name làm tiêu đề và Monitor Message làm nội dung. Tài liệu khuyến nghị tên thể hiện tín hiệu và tài nguyên để người nhận hiểu ngữ cảnh nhanh. [Notification Message Best Practices](https://docs.datadoghq.com/monitors/guide/notification-message-best-practices/)

## 2. Từ một thông báo mơ hồ tới một thông báo có thể xử lý

### 2.1. Ví dụ chưa đủ thông tin

```text
API error high!!!
Check service.
```

Người nhận chưa biết:

- API nào và môi trường nào.
- Nhóm nào đang lỗi.
- Error nghĩa là HTTP 5xx, lỗi nghiệp vụ hay error log.
- Tỷ lệ, số lượng hoặc đơn vị nào đã vượt.
- Khoảng thời gian liên quan.
- Có ảnh hưởng người dùng hay chỉ môi trường thử.
- Mở trang nào để bắt đầu.

### 2.2. Ví dụ đã có cấu trúc

```text
ALERT — invoice-api ở prod, region ap-southeast-1

Tác động:
Có request HTTP 5xx trong luồng tạo hoặc tra cứu hóa đơn.
Cần xác nhận endpoint và lượng request bị ảnh hưởng.

Bằng chứng:
Tỷ lệ request 5xx của nhóm đang đánh giá là 4,2% trong cửa sổ 5 phút,
cao hơn ngưỡng 2%. Chưa xác định nguyên nhân gốc.

Xử lý đầu tiên:
1. Mở monitor đúng region để xác nhận lưu lượng và thời điểm bắt đầu.
2. Xem traces/logs lỗi cùng scope để tìm endpoint và nhóm lỗi.
3. Đối chiếu deployment hoặc dependency theo bằng chứng thu được.

Đội phụ trách: Billing Platform.
Liên kết: Monitor | Dashboard | Traces lỗi | Runbook HTTP 5xx.
```

Các con số và tên trong ví dụ là giả định. Mẫu cho thấy cách tách dữ kiện khỏi kết luận chưa có bằng chứng.

### 2.3. Thông báo không cần kể toàn bộ kiến trúc

Nội dung đầu tiên chỉ cần giúp bắt đầu đúng hướng. Danh sách toàn bộ dependency, các lệnh xử lý chi tiết và những nhánh ít gặp nên nằm trong runbook.

Một thông báo quá dài có thể đẩy dữ kiện quan trọng xuống dưới phần bị thu gọn. Khi phải lựa chọn, ưu tiên phạm vi, tác động, bằng chứng và bước đầu tiên.

## 3. Viết tác động theo mức chắc chắn

### 3.1. Phân biệt dữ kiện và giả thuyết

| Loại thông tin | Ví dụ |
| --- | --- |
| Đã quan sát | Tỷ lệ HTTP 5xx của invoice-api vượt ngưỡng |
| Tác động có thể có | Một phần thao tác tạo hoặc tra cứu hóa đơn có thể thất bại |
| Cần xác nhận | Endpoint, lượng request và nhóm khách hàng bị ảnh hưởng |
| Giả thuyết nguyên nhân | Lỗi dependency, thay đổi ứng dụng hoặc giới hạn tài nguyên |
| Chưa biết | Nguyên nhân gốc và phạm vi tác động cuối cùng |

Nếu monitor chỉ đo CPU, không nên viết chắc chắn “Khách hàng không thanh toán được”. Có thể viết “CPU cao có thể làm tăng thời gian xử lý; kiểm tra latency và lỗi để xác nhận tác động”.

Nếu monitor dựa trên một Synthetic journey fail, thông báo nên nói hành trình kiểm tra fail từ location nào, rồi yêu cầu xác nhận tác động thực. Nó chưa đại diện mọi người dùng ở mọi vùng.

### 3.2. Nêu chức năng liên quan

“Tác động: service degraded” thường quá chung. Có thể diễn đạt cụ thể hơn:

- Request tạo hóa đơn có thể trả 5xx.
- Báo cáo có thể hoàn thành muộn vì job cũ nhất đang chờ lâu.
- Người dùng phiên bản mới có thể gặp lỗi ở bước xác nhận.
- Khả năng quan sát database đang thiếu dữ liệu.
- Volume có nguy cơ chạm ngưỡng dự phòng trong horizon dự báo.

Chọn mức mô tả mà tín hiệu cho phép. Không thêm số khách hàng hoặc doanh thu ảnh hưởng nếu monitor không cung cấp bằng chứng đó.

### 3.3. Tác động là lý do cần hành động

Một câu tác động tốt giúp người nhận hiểu vì sao cảnh báo cần được ưu tiên. Nó cũng giúp phân biệt các mức:

| Loại tình trạng | Tác động nên làm rõ |
| --- | --- |
| Hiện có lỗi request | Chức năng có request thất bại trong phạm vi nào |
| Cảnh báo sớm tài nguyên | Rủi ro và thời gian chuẩn bị hành động |
| Dữ liệu thiếu | Đang mất khả năng xác nhận điều gì |
| Recovery | Quy tắc monitor đã phục hồi; điều gì cần kiểm chứng thêm |

Không dùng cùng một câu tác động cho ALERT và NO DATA nếu hai trạng thái có ý nghĩa khác nhau.

## 4. Bằng chứng cần đủ để kiểm tra

### 4.1. Bộ thông tin tối thiểu

Một phần bằng chứng nên có:

```text
Đại lượng:
Giá trị đánh giá:
Ngưỡng và toán tử:
Đơn vị:
Cửa sổ hoặc điều kiện thời gian:
Scope:
Nhóm:
Mốc thời gian liên quan:
```

Ví dụ:

```text
Đại lượng: tỷ lệ HTTP request hoàn thành có status 5xx.
Giá trị: 4,2%.
Điều kiện: > 2%.
Cửa sổ: 5 phút.
Scope: prod / invoice-api.
Nhóm: region ap-southeast-1.
```

Điểm mới nhất của đường biểu đồ không luôn là giá trị monitor đánh giá. Nội dung nên nói “giá trị đánh giá” hoặc mô tả phép tính phù hợp, thay vì tự gọi mọi con số là “giá trị tức thời”.

### 4.2. Đơn vị là một phần của ý nghĩa

Các cặp sau rất dễ gây hiểu nhầm:

| Hiển thị | Điều cần kiểm tra |
| --- | --- |
| 0.02 và 2% | Công thức có nhân 100 không? |
| 0.5 s và 500 ms | Threshold và giá trị đang cùng thang chưa? |
| 20 GB và 20 GiB | Quy đổi sử dụng 1.000 hay 1.024? |
| 10 lỗi và 10 lỗi/phút | Count hay rate? |
| 95 và p95 | Giá trị hay tên percentile? |

Đừng thêm ký hiệu % vào `{{value}}` chỉ vì muốn thông báo đẹp. Nó phải khớp đầu ra của query. Một công thức cho tỷ lệ từ 0 đến 1 cần cách diễn đạt khác công thức đã nhân 100.

### 4.3. Phạm vi quan sát cần nhìn thấy

Trong multi alert monitor, người nhận phải biết nhóm nào kích hoạt. Có thể là region, host, queue, database instance hoặc cặp client/server.

Một title chỉ có service nhưng body không có group khiến người nhận phải mở monitor để xác định đối tượng cần xử lý. Đưa nhóm ổn định vào tiêu đề hoặc những dòng đầu.

### 4.4. Không biến một con số thành một câu chuyện chắc chắn

Nếu chỉ biết tỷ lệ lỗi, không tự suy số request lỗi khi chưa có tổng request phù hợp. Nếu biết số error logs, không gọi đó là số người dùng bị lỗi.

Ví dụ 100 error events có thể tới từ ít request bị lặp hoặc nhiều lỗi trong cùng session. Hãy đặt tên đại lượng đúng với query và dùng bằng chứng bổ sung để đánh giá tác động.

## 5. Bước xử lý: ít, có mục đích và có nhánh

### 5.1. Mỗi bước nên giải quyết một điều chưa biết

Thay vì:

```text
1. Check logs.
2. Check dashboard.
3. Fix issue.
```

Hãy viết:

```text
1. Mở monitor đúng region để xác nhận thời điểm và lượng request.
2. Mở traces/logs 5xx cùng scope để tìm endpoint và nhóm lỗi chiếm ưu thế.
3. Nếu có thay đổi deployment gần thời điểm bắt đầu, đối chiếu version và
   bằng chứng lỗi theo runbook trước khi chọn phương án.
```

Các bước này cho biết xem gì và để trả lời câu hỏi nào.

### 5.2. Tách xác minh khỏi biện pháp thay đổi

Một triệu chứng có thể có nhiều nguyên nhân. Không dùng cùng một chỉ dẫn “restart tất cả” cho mọi cảnh báo API chậm.

Thông báo có thể chỉ rõ nhánh:

| Quan sát | Bước tiếp theo |
| --- | --- |
| Lỗi tập trung ở một version mới | So thay đổi và khả năng giảm tác động theo runbook |
| Traces chủ yếu chờ database | Mở DBM, kiểm tra wait/blocker hoặc query liên quan |
| Chỉ một network path có dấu hiệu xấu | Kiểm tra nguồn-đích và đường truy cập |
| Metric ngừng gửi | Kiểm tra đường thu thập trước khi kết luận workload đã hết lỗi |

Các biện pháp thay đổi hệ thống cần nằm trong quy trình phù hợp, có điều kiện áp dụng và cách kiểm chứng. Nội dung thông báo không tự cấp quyền thao tác.

### 5.3. Runbook giải quyết phần dài hơn

Một runbook hữu ích nên có:

- Cách xác nhận scope và tác động.
- Các giả thuyết thường gặp cùng bằng chứng phân biệt.
- Điều kiện chọn từng biện pháp.
- Cách giảm tác động và khôi phục nếu biện pháp không hiệu quả.
- Cách xác nhận phục hồi.
- Chủ sở hữu và đường escalation.

Thông báo chỉ cần liên kết tới phần runbook đúng triệu chứng. Một liên kết tới trang chủ tài liệu chung thường chưa giúp người trực bắt đầu nhanh.

## 6. Dùng biến Datadog để giữ nội dung chính xác

### 6.1. Biến giá trị và threshold

Datadog hỗ trợ các biến như `{{value}}`, `{{threshold}}`, `{{warn_threshold}}` và các threshold phục hồi. Biến giúp giảm việc số trong nội dung bị lệch khi cấu hình đổi. [Notification Variables — Template Variables](https://docs.datadoghq.com/monitors/notify/variables/#template-variables)

Tuy vậy, mô tả đơn vị và cửa sổ viết tĩnh vẫn phải được duy trì. Không có nghĩa mọi chi tiết của query tự xuất hiện chỉ vì dùng một vài biến.

Ví dụ, nếu monitor đổi từ cửa sổ năm phút sang mười lăm phút, câu “trong 5 phút” cần được cập nhật cùng cấu hình.

### 6.2. Biến nhóm cần tồn tại trong monitor

Với tag được group phù hợp, cú pháp như `{{region.name}}` đưa giá trị nhóm vào tin. Một facet hoặc tag có dấu chấm có thể cần cú pháp ngoặc theo tài liệu.

Cách chắc chắn là dùng danh sách Add Variable hoặc message template variables của đúng monitor, rồi kiểm tra kết quả preview. Đừng suy rằng một tag quản lý gắn lên monitor luôn tương đương biến của nhóm dữ liệu.

Trong ví dụ bài này, service và environment cố định được viết tĩnh; region là group by nên dùng biến region. Với monitor theo nhiều service, phải điều chỉnh query, biến và routing tương ứng.

### 6.3. Mốc trigger không phải thời điểm nhận tin

Các biến first_triggered_at và last_triggered_at phản ánh mốc chuyển trạng thái theo quy tắc của monitor. Một renotification không nhất thiết làm last_triggered_at đổi; triggered_duration_sec biểu thị thời gian chu kỳ đang triggered theo ngữ cảnh đó.

Vì vậy, đừng gắn nhãn last_triggered_at là “thời điểm tin này được gửi” hoặc coi triggered_duration_sec luôn là thời gian riêng ở ALERT. Một nhóm có thể đã WARN trước khi vào ALERT.

### 6.4. Biến theo loại monitor

Log, Trace Analytics, RUM hoặc Synthetics có các biến riêng. Không đưa `{{log.message}}` vào mọi metric monitor rồi mong có một log mẫu.

Nếu cần bằng chứng chi tiết, dùng biến hoặc Explorer link được hỗ trợ cho đúng nguồn, hoặc liên kết đã cấu hình và kiểm tra riêng. Khi biến không có dữ liệu, tin phải vẫn còn đủ ngữ cảnh để người trực tìm tiếp.

## 7. Viết nội dung theo trạng thái

### 7.1. Mỗi trạng thái cần một mục đích

| Nhánh | Mục đích |
| --- | --- |
| ALERT | Nêu điều kiện nghiêm trọng và bước xác nhận tác động |
| WARN | Nêu tín hiệu sớm và hành động phù hợp |
| NO DATA | Nêu khả năng quan sát đang thiếu và hướng kiểm tra dữ liệu |
| ALERT → WARN | Đã giảm mức nhưng còn warning |
| Recovery | Ghi nhận phục hồi theo monitor và yêu cầu kiểm chứng tác động khi cần |
| Renotify | Nhắc tình trạng chưa kết thúc, bổ sung escalation hoặc việc cần xác nhận |

Datadog có conditional variables tương ứng như is_alert, is_warning, is_no_data, is_recovery, is_alert_to_warning và is_renotify. Các khối phải có cặp mở/đóng đúng và các điều kiện trạng thái được viết thành nhánh phù hợp. [Conditional Variables](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

### 7.2. Không gán giá trị lỗi cho nhánh NO DATA

Một NO DATA message không nên tiếp tục ghi “Tỷ lệ hiện tại là …” như thể có phép đo mới hợp lệ.

Nên viết:

```text
Không có dữ liệu phù hợp để đánh giá tỷ lệ theo chính sách monitor.
Kiểm tra request metric, scope, timestamp và đường thu thập.
Chưa thể suy tỷ lệ lỗi bằng 0 hoặc dịch vụ đã phục hồi.
```

Nếu thiếu dữ liệu là hành vi bình thường của workload, quy tắc monitor và nội dung cần phản ánh điều đó.

### 7.3. Recovery không luôn là mọi thứ đã tốt

Một monitor phục hồi có thể chỉ nói điều kiện theo query không còn đạt, hoặc trạng thái được xử lý theo chính sách dữ liệu.

Nội dung nên cho biết điều đã xác nhận: “Monitor ghi nhận chuyển trạng thái phục hồi”. Sau đó, nếu quy trình yêu cầu, kiểm tra request mới, người dùng hoặc hành trình Synthetic tương ứng.

ALERT → WARN nên có câu riêng, vì tình trạng warning còn cần theo dõi.

### 7.4. Renotify bổ sung điều cần làm tiếp

Không cần lặp toàn bộ runbook trong phần renotify. Có thể thêm:

```text
Đây là tin nhắc của chu kỳ chưa phục hồi.
Xác nhận người đang xử lý và cập nhật kết quả điều tra.
Nếu chưa có chủ sở hữu, thực hiện escalation theo runbook.
```

Tin nhắc không tự là một sự cố mới và không chứng minh chưa ai đang làm việc. Nội dung cần hỗ trợ phối hợp, tránh kết luận về tình trạng xử lý khi không có dữ liệu đó.

## 8. Mẫu hoàn chỉnh cho invoice-api

### 8.1. Giả định của ví dụ

- Monitor theo tỷ lệ HTTP request hoàn thành có status 5xx.
- Query đã cho kết quả trên thang phần trăm 0–100.
- Scope cố định env:prod và service:invoice-api.
- Group by region.
- Cửa sổ năm phút.
- Warning, alert và chính sách dữ liệu đã được cấu hình.
- Runbook, dashboard và đích nhận bên dưới phải được thay bằng cấu hình thật.

Các giả định này là điều kiện dùng mẫu. Nếu query thay đổi, nội dung cũng cần thay.

### 8.2. Tên monitor

```text
[prod] invoice-api — tỷ lệ HTTP 5xx theo region
```

Tên mô tả đối tượng và tín hiệu ổn định. Trạng thái được thể hiện theo notification hoặc nhánh body, tránh đóng cứng chữ “đang ALERT” vào tên cho cả lúc recovery.

### 8.3. Message template

```text
{{#is_alert}}
**ALERT — invoice-api / prod / region {{region.name}}**

**Tác động:** Có request HTTP 5xx trong phạm vi đang theo dõi.
Thao tác tạo hoặc tra cứu hóa đơn có thể thất bại; cần xác nhận endpoint
và lượng request bị ảnh hưởng.

**Bằng chứng:** Tỷ lệ đánh giá là {{value}}%, vượt ngưỡng alert
{{threshold}}% trong cửa sổ 5 phút.
Mốc bắt đầu chu kỳ không OK: {{first_triggered_at}} (UTC).
Chưa xác định nguyên nhân gốc.

**Xử lý đầu tiên:**
1. Mở monitor đúng region để kiểm tra lưu lượng và thời điểm bắt đầu.
2. Mở traces/logs 5xx cùng scope để tìm endpoint và nhóm lỗi.
3. Đối chiếu thay đổi deployment hoặc dependency theo bằng chứng và runbook.
{{/is_alert}}

{{#is_warning}}
**WARN — invoice-api / prod / region {{region.name}}**

Tỷ lệ đánh giá {{value}}% đã vượt mức warning {{warn_threshold}}%
trong cửa sổ 5 phút.
Kiểm tra xu hướng, lưu lượng và nhóm lỗi trước khi chọn mức phản ứng.
{{/is_warning}}

{{#is_no_data}}
**NO DATA — invoice-api / prod / region {{region.name}}**

Không có dữ liệu phù hợp để đánh giá theo chính sách monitor.
Kiểm tra metric request/5xx, tag region, timestamp và đường thu thập.
Chưa thể kết luận tỷ lệ lỗi bằng 0 hoặc dịch vụ đã phục hồi.
{{/is_no_data}}

{{#is_alert_to_warning}}
**Đã thoát ALERT, còn WARN — invoice-api / prod / region {{region.name}}**

Tiếp tục theo dõi điều kiện warning và kiểm tra tác động còn lại.
Chưa đóng điều tra chỉ vì đã giảm khỏi mức alert.
{{/is_alert_to_warning}}

{{#is_recovery}}
**Monitor ghi nhận phục hồi — invoice-api / prod / region {{region.name}}**

Xác nhận dữ liệu mới đang đến và request/hành trình liên quan đã cải thiện.
Ghi lại hành động đã thực hiện và phần việc còn lại nếu có.
{{/is_recovery}}

{{#is_renotify}}
**Tin nhắc của chu kỳ chưa phục hồi.**
Thời gian chu kỳ triggered: {{triggered_duration_sec}} giây.
Xác nhận người đang xử lý; escalation theo runbook nếu chưa có người nhận việc.
{{/is_renotify}}

**Đội sở hữu:** Billing Platform.
**Runbook:** https://runbooks.example.invalid/invoice-api/http-5xx
**Dashboard:** <URL_DASHBOARD_ĐÃ_KIỂM_TRA_SCOPE_VÀ_THỜI_GIAN>

@slack-invoice-ops-example
```

Domain example.invalid và handle invoice-ops-example là chỗ minh họa, không phải hệ thống hay đích nhận đã được cấu hình. Thay chúng bằng URL và recipient hợp lệ trong môi trường được phép thử.

### 8.4. Vì sao có phần chung ngoài conditional blocks?

Đội sở hữu, runbook và đường nhận chung vẫn cần được xác định ở các chuyển trạng thái liên quan. Một handle chỉ nằm trong is_alert có thể không phục vụ các nhánh warning, no-data hoặc recovery như bạn mong muốn.

Nếu tổ chức quản lý người nhận bằng Notification Rules, kiểm tra Recipient Summary để biết đích thực tế. Không suy từ một dòng tên đội trong body rằng routing đã được cấu hình.

### 8.5. Mẫu phải được thử trên đúng monitor

Biến region chỉ có ý nghĩa nếu nhóm và dữ liệu hỗ trợ. First trigger, value và threshold cần được xem trong trạng thái phù hợp.

Nếu không có đủ dữ liệu để render một biến ở recovery hoặc NO DATA, phần còn lại của tin vẫn phải giúp người nhận tìm đúng monitor và phạm vi. Không dựa toàn bộ định danh vào một trường chỉ xuất hiện trong event lỗi.

## 9. Liên kết điều tra phải giữ ngữ cảnh

### 9.1. Liên kết mở được chưa đủ

Một link tới Log Explorer nhưng mặc định mọi service trong một giờ gần nhất vẫn buộc người nhận dựng lại câu hỏi. Một dashboard đúng service nhưng sai region cũng có thể làm họ xem nhầm dữ liệu.

Với mỗi link, ghi rõ mục đích:

| Link | Câu hỏi người nhận cần trả lời |
| --- | --- |
| Monitor | Vì sao điều kiện và trạng thái này được tạo? |
| Dashboard | Tác động và xu hướng của đúng scope ra sao? |
| Logs hoặc traces | Endpoint, nhóm lỗi hoặc span nào liên quan? |
| Runbook | Chọn nhánh xác minh và biện pháp nào? |
| Ghi nhận sự cố | Ai đang xử lý và đã biết điều gì? |

Ưu tiên vài link có vai trò rõ. Một danh sách dài link chung không tự tạo đường điều tra tốt hơn.

### 9.2. Chọn mốc sự kiện hoặc hiện tại

Có hai nhu cầu:

- Xem bối cảnh lúc cảnh báo bắt đầu hoặc đổi mức.
- Xem tình trạng mới nhất khi đang xử lý.

Một link cố định theo mốc trigger hữu ích khi mở lại sự kiện cũ. Một link live hữu ích để xem tình hình đang diễn ra. Có thể cung cấp cả hai với nhãn rõ.

Với renotification, last_triggered_at có thể vẫn là mốc chuyển trạng thái trước đó. Đừng tự gọi link neo vào mốc này là “dữ liệu của lần nhắc mới nhất”.

### 9.3. Ví dụ link dashboard theo thời gian trigger

Giả sử dashboard đã giới hạn đúng invoice-api/prod và có template variable tên region. Một mẫu URL có thể là:

```text
https://app.datadoghq.com/dashboard/<DASHBOARD_ID>/<SLUG>?tpl_var_region={{urlencode "region.name"}}&from_ts={{eval "last_triggered_at_epoch-15*60*1000"}}&to_ts={{eval "last_triggered_at_epoch+5*60*1000"}}&live=false
```

Datadog hỗ trợ tính toán trên template variables cho mốc thời gian và xây dynamic links; epoch trong ví dụ là milliseconds. [Notification Variables — Dynamic Links](https://docs.datadoghq.com/monitors/notify/variables/#dynamic-links)

Trước khi dùng:

1. Thay site, ID và slug bằng URL của tài khoản thực.
2. Xác nhận tên biến dashboard đúng là region.
3. Xác nhận scope service và environment của dashboard.
4. Kiểm tra biến region render đúng và URL được encode phù hợp.
5. Bấm từ thông báo thử, đọc lại filter và hai mốc thời gian.

Khoảng trước 15 phút và sau 5 phút chỉ là ví dụ điều tra. Nó không tự bằng evaluation window, đặc biệt khi monitor có evaluation delay hoặc khi sự cố kéo dài.

### 9.4. URL của nguồn chi tiết

Một số loại monitor có Explorer link riêng như log.link, span.link hoặc rum.link cho dữ liệu khớp query. Không phải monitor nào cũng có mọi biến này.

Với URL phức tạp, bắt đầu từ một trang đang hoạt động đúng, sao chép link và thay từng phần bằng biến phù hợp. Kiểm tra kết quả sau render thay vì tự đoán tất cả tham số.

Nếu trang đích không có một dimension giống nguồn, ghi rõ mapping hoặc giới hạn. Đừng đặt nhãn “cùng scope” khi đã âm thầm bỏ một bộ lọc quan trọng.

### 9.5. Runbook cần tới đúng phần

Ví dụ runbook cho invoice-api có thể có các phần:

```text
http-5xx:
- Xác nhận tỷ lệ, lưu lượng và endpoint
- Kiểm tra deployment/version
- Kiểm tra dependency
- Chọn phương án giảm tác động
- Xác nhận phục hồi
```

Link từ thông báo nên đưa tới phần này, không chỉ tới danh sách hàng trăm tài liệu của đội. Người đang trực không nên phải tìm bằng từ khóa mà tác giả monitor đã biết sẵn.

## 10. Nội dung cần đọc được trên kênh nhận

### 10.1. Thiết kế theo phần xem trước

Tiêu đề và vài dòng đầu cần cho biết:

```text
Trạng thái / service / environment / nhóm
Tác động hoặc khả năng quan sát đang thiếu
Giá trị và điều kiện chính
```

Nếu những dòng đầu chỉ là lịch sử xây monitor, chú thích dài hoặc link chung, phần xem trước chưa giúp người trực quyết định.

Thông tin nền vẫn có ích, nhưng nên đặt sau dữ kiện cần phản ứng hoặc trong runbook.

### 10.2. Markdown không giống nhau ở mọi nơi

Datadog hỗ trợ Markdown trong message, nhưng khả năng hiển thị tùy kênh. Slack hỗ trợ các định dạng cơ bản; heading và bảng Markdown có thể hiển thị như văn bản. Email cũng không render bảng theo cùng cách tài liệu Markdown. [Notifications — Message Formatting](https://docs.datadoghq.com/monitors/notify/#constructing-effective-titles-and-messages)

Vì vậy, bảng trong bài học phù hợp để phân tích thiết kế; message thực nên dùng nhãn ngắn, chữ đậm, đoạn ngắn và danh sách đơn giản.

Đừng phụ thuộc vào một bảng nhiều cột để người nhận hiểu giá trị và threshold trên điện thoại.

### 10.3. Đừng dựa hoàn toàn vào ảnh snapshot

Notification có thể kèm query, snapshot hoặc footer link tùy loại monitor và cấu hình. Một số metric percentile không tạo snapshot trong thông báo. [Notifications — Additional Content](https://docs.datadoghq.com/monitors/notify/#toggle-additional-content)

Body vẫn cần mô tả scope, điều kiện và bằng chứng chính. Nếu ảnh không hiện hoặc bị thu gọn, người nhận vẫn phải biết mở link nào.

### 10.4. Tên và mức ưu tiên cần nhất quán

Nếu mức ưu tiên được tổ chức cấu hình trong metadata hoặc routing, tránh một câu viết tĩnh mâu thuẫn như “P1 khẩn cấp” trên mọi WARN và recovery.

Tên monitor ổn định giúp tìm kiếm và nhận ra cùng một điều kiện qua nhiều trạng thái. Nội dung nhánh cho biết mức phản ứng hiện tại.

Không cần dùng nhiều dấu chấm than hoặc viết hoa cả đoạn để thể hiện ưu tiên. Dữ kiện và cơ chế routing phải làm được việc đó.

## 11. Nội dung và routing cần được kiểm tra cùng nhau

### 11.1. Nêu đội sở hữu không tự tạo đích nhận

Dòng “Đội phụ trách: Billing Platform” giúp người đọc hiểu trách nhiệm, nhưng không tự gửi tin tới đội đó.

Datadog có thể thêm người nhận trực tiếp hoặc dùng Notification Rules theo tagset của notification. Quy tắc và recipients cần được cấu hình và kiểm tra riêng. [Notification Rules](https://docs.datadoghq.com/monitors/notify/notification_rules/)

Trong phạm vi bài này, mục tiêu là bảo đảm message được thiết kế cho người thực sự nhận, không đi sâu tạo mọi quy tắc routing.

### 11.2. Kiểm tra Recipient Summary

Một monitor có thể nhận người nhận từ nhiều rule. Khi nhiều rule khớp, recipients được hợp và loại trùng theo cơ chế của Datadog.

Kiểm tra Recipient Summary và scope của từng nhánh hoặc nhóm. Không chỉ tìm handle trong message rồi kết luận đó là toàn bộ người sẽ nhận.

### 11.3. Đích theo trạng thái phải phù hợp nội dung

Ví dụ thiết kế:

| Nhánh | Người đọc cần hiểu | Routing cần kiểm tra |
| --- | --- | --- |
| WARN | Tín hiệu sớm và cách theo dõi | Kênh sở hữu có theo dõi không? |
| ALERT | Điều cần phản ứng và bằng chứng | Người trực có được gọi đúng không? |
| NO DATA | Tín hiệu nào mất và cần ai kiểm tra | Chủ sở hữu ứng dụng/thu thập có nhận không? |
| Recovery | Điều đã phục hồi theo monitor | Người đã nhận alert có thấy kết quả không? |
| Renotify | Việc cần xác nhận hoặc escalation | Có gửi nhắc đúng mục đích không? |

Không đặt người nhận của recovery vào một nhánh không bao giờ được render. Cũng không gửi “hết sự cố” tới một kênh chỉ thấy cảnh báo khác mà thiếu ngữ cảnh liên quan.

### 11.4. Thiếu biến có thể ảnh hưởng cả routing

Nếu handle được tạo từ biến, một giá trị trống có thể làm đích không hợp lệ. Khi chọn cách đó, phải có fallback và kiểm thử theo thiết kế.

Đối với một mẫu bài học hoặc một monitor mới, recipient tĩnh đã cấu hình hoặc rule có fallback thường dễ xác minh hơn một chuỗi handle được suy từ nhiều biến chưa ổn định.

Không dùng dynamic handle chỉ vì cú pháp trông gọn hơn. Cần biết nó sẽ render thành đích nào với từng nhóm.

## 12. Kiểm tra thông báo trước khi sử dụng

### 12.1. Kiểm tra nội dung và logic dữ liệu riêng

Có hai loại kiểm tra:

| Loại | Điều xác nhận |
| --- | --- |
| Kiểm tra query/evaluation | Dữ liệu nào làm điều kiện đạt, theo group và window nào |
| Test notification | Nội dung, biến, recipients và cách hiển thị trên đường gửi |

Test notification không tự chứng minh tỷ lệ lỗi hoặc cửa sổ monitor sẽ kích hoạt đúng trong sản xuất.

Ngược lại, preview đánh giá đúng chưa chứng minh kênh nhận render link và biến chính xác.

### 12.2. Thử từng nhánh được cấu hình

Datadog có Test Notifications cho các loại monitor được hỗ trợ, cho chọn chuyển trạng thái và nhóm theo khả năng của cấu hình. Chạy thử sẽ gửi tới người và dịch vụ được cấu hình, nên sử dụng đích đã được phép cho môi trường kiểm tra. [Notifications — Test Notifications](https://docs.datadoghq.com/monitors/notify/#test-notifications)

Danh sách thử nên gồm:

- ALERT.
- WARN nếu có.
- NO DATA nếu có.
- Recovery.
- ALERT → WARN nếu thiết kế sử dụng.
- Renotify nếu đã bật.
- Một nhóm có dữ liệu đầy đủ.
- Trường hợp biến có thể thiếu.

Không chỉ thử nhánh ALERT thuận lợi nhất rồi coi mọi trạng thái đã đủ nội dung.

### 12.3. Đọc bản tin thực tế

Ở kênh nhận, kiểm tra:

1. Tiêu đề có phân biệt được monitor và phạm vi không?
2. Dòng đầu có nói đúng trạng thái không?
3. Biến có render, có bị trống hoặc còn placeholder không?
4. Value và threshold có đúng đơn vị không?
5. Group có đúng với thử nghiệm không?
6. Link có giữ filter và thời gian không?
7. Người nhận có quyền xem trang đích không?
8. Các bước đầu có dẫn tới hành động rõ không?
9. Recovery và NO DATA có tránh khẳng định quá dữ liệu không?
10. Có bị trùng nội dung hoặc quá dài trên điện thoại không?

Một link mở sai scope nhưng không báo lỗi rất dễ bị bỏ qua nếu chỉ kiểm tra nó có click được.

### 12.4. Kiểm tra với người không viết monitor

Nhờ một người trong vai người trực đọc tin mà không giải thích thêm. Họ cần nói được:

```text
Tôi đang nhận cảnh báo gì?
Đối tượng nào cần xem?
Bằng chứng đã có là gì?
Điều gì còn chưa biết?
Tôi sẽ mở đâu và kiểm tra điều gì trước?
```

Nếu họ phải hỏi tác giả để biết endpoint, region hoặc runbook, thông báo chưa tự chứa đủ ngữ cảnh cần thiết.

## 13. Tình huống: cải thiện một thông báo bị hiểu sai

### 13.1. Nội dung ban đầu

```text
Database issue on invoice-api.
Restart service if needed.
```

Monitor thực tế chỉ đo HTTP 5xx của API. Khi cảnh báo, người trực bắt đầu tìm lỗi database trước khi biết loại lỗi trả về.

Hai vấn đề chính:

- Message gọi tên một nguyên nhân chưa được monitor xác nhận.
- Bước xử lý quá mơ hồ và hướng tới thay đổi trước khi có bằng chứng.

### 13.2. Sửa theo bằng chứng hiện có

Nội dung mới:

```text
HTTP 5xx tăng trên invoice-api/prod tại region đang cảnh báo.
Có request thất bại; cần xác nhận endpoint và mức ảnh hưởng.

Mở traces/logs lỗi cùng scope để xác định nhóm lỗi.
Nếu thời gian nằm ở database hoặc có lỗi database tương ứng,
mở DBM instance được trace chỉ ra.
Nếu tập trung theo version mới, đối chiếu deployment theo runbook.
```

Thông báo vẫn nhắc database như một nhánh điều tra có điều kiện. Nó không khẳng định database là nguyên nhân ngay từ tiêu đề.

### 13.3. Bằng chứng mới làm hướng điều tra thay đổi

Người trực mở logs/traces và thấy lỗi xác thực từ một dependency khác, chỉ trên một version mới. Database vẫn có dữ liệu và không có dấu hiệu tương ứng.

Một message dựa trên triệu chứng và bằng chứng cho phép đổi giả thuyết nhanh. Một message đóng cứng nguyên nhân dễ tạo thiên kiến, khiến đội mất thời gian ở tầng không liên quan.

### 13.4. Thông báo phục hồi cũng được sửa

Nội dung cũ:

```text
All systems recovered.
```

Nội dung mới:

```text
Monitor tỷ lệ HTTP 5xx của nhóm này đã phục hồi.
Xác nhận request mới và hành trình liên quan đã cải thiện.
Ghi lại version hoặc hành động giảm tác động và công việc còn lại.
```

Câu mới phù hợp với điều monitor thực sự biết. Việc đóng sự cố toàn hệ thống vẫn dựa trên quy trình xác minh tác động.

## 14. Thông báo theo các kiểu bằng chứng khác

### 14.1. Tài nguyên và capacity

Một CPU hoặc pool monitor nên nêu đại lượng và nguy cơ liên quan:

```text
Pool sử dụng cao trong phạm vi workload đang cảnh báo.
Có nguy cơ tăng thời gian chờ lấy kết nối.
Kiểm tra thời gian chờ và traces trước khi chọn phương án capacity.
```

Tránh khẳng định mọi request chậm nếu chưa có tín hiệu tác động.

### 14.2. Forecast

Forecast message cần ghi horizon và mép dải liên quan:

```text
Dải dự báo có thể chạm ngưỡng dung lượng dự phòng trong ba ngày tới.
Giá trị hiện tại chưa vượt ngưỡng.
Kiểm tra tốc độ ghi, retention, resize và thời gian cần xử lý.
```

Đừng dùng “đã hết dung lượng” cho một forecast alert. Phần dự báo và dữ liệu hiện tại cần được tách.

### 14.3. Anomaly

Anomaly message cần nói hướng lệch, scope và cửa sổ:

```text
Lưu lượng thấp hơn dải kỳ vọng theo cấu hình anomaly.
Cần xác nhận giảm nhu cầu hợp lệ, mất đường vào hay thiếu thu thập.
Đối chiếu Synthetic, gateway và dữ liệu ingest.
```

Bất thường không tự chứng minh một outage. Cần bước xác nhận tác động.

### 14.4. Synthetics

Synthetic message cần test, location và assertion hoặc step:

```text
Hành trình kiểm tra đăng nhập không đạt tại các location liên quan.
Mở failed step và kết quả lần chạy, kiểm tra retry và thời gian cảnh báo.
Xác nhận đường vào người dùng và tình trạng location nếu thiếu kết quả.
```

Nếu test không có kết quả, điều cần điều tra khác với test đã chạy và assertion fail.

### 14.5. NO DATA của một tín hiệu quan trọng

Một nội dung có ích:

```text
Không có dữ liệu của heartbeat bộ thu queue theo chính sách monitor.
Hiện không thể dùng tín hiệu này để xác nhận queue khỏe.
Kiểm tra nguồn gửi, cấu hình và tín hiệu độc lập của workload.
```

Nó cho biết điều đang mất khả năng xác nhận, thay vì một câu chung “No data, check Datadog”.

## 15. Duy trì message cùng monitor và runbook

### 15.1. Thay query phải xem lại nội dung

Cần cập nhật message khi đổi:

- Đại lượng hoặc định nghĩa lỗi.
- Thang đơn vị.
- Cửa sổ hoặc evaluation delay.
- Group by.
- Scope environment/service.
- Warning, recovery hoặc missing data.
- Kiểu nguồn, sampling hoặc retention liên quan.
- Dashboard, runbook hoặc chủ sở hữu.

Biến threshold giúp một phần, nhưng không tự sửa các câu diễn giải viết tĩnh.

### 15.2. Chủ sở hữu phải còn có thể xử lý

Một runbook lỗi link, một dashboard không còn dữ liệu hoặc tên đội cũ đều làm giảm giá trị thông báo.

Gắn việc kiểm tra message với các thay đổi dịch vụ và các lần nhận phản hồi từ người trực. Không cần chỉnh câu chữ liên tục nếu nội dung đang dùng tốt; ưu tiên các chỗ gây hiểu nhầm hoặc cản trở điều tra.

### 15.3. Ghi lại lý do của mẫu

Một ghi chú bảo trì ngắn có thể gồm:

```text
Mẫu dùng cho metric monitor HTTP 5xx trên thang phần trăm.
Service/env cố định; region là biến nhóm.
Window mô tả trong body phải đổi cùng query.
NO DATA không in value vì không có phép đo hợp lệ để diễn giải.
Runbook và routing do Billing Platform sở hữu.
```

Ghi chú này giúp người sửa sau biết những điều kiện mà mẫu phụ thuộc.

### 15.4. Đánh giá bằng công việc thực tế

Một thông báo tốt giúp:

- Người trực nhận ra đúng phạm vi.
- Mở được bằng chứng cần thiết.
- Không bị dẫn vào nguyên nhân chưa có cơ sở.
- Xác định được bước đầu và người phối hợp.
- Phân biệt sự cố mới, nhắc lại và phục hồi.
- Bàn giao được điều đã biết và còn thiếu.

Có thể thu thập phản hồi sau sự cố về những chỗ phải hỏi lại, link sai hoặc biến trống. Không cần dùng độ dài message hay số link làm chỉ số chất lượng chính.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Tiêu đề chỉ ghi tên metric | Không rõ điều kiện và tài nguyên | Nêu triệu chứng, service và scope |
| Tác động khẳng định quá dữ liệu | Dẫn tới ưu tiên hoặc điều tra sai | Tách đã quan sát, có thể ảnh hưởng và cần xác nhận |
| Gọi một giả thuyết là nguyên nhân | Tạo thiên kiến | Đưa nguyên nhân vào nhánh kiểm tra có điều kiện |
| Không ghi đơn vị | So sai threshold | Ghi thang đo khớp query |
| Value ghi như tức thời dù là window aggregate | Hiểu sai tình trạng | Mô tả giá trị đánh giá và cửa sổ |
| Group bị trống | Không biết tài nguyên cần xử lý | Kiểm tra biến theo group và có định danh thay thế |
| NO DATA vẫn in câu tỷ lệ lỗi hiện tại | Tạo bằng chứng giả | Viết nhánh dữ liệu thiếu riêng |
| ALERT → WARN được gọi hết sự cố | Đóng điều tra quá sớm | Nêu còn warning |
| Chỉ người nhận trong is_alert | Bỏ sót nhánh khác | Kiểm tra routing theo toàn bộ chuyển trạng thái |
| Link dùng thời gian hiện tại cho sự kiện cũ | Mất bối cảnh | Có link theo sự kiện và nhãn thời gian rõ |
| Quá nhiều link chung | Người trực phải tự chọn đường | Giữ link theo câu hỏi |
| Lệnh xử lý không có điều kiện | Thay đổi không phù hợp nguyên nhân | Đưa vào runbook có bước xác minh |
| Chỉ thử ALERT | Các nhánh còn lại trống hoặc sai | Thử trạng thái, nhóm và biến có thể thiếu |
| Message không đổi sau khi query đổi | Diễn giải không còn đúng | Duy trì cấu hình và nội dung cùng nhau |

## 17. Bài thực hành

### Phần A: Viết lại thông báo

Thông báo ban đầu:

```text
Latency high.
Probably database.
Please fix ASAP.
```

Viết lại với:

- Service, environment và nhóm.
- Đại lượng latency được đo ở đâu.
- Giá trị, threshold và cửa sổ.
- Tác động có thể xác nhận được.
- Hai hoặc ba bước đầu theo mục đích.
- Link và đội sở hữu.

Không gán database là nguyên nhân nếu chỉ có dữ liệu latency.

### Phần B: Thiết kế bảng nhánh

Với một monitor có warning, alert và missing data, viết câu chính cho:

1. ALERT.
2. WARN.
3. NO DATA.
4. ALERT → WARN.
5. Recovery.
6. Renotify.

Mỗi câu cần nói đúng điều trạng thái cho phép. Kiểm tra NO DATA không giả định value bằng zero và recovery không khẳng định mọi hệ thống tốt.

### Phần C: Kiểm tra biến và đơn vị

Một query cho kết quả 0.035, threshold 0.02. Message đang viết:

```text
Error rate {{value}}%, threshold {{threshold}}%.
```

Chỉ ra vấn đề. Viết một cách diễn đạt theo tỷ lệ 0–1 hoặc một thiết kế chuyển sang thang phần trăm đã được kiểm chứng trong query/template.

Kết quả 0.035 tương ứng 3,5%, không phải 0,035%. Việc thêm ký hiệu % không chuyển đổi giá trị.

### Phần D: Kiểm tra link điều tra

Chọn một link dashboard trong sandbox:

- Bấm từ notification thử.
- Xác nhận environment, service và group.
- Xác nhận hai mốc thời gian.
- Mở lại sau một khoảng thời gian để xem bối cảnh còn đúng không.
- Ghi rõ link là theo sự kiện hay hiện tại.

Không chỉ đánh dấu thành công vì trang đã mở.

### Phần E: Bàn giao cho người trực khác

Đưa message cho một người không viết monitor. Yêu cầu họ nói điều kiện, scope, bằng chứng, điều chưa biết và bước tiếp theo.

Ghi những thông tin họ phải hỏi lại. Sửa các phần thiếu hoặc khó hiểu rồi kiểm tra trên kênh nhận thực tế được phép thử.

### Phần F: Kiểm tra sau thay đổi

Giả sử monitor đổi từ năm phút sang mười lăm phút và group by từ region sang region/version.

Liệt kê phần cần cập nhật:

- Câu mô tả cửa sổ.
- Biến nhóm và title.
- Dashboard/Explorer links.
- Routing nếu phụ thuộc nhóm.
- Runbook.
- Các nhánh notification cần thử lại.

Không giả định việc sửa query tự cập nhật toàn bộ message và link.

## 18. Câu hỏi tự kiểm tra

1. Ba phần tác động, bằng chứng và bước xử lý phục vụ những câu hỏi nào?
2. Khi nào cần viết “có thể ảnh hưởng” thay vì khẳng định tác động đã xảy ra?
3. Vì sao không nên đặt một nguyên nhân chưa xác minh vào tiêu đề?
4. Value và threshold cần đi kèm những thông tin nào?
5. Biến nhóm cần điều kiện gì để render đúng?
6. Mốc last_triggered_at có luôn là thời điểm renotify được gửi không?
7. Vì sao NO DATA và recovery cần câu chữ riêng?
8. ALERT → WARN nên được diễn đạt thế nào?
9. Một link mở được cần kiểm tra thêm điều gì?
10. Tên đội trong body có tự cấu hình routing không?
11. Test notification xác nhận được gì và chưa xác nhận được gì?
12. Khi query đổi, phần nào của message và runbook cần được xem lại?

Một thông báo có ích giúp người nhận hiểu đúng điều đang xảy ra, biết bằng chứng ở đâu và bắt đầu một bước xử lý có mục đích. Nội dung đó cần được thử theo trạng thái, nhóm và kênh nhận, rồi duy trì cùng dữ liệu và quy trình vận hành mà monitor đang phục vụ.
