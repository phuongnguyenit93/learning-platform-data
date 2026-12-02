# Trạng thái OK, WARN, ALERT và NO DATA

Trạng thái monitor cho biết kết quả của một quy tắc quan sát trong một phạm vi cụ thể. Nó không phải một nhãn sức khỏe tuyệt đối cho toàn bộ hệ thống. Một monitor OK có thể chỉ đang theo dõi CPU, trong khi người dùng gặp lỗi ở một dependency khác. Một monitor NO DATA có thể phản ánh đường thu thập bị gián đoạn, dù ứng dụng vẫn xử lý request.

Trong Datadog, hiểu đúng trạng thái giúp người trực quyết định cần xử lý mức tải, điều tra lỗi hay khôi phục tín hiệu quan sát. Bài học này tập trung vào OK, WARN, ALERT và NO DATA, cùng các chuyển trạng thái thường gặp ở threshold monitor. Một số loại monitor còn có trạng thái hoặc kết quả đánh giá khác; bốn tên trong bài không phải toàn bộ mô hình của mọi sản phẩm Datadog.

Sau bài học, bạn có thể:

- Giải thích bốn trạng thái theo query, nhóm và chính sách dữ liệu.
- Phân biệt ngưỡng cảnh báo với ngưỡng phục hồi.
- Nhận biết NO DATA, giá trị 0 và một lần đánh giá bị bỏ qua.
- Đọc trạng thái của từng nhóm thay vì chỉ nhìn nhãn tổng quan.
- Phân biệt trạng thái, việc gửi thông báo, mute và thao tác Resolve.
- Xây dựng phản ứng phù hợp khi dữ liệu ngừng đến hoặc quay lại.

Các metric, ngưỡng và số liệu trong ví dụ là giả định để học cách đọc trạng thái; cần thay bằng dữ liệu và yêu cầu thực tế trước khi áp dụng.

## 1. Trạng thái cần được đọc cùng phạm vi và thời điểm

Một câu như “Datadog đang xanh” thiếu nhiều thông tin. Cần xác định:

| Thông tin | Ví dụ cần làm rõ |
| --- | --- |
| Monitor nào? | Tuổi job cũ nhất trong queue |
| Theo dõi nguồn nào? | Gauge do bộ thu queue gửi |
| Scope nào? | Prod, dịch vụ export, queue báo cáo |
| Đánh giá điều gì? | Average trong năm phút |
| Trạng thái của nhóm nào? | Queue báo cáo, không phải mọi queue |
| Thời điểm nào? | Trạng thái hiện tại hay sự kiện lúc 09:10 |
| Dữ liệu có mới không? | Lần đánh giá gần nhất có dữ liệu hợp lệ không? |

Nếu bỏ những thông tin này, người trực dễ coi OK là bằng chứng mọi thứ bình thường hoặc coi NO DATA là bằng chứng ứng dụng đã dừng.

Một cách ghi ngắn nhưng rõ:

```text
Monitor tuổi job của export-service:
queue reports ở prod đang WARN.
Giá trị đánh giá 140 giây trong cửa sổ gần nhất.
Dữ liệu nguồn vẫn đến đều.
```

Câu này cho phép người khác tiếp tục điều tra. Nó cũng phân biệt điều kiện nghiệp vụ với độ tin cậy của đường quan sát.

## 2. Ý nghĩa của bốn trạng thái

| Trạng thái | Cách hiểu thực dụng | Điều không nên tự suy ra |
| --- | --- | --- |
| OK | Theo quy tắc và trạng thái đang áp dụng, nhóm không ở mức cảnh báo tương ứng | Toàn bộ dịch vụ không có lỗi |
| WARN | Điều kiện cảnh báo sớm hoặc mức warning đã được cấu hình đạt tới | Chắc chắn sắp chuyển ALERT |
| ALERT | Điều kiện mức alert/critical của monitor đã được kích hoạt hoặc còn được giữ theo quy tắc trạng thái | Đã xác định được nguyên nhân gốc |
| NO DATA | Monitor đang biểu diễn tình trạng thiếu dữ liệu theo chính sách của nó | Đại lượng bằng 0 hoặc ứng dụng chắc chắn đã chết |

Các trạng thái có ý nghĩa trong loại monitor cụ thể. Với threshold monitor, warning và alert gắn với ngưỡng đã định. Với các phương pháp phát hiện khác, điều kiện có thể dựa trên sự thay đổi, baseline hoặc kết quả kiểm tra.

Đừng thiết kế quy trình chỉ theo màu. Cần đọc tên trạng thái, nhóm, query và giá trị đánh giá vì giao diện hoặc kênh thông báo có thể thể hiện màu khác nhau.

### 2.1. OK: điều kiện đang được coi là bình thường trong phạm vi monitor

OK hữu ích khi đi kèm một quan sát hợp lệ gần hiện tại. Tuy nhiên, trạng thái có thể còn chịu ảnh hưởng của chính sách missing data, lần đánh giá bị bỏ qua hoặc thao tác thủ công.

Ví dụ, một monitor chỉ kiểm tra tỷ lệ lỗi HTTP không chứng minh job nền đang hoàn thành đúng hạn. Một monitor chỉ kiểm tra prod của region A không đại diện region B.

Khi dùng OK làm tín hiệu phục hồi sự cố, cần xác nhận metric đã trở lại mức phù hợp, dữ liệu đang đến và tác động người dùng đã được kiểm tra.

### 2.2. WARN: mức cần có hành động rõ

Warning threshold không bắt buộc xuất hiện trong mọi monitor. Nếu có, nhóm cần định nghĩa hành động tương ứng:

- Theo dõi xu hướng và kiểm tra khả năng xử lý.
- Tạo công việc xử lý trong giờ làm việc.
- Điều tra trước khi vượt giới hạn quan trọng.
- Thông báo cho người sở hữu qua một kênh phù hợp.

WARN không nên chỉ là một mức số được thêm vào vì giao diện có chỗ nhập. Nếu mọi WARN đều bị bỏ qua, cần xem lại ý nghĩa và routing của nó.

Một điều kiện có thể đi thẳng từ OK sang ALERT khi giá trị thay đổi lớn. Không bắt buộc phải ở WARN trước một khoảng thời gian.

### 2.3. ALERT: điều kiện cần phản ứng theo quy trình đã định

Alert threshold thể hiện điều kiện nghiêm trọng hơn theo thiết kế monitor. Trong API và một số cấu hình, ngưỡng này mang tên critical.

ALERT là điểm bắt đầu kiểm tra ảnh hưởng và nguyên nhân. Nó không tự khẳng định CPU, database, mạng hay deployment nào là nguyên nhân gốc, kể cả khi thông báo chứa một biểu đồ liên quan.

Ví dụ, tuổi job tăng có thể do thiếu worker, job chạy lâu, dependency chậm hoặc luồng tạo job tăng. Cùng một trạng thái cần nhiều bằng chứng để chọn biện pháp.

### 2.4. NO DATA: mất hoặc thiếu cơ sở để đánh giá theo chính sách

NO DATA phản ánh một vấn đề về dữ liệu quan sát hoặc khả năng truy vấn trong phạm vi monitor. Nó có thể do:

- Thành phần ngừng gửi.
- Dữ liệu đến muộn.
- Metric hoặc tag đã đổi.
- Query chọn sai scope.
- Nguồn dữ liệu không có kết quả trong cửa sổ.
- Một công thức không tạo được giá trị hợp lệ.

Danh sách này là hướng điều tra. Không phải mọi nguyên nhân trên luôn tạo NO DATA ở mọi loại query, vì cách xử lý kết quả rỗng và missing data khác nhau theo cấu hình.

## 3. Từ giá trị đánh giá tới trạng thái

### 3.1. Dùng giá trị đã đánh giá, không chỉ điểm mới nhất

Giả sử gauge `lab.export.oldest_job_age` có đơn vị giây. Một query minh họa:

```text
avg(last_5m):max:lab.export.oldest_job_age{env:prod,service:export-service} by {queue} > 180
```

Ứng dụng hoặc bộ thu phải gửi metric theo định nghĩa thống nhất; max ở lớp query cần phù hợp với cách nguồn biểu diễn queue hoặc partition.

Monitor này so giá trị trung bình trong cửa sổ với ngưỡng alert 180 giây. Một điểm nguồn mới nhất ở 200 giây chưa đủ để suy ra average của cửa sổ cũng vượt 180.

Trong các ví dụ chuyển trạng thái dưới đây, số được ghi là **giá trị đánh giá của cả cửa sổ**, không phải một mẫu thô vừa đến.

### 3.2. Hai ngưỡng đơn giản khi chưa xét hysteresis

Giả sử cùng chiều “lớn hơn”:

```text
Warning threshold: 120 giây
Alert threshold:   180 giây
```

Với dữ liệu hợp lệ, không có recovery threshold riêng và không có cấu hình trạng thái đặc biệt, cách đọc cơ bản là:

| Giá trị đánh giá | Cách phân loại minh họa |
| --- | --- |
| 60 giây | OK |
| 140 giây | WARN |
| 210 giây | ALERT |

Datadog cho phép cấu hình alert, warning và các recovery threshold bổ sung. [Configure Monitors — Thresholds](https://docs.datadoghq.com/monitors/configuration/#thresholds)

Điều kiện có thể dùng >, >=, < hoặc <= tùy loại monitor. Đừng coi giá trị đúng bằng threshold là giống nhau cho mọi cấu hình. Khi kiểm tra, ghi cả toán tử lẫn con số.

### 3.3. WARN và ALERT cần cùng thang đo

Nếu metric có đơn vị giây, warning 120 và alert 180 phải được đọc theo thang phù hợp. Nếu một widget tự hiển thị 2 phút hoặc 180.000 ms, điều đó không làm ngưỡng của monitor tự chuyển sang số đang nhìn thấy ở widget.

Tương tự, tỷ lệ 0,02 và 2% là cùng mức nhưng khác biểu diễn. Việc dùng threshold 2 cho công thức chưa nhân 100 sẽ tạo điều kiện khác threshold 0.02.

## 4. Recovery threshold và trạng thái có nhớ

### 4.1. Vì sao dưới alert threshold vẫn có thể ALERT?

Nếu một giá trị dao động quanh ngưỡng, trạng thái có thể đổi liên tục. Recovery threshold tạo một mốc riêng để phục hồi, giúp tránh chuyển qua lại quá nhạy.

Datadog áp dụng điều kiện phục hồi theo chiều so sánh. Ví dụ, với alert dùng >, điều kiện recovery dùng <= recovery threshold; với >=, recovery dùng <. [Recovery Thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/)

Chọn ví dụ:

```text
Warning:          > 120
Alert:            > 180
Warning recovery:    90
Alert recovery:     150

Đơn vị: giây
```

Các con số minh họa tạo hai khoảng phục hồi. Chúng không phải khuyến nghị cho mọi queue.

### 4.2. Một chuỗi chuyển trạng thái

Giả sử bắt đầu OK, dữ liệu hợp lệ đều đặn và không có chính sách missing data tác động:

| Lần | Giá trị đánh giá | Trạng thái trước | Trạng thái sau | Giải thích |
| --- | --- | --- | --- | --- |
| 1 | 60 | OK | OK | Chưa đạt warning |
| 2 | 140 | OK | WARN | Đã vượt 120 |
| 3 | 210 | WARN | ALERT | Đã vượt 180 |
| 4 | 160 | ALERT | ALERT | Chưa đạt alert recovery 150 |
| 5 | 140 | ALERT | WARN | Đã qua recovery của alert nhưng vẫn vượt warning |
| 6 | 100 | WARN | WARN | Chưa đạt warning recovery 90 |
| 7 | 80 | WARN | OK | Đã qua recovery của warning |

Giá trị 140 có thể đi vào WARN từ OK hoặc trở về WARN từ ALERT. Giá trị 160 sau ALERT không nên được đọc như “không còn > 180 nên đã OK”, vì còn ngưỡng recovery.

### 4.3. Phục hồi mức alert không luôn là trở về OK

ALERT → WARN cho thấy mức nghiêm trọng đã giảm nhưng điều kiện warning còn tồn tại. Thông báo cần diễn đạt đúng ý nghĩa này.

Một nội dung “Đã hết sự cố hoàn toàn” cho chuyển ALERT → WARN sẽ gây hiểu nhầm. Nên ghi rõ “Đã thoát mức alert, vẫn ở mức warning” và giữ đường điều tra phù hợp.

Nếu giá trị giảm thẳng xuống thấp hơn cả hai recovery threshold, trạng thái có thể đi về OK mà không phải qua một khoảng WARN riêng.

### 4.4. Dấu bằng cũng có ý nghĩa

Khi kiểm thử threshold, dùng thêm trường hợp sát biên và đúng biên. Ví dụ, alert > 180 khác alert >= 180.

Quy tắc phục hồi cũng có dấu so sánh riêng. Cần đọc cấu hình thực tế và dùng preview để xác nhận, đặc biệt nếu giá trị là số nguyên hoặc một tỷ lệ có ít giá trị khả dĩ.

## 5. NO DATA khác giá trị 0

### 5.1. Ba tình huống nhìn gần giống nhau

| Tình huống | Bằng chứng quan sát được | Cách hiểu cần có |
| --- | --- | --- |
| Queue báo tuổi job = 0 | Có điểm dữ liệu mới với giá trị 0 | Có thể queue rỗng, nếu đó là hợp đồng đo |
| Không có log lỗi | Query count không có sự kiện lỗi khớp | Có thể không phát sinh lỗi hoặc đường log có vấn đề |
| Không có metric queue | Không nhận điểm phù hợp | Chưa biết queue rỗng hay nguồn quan sát hỏng |

Một hệ thống cần định nghĩa rõ khi không có job thì gửi 0, không gửi hay phát một chỉ số trạng thái khác. Không có định nghĩa đó, cùng một khoảng trống có thể bị diễn giải khác nhau bởi người phát triển và người vận hành.

### 5.2. Xử lý missing data là một phần cấu hình

Tùy loại monitor và query, giao diện có những lựa chọn như đánh giá thành zero, giữ trạng thái trước, hiển thị NO DATA, hiển thị NO DATA và thông báo, hoặc chuyển OK. Cần xem đúng lựa chọn khả dụng của monitor đang dùng. [Configure Monitors — No Data](https://docs.datadoghq.com/monitors/configuration/#no-data)

| Hành vi được chọn | Điều cần hiểu |
| --- | --- |
| Evaluate as zero | Zero được đem so với threshold; zero vẫn có thể làm điều kiện thấp hơn ngưỡng bị kích hoạt |
| Show last known status | Giữ trạng thái cũ không có nghĩa có một phép đo mới xác nhận |
| Show NO DATA | Thể hiện tình trạng thiếu dữ liệu |
| Show NO DATA and notify | Cần cả trạng thái và đường thông báo tương ứng |
| Show OK | OK có thể đến từ chính sách xử lý dữ liệu rỗng |

Không chọn Show OK chỉ để giảm màu xấu trên danh sách monitor. Nếu người trực tin rằng OK nghĩa là có dữ liệu mới tốt, chính sách đó cần được giải thích rõ.

### 5.3. Count không có sự kiện cần một cách đọc riêng

Ví dụ log monitor đếm lỗi có thể đánh giá kết quả rỗng thành 0 theo loại query và cấu hình. Với điều kiện “số lỗi > 10”, zero không kích hoạt điều kiện đó. Với điều kiện “số sự kiện thành công < 1”, zero lại có thể là tín hiệu cần phản ứng.

Do đó, câu “không có dữ liệu thì monitor sẽ NO DATA” không đúng cho mọi query. Hãy kiểm tra kết quả truy vấn, kiểu phép đếm và chính sách missing data.

Một monitor đếm log lỗi cũng không tự chứng minh pipeline log đang hoạt động khi không thấy lỗi. Nếu mất pipeline làm mọi log biến mất, query lỗi có thể không phân biệt được trường hợp đó với một giai đoạn không phát sinh lỗi.

### 5.4. NO DATA có thể nghiêm trọng về vận hành

Mất dữ liệu của một tín hiệu quan trọng làm giảm khả năng phát hiện sự cố. Nó có thể cần phản ứng sớm, kể cả khi không có bằng chứng hệ thống đang hỏng.

Ví dụ, metric backup completion ngừng gửi trước hạn kiểm tra cần được điều tra theo lịch và kỳ vọng của job. Metric CPU của một máy đã được hủy theo kế hoạch có thể không cần đánh thức người trực.

Mức ưu tiên của NO DATA phụ thuộc vai trò tín hiệu và vòng đời tài nguyên. Không xếp nó thấp hơn ALERT một cách máy móc chỉ vì tên khác nhau.

## 6. NO DATA, skipped evaluation và nhóm không báo cáo

### 6.1. Một lần đánh giá bị bỏ qua không phải trạng thái thứ năm tương đương

Dữ liệu thưa, công thức không hợp lệ hoặc điều kiện dữ liệu không đủ có thể khiến một lần đánh giá bị bỏ qua. Khi đó, trạng thái trước có thể được giữ: OK vẫn OK, ALERT vẫn ALERT. [Troubleshooting Monitor Alerts](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/)

Vì vậy:

```text
Đang thấy OK
≠ luôn có một lần đánh giá mới thành công với giá trị tốt
```

Muốn kết luận, xem lần đánh giá gần nhất có thực hiện được không và dữ liệu của nhóm có mới không.

### 6.2. Nhóm mới chưa từng được thấy

Một multi alert monitor cần có các nhóm dữ liệu để đánh giá. “No groups found” có thể xuất hiện khi chưa từng có nhóm nào gửi, hoặc nhóm cũ đã ngừng báo cáo và bị loại khỏi trạng thái theo thời gian lưu giữ. Tình trạng đó khác NO DATA của query theo chính sách missing data. [Troubleshooting No Data — No Groups Found](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/#understanding-no-groups-found-vs-no-data)

Ví dụ, bạn tạo monitor cho `service:export-service` nhưng ứng dụng thực tế dùng tag `service:exporter`. Chờ NO DATA không phải cách tốt để xác nhận monitor đã nhận diện được dịch vụ.

Ngay khi tạo hoặc đổi scope, cần xác minh monitor nhìn thấy đúng nhóm kỳ vọng.

### 6.3. Non-reporting trên biểu đồ chuyển trạng thái

Một nhóm ngừng báo cáo hoặc chưa được đánh giá có thể được biểu diễn bằng đoạn non-reporting. Tài liệu Datadog phân biệt non-reporting với NO DATA. [Status Graphs — Non-reporting](https://docs.datadoghq.com/monitors/status/graphs/#non-reporting)

Đừng xem một đoạn nét đứt là trạng thái NO DATA chắc chắn. Hãy đọc chú giải, nhóm, khoảng thời gian và chính sách giữ nhóm.

### 6.4. Các nguyên nhân cần kiểm tra khi dữ liệu thiếu

| Nhóm nguyên nhân | Câu hỏi kiểm tra |
| --- | --- |
| Thu thập | Agent, collector hoặc ứng dụng có gửi không? |
| Phạm vi | Tag, tên metric và bộ lọc có khớp không? |
| Thời gian | Dữ liệu có đến muộn hoặc timestamp lệch không? |
| Cửa sổ | Có đủ điểm trong khoảng được đánh giá không? |
| Công thức | Tử số và mẫu số có hợp lệ cùng lúc không? |
| Vòng đời | Tài nguyên bị hủy hợp lệ hay biến mất bất thường? |
| Quyền và nguồn | Đang xem đúng site, nguồn và phạm vi truy vấn không? |

Không sửa mọi trường hợp bằng cách kéo dài thời gian chờ. Cần xác định mình đang chờ dữ liệu đến muộn, hay dữ liệu sẽ không bao giờ đến vì query sai.

## 7. Chính sách dữ liệu cần gắn với loại tín hiệu

### 7.1. Tín hiệu gửi đều

Heartbeat, metric runtime hoặc một phép đo định kỳ thường có kỳ vọng về nhịp gửi. Khi ngừng nhận, cần kiểm tra:

- Thành phần có còn tồn tại và được kỳ vọng chạy không?
- Nguồn có đang khởi động hoặc trong bảo trì không?
- Đường mạng và cấu hình gửi có thay đổi không?
- Những tín hiệu khác từ cùng nguồn có cùng biến mất không?

Nếu nhiều nguồn cùng mất ở cùng thời điểm, ưu tiên kiểm tra tầng thu thập hoặc tích hợp chung. Nếu chỉ một metric mất sau deployment, kiểm tra tên metric, tag và mã instrumentation.

### 7.2. Tín hiệu chỉ gửi khi có sự kiện

Một count lỗi có thể chỉ phát sinh khi có lỗi. Không có điểm mới có thể là hành vi bình thường theo cách triển khai đó.

Thiết kế cần làm rõ cách hệ thống phân biệt:

```text
Không có lỗi
và
Không còn nhận được tín hiệu lỗi vì nguồn đã mất
```

Có thể cần một metric tổng lưu lượng, heartbeat hoặc tín hiệu sức khỏe đường thu thập riêng. Không yêu cầu một query count lỗi đơn lẻ giải quyết mọi câu hỏi.

### 7.3. Nguồn dữ liệu đến muộn

Metric gửi bù có thể xuất hiện trên lịch sử sau khi một lần đánh giá đã thiếu dữ liệu. Evaluation delay dịch cửa sổ về quá khứ để chờ dữ liệu; full window cũng cần phù hợp với nguồn thưa hoặc gửi bù. [Adjusting No Data Alerts for Metric Monitors](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/)

Cần đo độ trễ thực tế và kiểm tra lại hành vi. Không tự đặt delay lớn cho mọi metric, vì điều đó cũng làm phản ứng với sự cố mới chậm hơn.

### 7.4. Tài nguyên có vòng đời ngắn

Pod hoặc worker tạm thời biến mất có thể là vòng đời bình thường. Monitor theo từng định danh ngắn hạn dễ tích lũy nhiều nhóm không còn báo cáo.

Hãy chọn đơn vị theo dõi gắn với yêu cầu vận hành: một deployment, queue, service hoặc một worker cụ thể khi thật sự cần. Vòng đời nhóm và việc giữ nhóm cần được thiết kế cùng chính sách NO DATA.

## 8. Trạng thái được theo dõi theo từng nhóm

### 8.1. Một monitor có thể chứa nhiều tình trạng cùng lúc

Giả sử monitor group by queue:

| Queue | Giá trị đánh giá | Tình trạng dữ liệu | Trạng thái nhóm |
| --- | --- | --- | --- |
| reports | 210 giây | Có dữ liệu mới | ALERT |
| invoices | 140 giây | Có dữ liệu mới | WARN |
| exports | 60 giây | Có dữ liệu mới | OK |
| archive | Không có giá trị | Đạt điều kiện missing data đã chọn | NO DATA |

Một nhãn tổng quan không thể thay thế việc đọc bốn nhóm này. Khi xử lý reports, cần giữ đúng scope reports; khi xử lý archive, cần điều tra tín hiệu mất thay vì mặc định nó cũng có tuổi job cao.

Trạng thái và kết quả đánh giá được Datadog theo dõi theo nhóm. [Troubleshooting Monitor Alerts — Status by Group](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/#how-status-is-tracked)

### 8.2. Phân biệt trạng thái hiện tại và sự kiện quá khứ

Bạn có thể đang xem cảnh báo lúc 09:00 trong khi nhóm hiện tại đã OK. Trên giao diện trạng thái, chấm màu hoặc nhãn cạnh nhóm có thể biểu thị trạng thái hiện tại, còn điểm hoặc sự kiện đang chọn thuộc quá khứ.

Khi bàn giao, ghi rõ:

```text
Sự kiện lúc 09:00: queue reports chuyển WARN → ALERT.
Hiện tại lúc 09:20: queue reports đã OK.
```

Một ảnh chụp màn hình không ghi thời gian dễ làm hai người thảo luận về hai trạng thái khác nhau.

### 8.3. Group by thay đổi đơn vị đánh giá

Monitor theo region có thể phát hiện một region xấu mà giá trị toàn dịch vụ che mất. Monitor theo host có thể tạo cảnh báo cho từng host. Nhưng càng nhiều dimension không luôn càng tốt.

Chọn group by dựa trên đơn vị có thể sở hữu và xử lý. Nếu thêm một tag không ổn định hoặc không có mặt trên dữ liệu, phạm vi đánh giá có thể không giống điều bạn mong đợi.

Một trường hợp đáng kiểm tra là dashboard hiển thị series thiếu tag dưới dạng N/A, trong khi metric monitor không đánh giá chúng như các nhóm hợp lệ thông thường. [Troubleshooting No Data — Tags](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/#tags-contain-n-a-values)

### 8.4. Nhóm thông báo có thể khác mức chi tiết của query

Không suy số lượng nhóm chỉ từ số tin nhận được. Monitor có thể truy vấn nhiều nhóm nhưng cấu hình thông báo ở mức gộp phù hợp.

Khi nhận một thông báo tổng hợp, người trực cần mở trang trạng thái để biết những nhóm cụ thể đang WARN, ALERT hoặc NO DATA. Tránh xử lý toàn bộ tài nguyên khi chỉ một nhóm bị ảnh hưởng.

## 9. Trạng thái, thông báo, mute và Resolve

### 9.1. Có trạng thái xấu chưa chắc bạn đã nhận tin

Một monitor ALERT nhưng không có tin ở kênh mong muốn cần được kiểm tra theo hai nhánh:

1. Trạng thái và sự kiện có đúng như dự kiến không?
2. Routing, người nhận, điều kiện nội dung và tích hợp có gửi được không?

Nếu trạng thái đúng, giảm threshold không sửa được lỗi gửi. Nếu trạng thái chưa được kích hoạt, kiểm tra tích hợp trước cũng chưa giải thích được logic điều kiện.

Một tin thử chủ yếu giúp kiểm tra đường gửi và nội dung. Nó không tự chứng minh query sẽ tạo chuyển trạng thái đúng khi dữ liệu thật thay đổi.

### 9.2. Mute không làm đại lượng trở lại bình thường

Downtime trong Datadog im lặng thông báo nhưng không ngăn monitor chuyển trạng thái. [Downtimes](https://docs.datadoghq.com/monitors/downtimes/)

Do đó, một nhóm vẫn có thể ALERT trong thời gian bảo trì đã mute. Sau bảo trì, cần kiểm tra trạng thái thực và dữ liệu thay vì cho rằng hết mute đồng nghĩa hết lỗi.

Bản bàn giao nên phân biệt:

| Nội dung | Ví dụ |
| --- | --- |
| Trạng thái dữ liệu | Queue reports đang ALERT |
| Trạng thái thông báo | Đang được mute trong cửa sổ bảo trì |
| Tình trạng xử lý | Đội vận hành đang kiểm tra worker |
| Kết quả cần xác nhận | Job tiếp tục xử lý, tuổi job giảm, dữ liệu đến đều |

### 9.3. Resolve thủ công là thay đổi tạm thời

Datadog cho phép Resolve để tạm đặt trạng thái OK tới lần đánh giá tiếp theo. Nếu dữ liệu vẫn phù hợp ALERT, monitor có thể chuyển lại ALERT. Thao tác từ sự kiện tác động nhóm liên quan; thao tác từ header có phạm vi toàn bộ nhóm của monitor. [Status Events — Resolve](https://docs.datadoghq.com/monitors/status/events/#resolve)

Resolve không phải nút “đã nhận việc” hay lệnh làm monitor bỏ qua điều kiện. Nó cũng không sửa ứng dụng hoặc đường thu thập.

Nếu vừa Resolve rồi thấy ALERT trở lại, trước tiên kiểm tra điều kiện còn đúng không. Không nên lặp lại Resolve để làm danh sách có vẻ sạch.

### 9.4. Auto-resolve không chứng minh phục hồi dữ liệu

Một số cấu hình có thể tự resolve sau thời gian không còn dữ liệu. Đây là quyết định vận hành cho tín hiệu hoặc vòng đời phù hợp, không phải bằng chứng đã có phép đo mới dưới ngưỡng.

Khi một sự kiện được đóng bởi auto-resolve, bản ghi nên nói rõ nguyên nhân đóng. Nếu nhóm cần chứng minh dịch vụ đã phục hồi, kiểm tra tín hiệu tác động và dữ liệu mới riêng.

### 9.5. Nhắc lại không phải sự cố mới

Renotify phục vụ việc nhắc về tình trạng đang tồn tại theo cấu hình. Một lần nhắc lại ALERT không tự là một lần tái phát sau phục hồi.

Khi đếm sự cố hoặc bàn giao, phân biệt chuyển trạng thái mới, tin nhắc lại và việc nhiều nhóm cùng đạt điều kiện.

## 10. Viết thông báo đúng với trạng thái

### 10.1. Nội dung cần nói được điều gì?

Một thông báo có ích thường cho biết:

- Nhóm và phạm vi chịu ảnh hưởng.
- Trạng thái hiện tại hoặc chuyển trạng thái.
- Đại lượng, giá trị và điều kiện liên quan.
- Dữ liệu còn mới hay đang thiếu.
- Việc đầu tiên người nhận cần kiểm tra.
- Liên kết tới monitor, dashboard và runbook đúng phạm vi.

NO DATA nên dẫn tới kiểm tra đường quan sát. ALERT do tuổi job cao nên dẫn tới kiểm tra xử lý và ảnh hưởng. Hai nội dung không nên giống nhau chỉ khác màu.

### 10.2. Dùng conditional variables theo trạng thái

Datadog hỗ trợ các khối như is_alert, is_warning, is_no_data, is_recovery và is_alert_to_warning. Các khối trạng thái nên tách riêng và có cặp đóng tương ứng. [Notification Variables](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

Ví dụ nội dung để điều chỉnh trong môi trường học:

```text
{{#is_alert}}
ALERT: Tuổi job của queue {{queue.name}} đang ở mức cần xử lý.
Kiểm tra backlog, worker và dependency trong cùng khoảng thời gian.
{{/is_alert}}

{{#is_warning}}
WARN: Tuổi job của queue {{queue.name}} đang tăng.
Kiểm tra tiến độ xử lý và xu hướng trước khi vượt mức alert.
{{/is_warning}}

{{#is_no_data}}
NO DATA: Không có dữ liệu phù hợp cho queue {{queue.name}} theo chính sách monitor.
Kiểm tra nguồn gửi, tag, timestamp và vòng đời queue.
Chưa thể kết luận queue rỗng hay hoạt động bình thường.
{{/is_no_data}}

{{#is_alert_to_warning}}
Đã thoát mức ALERT nhưng queue {{queue.name}} vẫn ở WARN.
Tiếp tục theo dõi và kiểm tra điều kiện warning recovery.
{{/is_alert_to_warning}}

{{#is_recovery}}
Monitor ghi nhận một chuyển trạng thái phục hồi.
Đối chiếu trạng thái nhóm, dữ liệu mới và tác động thực tế.
{{/is_recovery}}
```

Ví dụ giả định query có group by queue, nên biến nhóm tương ứng có thể được dùng. Cần preview với đúng loại monitor và dữ liệu trước khi áp dụng. Thêm người nhận hoặc routing đã được tổ chức cho phép; đoạn trên chưa cấu hình một đích gửi cụ thể.

### 10.3. Phục hồi NO DATA là phục hồi khả năng quan sát

Tín hiệu quay lại sau NO DATA không luôn có nghĩa đại lượng đã tốt. Dữ liệu mới có thể đang vượt ngưỡng.

Vì vậy, nội dung phục hồi dữ liệu nên tránh câu “Dịch vụ đã bình thường” khi chưa kiểm tra. Có thể viết “Đã nhận lại dữ liệu; xem trạng thái và giá trị hiện tại của nhóm”.

Các biến recovery riêng giúp phân biệt loại chuyển trạng thái. Khi dùng điều kiện nội dung, cần kiểm tra mọi nhánh để không bỏ sót tin NO DATA hoặc ALERT → WARN.

### 10.4. Chỉ có khối ALERT có thể bỏ trống nhánh khác

Nếu toàn bộ nội dung và người nhận chỉ nằm trong is_alert, một sự kiện WARN hoặc NO DATA có thể không có nội dung hay đích nhận như mong muốn.

Khi thiết kế thông báo, lập bảng nhánh cần kiểm tra:

| Chuyển trạng thái hoặc sự kiện | Nội dung dự kiến | Người chịu trách nhiệm |
| --- | --- | --- |
| OK → WARN | Cảnh báo sớm, hướng kiểm tra | Đội sở hữu dịch vụ |
| WARN hoặc OK → ALERT | Ảnh hưởng và phản ứng ưu tiên | Người trực phù hợp |
| ALERT → WARN | Đã giảm mức, còn cần theo dõi | Đội đang xử lý |
| WARN hoặc ALERT → OK | Kiểm tra phục hồi | Người đang theo dõi sự cố |
| Có dữ liệu → NO DATA | Điều tra tín hiệu mất | Chủ sở hữu nguồn và thu thập |
| Nhận lại dữ liệu | Xác nhận quan sát và trạng thái mới | Người đang xử lý |

Bảng là thiết kế quy trình. Hành vi gửi thực tế cần được kiểm tra theo loại monitor, lịch và routing đã cấu hình.

## 11. Đọc trang trạng thái trong Datadog

Trang monitor status là điểm bắt đầu để xem đồ thị, sự kiện và ngữ cảnh cảnh báo. Có thể chọn nhóm để thu hẹp điều tra. [Monitor Status Page](https://docs.datadoghq.com/monitors/status/)

### 11.1. Bắt đầu từ nhóm và thời điểm

Khi nhận tin:

1. Mở monitor từ thông báo.
2. Xác nhận monitor type và query.
3. Chọn nhóm đã kích hoạt.
4. Chọn khoảng quanh thời điểm sự kiện.
5. Ghi trạng thái hiện tại và trạng thái tại sự kiện.

Đừng để một nhóm khác đang ALERT làm bạn hiểu nhầm rằng nhóm trong thông báo chưa phục hồi.

### 11.2. Xem ba góc nhìn dữ liệu

| Góc nhìn | Mục đích |
| --- | --- |
| Source Data | Kiểm tra dữ liệu query trả về |
| Evaluated Data | Xem giá trị sau cấu hình đánh giá |
| Transitions | Xem các chuyển trạng thái theo thời gian và nhóm |

Ví dụ source có một đỉnh cao, nhưng evaluated average vẫn thấp hơn alert threshold. Trong trường hợp khác, source mới đã giảm nhưng evaluated max còn giữ đỉnh cũ.

Giao diện và tên tab có thể khác theo loại monitor hoặc trang trạng thái đang dùng. Hãy tìm vai trò tương ứng thay vì chỉ nhớ vị trí nút.

### 11.3. Xem sự kiện chuyển trạng thái

Đọc các sự kiện liên quan:

- Khi nào từ OK sang WARN?
- Khi nào tăng lên ALERT?
- Có đổi query hoặc threshold gần đó không?
- Có downtime hoặc Resolve thủ công không?
- NO DATA bắt đầu trước hay sau tác động?
- Những nhóm nào cùng thay đổi?

Mốc deployment hoặc thay đổi cấu hình là manh mối để kiểm tra. Sự gần nhau về thời gian chưa đủ chứng minh nguyên nhân.

### 11.4. Ghi kết luận ở mức bằng chứng cho phép

Các kết luận có độ chắc khác nhau:

```text
Đã quan sát:
Queue reports chuyển ALERT lúc 09:10.
Giá trị đánh giá vượt 180 giây.
Worker vẫn gửi heartbeat.

Giả thuyết:
Tốc độ xử lý giảm do dependency.

Chưa xác minh:
Dependency nào và vì sao chậm.
```

Một trạng thái monitor không thay thế các bước xác minh cuối cùng này.

## 12. Tình huống xuyên suốt: queue báo cáo vừa chậm vừa mất tín hiệu

### 12.1. Cấu hình giả định

Nhóm vận hành có:

- Một monitor tuổi job theo queue.
- Warning > 120 giây.
- Alert > 180 giây.
- Alert recovery 150 giây.
- Warning recovery 90 giây.
- Một chính sách thiếu dữ liệu đã được chọn và kiểm thử để hiển thị, thông báo NO DATA.
- Tín hiệu heartbeat riêng từ bộ thu queue.

Các số dưới đây là giá trị đánh giá trong các lần có dữ liệu hợp lệ. Không suy chúng trực tiếp từ một điểm gauge thô.

### 12.2. Giai đoạn tăng tuổi job

| Thời điểm minh họa | Quan sát | Trạng thái |
| --- | --- | --- |
| 09:00 | Tuổi job 60 giây | OK |
| 09:05 | Tuổi job 140 giây | WARN |
| 09:10 | Tuổi job 210 giây | ALERT |
| 09:15 | Tuổi job 160 giây | ALERT |

Ở 09:15, người trực thấy giá trị đã thấp hơn 180 nhưng vẫn ALERT. Điều này phù hợp với alert recovery 150.

Hành động cần làm là kiểm tra xu hướng xử lý và điều kiện phục hồi, không Resolve chỉ vì đã xuống dưới ngưỡng alert.

### 12.3. Giai đoạn mất tín hiệu

Sau 09:15, cả metric tuổi job và heartbeat của bộ thu ngừng đến. Khi các điều kiện missing data của cấu hình được đáp ứng, monitor thể hiện NO DATA.

Khoảng chờ cụ thể không được suy từ bảng này; nó phụ thuộc monitor type, cửa sổ, delay và chính sách dữ liệu đã chọn.

Việc chuyển ALERT → NO DATA không phải bằng chứng queue đã hết chậm. Hai điều được biết là:

1. Trước khi mất tín hiệu, queue còn ở tình trạng cần xử lý.
2. Hiện không đủ dữ liệu để tiếp tục quan sát theo quy tắc.

Người trực cần giữ cả bối cảnh sự cố trước đó và nhánh điều tra đường thu thập.

### 12.4. Chọn ưu tiên điều tra

Kiểm tra nguồn độc lập cho thấy ứng dụng vẫn đang nhận yêu cầu xuất báo cáo. Không có dữ liệu queue không thể được coi là queue rỗng.

Nhóm kiểm tra bộ thu và phát hiện cấu hình kết nối đã thay đổi. Đây là một nguyên nhân của mất quan sát; nó chưa giải quyết nguyên nhân queue chậm trước đó.

Một sự cố có thể có hai phần:

- Xử lý báo cáo chậm.
- Đường quan sát queue bị gián đoạn.

Đóng phần thứ hai không tự đóng phần thứ nhất.

### 12.5. Dữ liệu quay lại

Bộ thu gửi lại, và giá trị đánh giá phù hợp cho biết tuổi job đang ở 220 giây. Monitor cần được đọc theo dữ liệu và quy tắc trạng thái hiện tại; không kết luận OK chỉ vì vừa có tín hiệu trở lại.

Sau khi khắc phục năng lực xử lý:

```text
Giá trị đánh giá giảm qua vùng recovery.
Dữ liệu tiếp tục đến đều.
Tuổi job và backlog giảm.
Kết quả xuất báo cáo được xác nhận.
```

Lúc này mới có bằng chứng mạnh hơn để xác nhận dịch vụ đã phục hồi. Thông báo phục hồi dữ liệu và thông báo phục hồi tác động cần diễn đạt khác nhau.

## 13. Quy trình phản ứng theo trạng thái

### 13.1. Khi OK

- Nếu đang điều tra sự cố, kiểm tra nhóm có dữ liệu mới và điều kiện đã thực sự tốt chưa.
- Nếu trạng thái vừa đổi bởi Resolve hoặc auto-resolve, ghi rõ điều đó.
- Đối chiếu tín hiệu tác động người dùng nếu cần xác nhận phục hồi.
- Kiểm tra scope để bảo đảm đang nhìn đúng thành phần.

OK là điểm dữ liệu trong quá trình đánh giá, không phải lý do bỏ qua bằng chứng lỗi từ nguồn khác.

### 13.2. Khi WARN

- Kiểm tra xu hướng và mức ảnh hưởng.
- Xác định có hành động sớm nào đã được thống nhất.
- Xem cảnh báo có tập trung ở một nhóm hay xuất hiện rộng.
- Ghi nhận nếu cảnh báo không có giá trị để người sở hữu cải thiện sau.

Không biến mọi WARN thành mức khẩn cấp tương đương ALERT. Cũng không bỏ qua tất cả WARN nếu chúng đã được thiết kế để ngăn tác động lớn hơn.

### 13.3. Khi ALERT

- Xác nhận nhóm, thời điểm và giá trị đánh giá.
- Đánh giá tác động và ưu tiên phản ứng.
- Mở bằng chứng liên quan trong đúng scope.
- Kiểm tra các thay đổi và dependency theo giả thuyết.
- Theo dõi cả điều kiện alert lẫn recovery khi xử lý.

Tránh điều chỉnh ngưỡng chỉ để làm mất trạng thái trong lúc chưa hiểu điều kiện. Nếu monitor sai cấu hình, ghi lại bằng chứng và quyết định thay đổi rõ ràng.

### 13.4. Khi NO DATA

- Xác định nguồn có được kỳ vọng gửi ở thời điểm đó không.
- Kiểm tra nguồn độc lập: heartbeat, request, logs hoặc inventory tài nguyên.
- So scope và tag hiện tại với cấu hình monitor.
- Kiểm tra thời điểm gửi, đến và cửa sổ đánh giá.
- Xem nhóm chưa từng xuất hiện, đã bị loại hay vừa ngừng báo cáo.
- Khôi phục khả năng quan sát rồi đánh giá lại tình trạng dịch vụ.

Không chèn default_zero hoặc đổi sang Show OK chỉ để hết NO DATA khi chưa có một lý do dữ liệu rõ ràng.

## 14. Các lỗi diễn giải thường gặp

| Diễn giải sai | Vì sao dễ sai | Cách kiểm tra |
| --- | --- | --- |
| OK nghĩa là mọi chức năng đều tốt | Monitor chỉ có một phạm vi và điều kiện | Đọc query, group và tín hiệu tác động |
| WARN luôn phải có trước ALERT | Giá trị có thể nhảy trực tiếp qua ngưỡng | Xem evaluated value và timeline |
| Dưới alert threshold là đã OK | Còn recovery threshold và warning | Đọc toàn bộ ngưỡng |
| ALERT chỉ ra nguyên nhân gốc | Nó chỉ ra điều kiện đạt | Kiểm tra traces, logs và dependency |
| NO DATA bằng 0 | Không có quan sát khác giá trị đo bằng 0 | Xác nhận hợp đồng nguồn |
| Không có log lỗi chứng minh pipeline khỏe | Cùng query có thể không thấy sự kiện khi pipeline mất | Dùng tín hiệu quan sát bổ sung |
| OK hiện tại chứng minh mọi lần đều đánh giá tốt | Trạng thái có thể được giữ khi skipped | Xem lần đánh giá và dữ liệu mới |
| No groups found là NO DATA bình thường | Có thể monitor chưa từng thấy nhóm kỳ vọng | Kiểm tra khởi tạo, tag và vòng đời nhóm |
| Một nhóm OK nghĩa là monitor đã hết vấn đề | Nhóm khác có thể còn WARN, ALERT hoặc NO DATA | Xem danh sách nhóm |
| Mute làm monitor OK | Mute tác động thông báo | Xem trạng thái dữ liệu riêng |
| Resolve nghĩa là đã xác nhận phục hồi | Có thể chỉ đổi trạng thái tới lần đánh giá tiếp theo | Kiểm tra điều kiện còn đúng không |
| Hết NO DATA nghĩa là hết sự cố | Dữ liệu quay lại có thể đang xấu | Đọc giá trị và trạng thái mới |
| Tin nhắc lại là sự cố mới | Có thể là renotify của cùng trạng thái | Xem chuyển trạng thái và event |

## 15. Bài thực hành

### Phần A: Đọc chuỗi có recovery threshold

Cấu hình:

```text
Warning > 100
Alert > 160
Warning recovery = 80
Alert recovery = 130
```

Bắt đầu OK, có dữ liệu hợp lệ đều, không có chính sách đặc biệt khác. Xác định trạng thái sau mỗi giá trị:

```text
50 → 120 → 180 → 145 → 120 → 90 → 70
```

Kết quả đối chiếu:

```text
OK → WARN → ALERT → ALERT → WARN → WARN → OK
```

Giải thích vì sao 145 vẫn ALERT và 90 vẫn WARN. Nêu một giá trị có thể làm ALERT chuyển thẳng về OK trong cấu hình này.

### Phần B: Thiếu dữ liệu theo ba cách khác nhau

Một queue đang có 20 job. Viết cách phân biệt:

1. Nguồn gửi queue depth = 0 sau khi xử lý xong.
2. Nguồn không gửi thêm điểm.
3. Query không khớp vì đổi tag queue.

Đối với mỗi trường hợp, ghi bằng chứng cần xem và trạng thái có thể xuất hiện tùy chính sách. Không gán một trạng thái cố định khi chưa biết loại query và cấu hình missing data.

### Phần C: Nhiều nhóm

Monitor có:

```text
queue-a: OK, có dữ liệu mới
queue-b: ALERT, có dữ liệu mới
queue-c: NO DATA theo chính sách
```

Viết ba câu bàn giao, mỗi câu nói rõ trạng thái và hành động tiếp theo của một queue. Tránh câu “monitor hỏng” hoặc “toàn bộ queue lỗi” khi dữ liệu không cho phép kết luận như vậy.

### Phần D: Kiểm tra thông báo theo nhánh

Trong môi trường học, chuẩn bị nội dung cho:

- OK → WARN.
- WARN → ALERT.
- ALERT → WARN.
- WARN → OK.
- NO DATA.
- Nhận lại dữ liệu sau NO DATA.

Kiểm tra cặp mở/đóng conditional variables và người nhận của từng nhánh. Không dùng một câu phục hồi chung để khẳng định dịch vụ khỏe cho mọi chuyển trạng thái.

### Phần E: Thử một vòng đời dữ liệu có kiểm soát

Với metric thử nghiệm trong sandbox:

1. Gửi giá trị bình thường và xác nhận query nhìn thấy nhóm.
2. Tạo điều kiện warning trong phạm vi an toàn.
3. Tạo điều kiện alert.
4. Đưa giá trị về vùng chưa đạt recovery rồi quan sát.
5. Đưa giá trị xuống dưới recovery.
6. Ngừng tín hiệu thử theo kế hoạch, quan sát chính sách missing data.
7. Khôi phục tín hiệu và xem giá trị, trạng thái mới.

Chỉ sử dụng đích thông báo được phép trong môi trường học. Không tạo gián đoạn nguồn sản xuất để thử NO DATA.

Sản phẩm của bài thực hành là một bảng có thời điểm, giá trị đánh giá, dữ liệu có/không, trạng thái trước, trạng thái sau và thông báo quan sát được.

## 16. Câu hỏi tự kiểm tra

1. OK của một monitor chứng minh được điều gì trong phạm vi của nó?
2. Khi nào một nhóm có thể chuyển trực tiếp từ OK sang ALERT?
3. Vì sao giá trị dưới alert threshold vẫn có thể giữ ALERT?
4. ALERT → WARN khác ALERT → OK về ý nghĩa vận hành ra sao?
5. Giá trị 0 khác kết quả không có dữ liệu như thế nào?
6. Vì sao monitor count lỗi cần được đọc khác một metric heartbeat?
7. Skipped evaluation ảnh hưởng thế nào tới trạng thái trước đó?
8. No groups found khác NO DATA ở đâu?
9. Vì sao cần xem trạng thái từng nhóm và thời điểm cụ thể?
10. Mute và Resolve tác động lên những phần nào?
11. Khi dữ liệu quay lại sau NO DATA, cần xác nhận gì trước khi nói dịch vụ đã phục hồi?
12. Nội dung nào cần có trong thông báo NO DATA để hỗ trợ người trực?

Bạn hiểu đúng bốn trạng thái khi có thể giải thích chúng bằng phạm vi, giá trị đánh giá, lịch sử chuyển trạng thái và tình trạng dữ liệu. Cách đọc đó giúp phản ứng vào đúng vấn đề: điều kiện vận hành xấu, khả năng quan sát bị mất hoặc chính sách trạng thái cần được điều chỉnh.
