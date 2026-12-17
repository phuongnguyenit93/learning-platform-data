# Theo dõi replication lag và giới hạn lưu giữ log nguồn

Một luồng CDC có thể vẫn báo RUNNING trong khi dữ liệu đích chậm nhiều giờ. Nguy hiểm hơn, consumer có thể sắp mất khả năng đọc tiếp vì log cần thiết đã gần hết hạn hoặc nguồn sắp hết dung lượng. Một biểu đồ lag giảm cũng chưa đủ để kết luận báo cáo đã bắt kịp: lớp raw có thể nhận nhanh nhưng tác vụ áp dụng và các mô hình phục vụ vẫn còn tồn đọng.

Theo dõi replication lag cần trả lời đồng thời ba câu hỏi: dữ liệu đang chậm ở đâu, đường tiếp tục còn tồn tại bao lâu và hệ thống có đủ năng lực thu hẹp khoảng cách hay không. Bài này xây dựng cách đo, dự báo và phản ứng cho pipeline CDC vào warehouse hoặc lakehouse, có biến đổi bằng Spark, dbt và điều phối theo thực hành DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Định nghĩa replication lag theo ranh giới xử lý và đơn vị đo cụ thể.
- Phân biệt độ trễ truyền dữ liệu, tuổi bản ghi gần nhất và độ mới của sản phẩm.
- Xác định phần log nguồn còn cần, retention thực tế và khoảng an toàn trước khi mất đường tiếp tục.
- Ước lượng thời gian bắt kịp từ tốc độ phát sinh và tốc độ xử lý.
- Thiết kế cảnh báo có xét thời gian phản ứng, dữ liệu đo bị thiếu và nhiều consumer.
- Xử lý các tình huống tăng lag, áp lực dung lượng, hết log và phục hồi mà không che phần dữ liệu bị thiếu.

Các tên metric, con số và cấu hình bên dưới là minh họa thiết kế. Chúng không phải tên tùy chọn hay bảo đảm mặc định của một connector, cơ sở dữ liệu hoặc định dạng lakehouse cụ thể.

## 2. Replication lag phải gắn với một ranh giới

### 2.1. Một pipeline có nhiều tiến độ

Xét tuyến xử lý:

```text
Nguồn commit thay đổi
  → connector đọc log
  → raw được giữ bền vững
  → bảng trạng thái/fact áp dụng thay đổi
  → mô hình tổng hợp hoàn tất
  → phiên bản dữ liệu được công bố cho người dùng
```

Mỗi mũi tên có thể có hàng đợi, retry, commit và checkpoint riêng. Vì vậy, cần nói rõ đang đo lag tiếp nhận, lag áp dụng hay lag công bố.

| Ranh giới đo | Điều muốn biết | Chưa tự chứng minh |
|---|---|---|
| Nguồn → reader | Connector đã đọc tới đâu? | Dữ liệu sống sót sau khi reader chết |
| Nguồn → raw durable | Bao nhiêu thay đổi chưa có bản lưu có thể replay? | Fact/bảng đích đã được cập nhật |
| Raw → applied | Bao nhiêu dữ liệu đã nhận nhưng chưa áp đúng? | Mọi mô hình và báo cáo đã sẵn sàng |
| Applied → published | Phần biến đổi/công bố còn chậm bao nhiêu? | Nguồn không còn cập nhật muộn |
| Nguồn → published | Người dùng nhận thay đổi nguồn sau bao lâu? | Mọi lịch sử trước đó đều được đối soát |

Một trường `replication_lag` chung không cho biết nút thắt thuộc connector, sink hay phần công bố. Khi vận hành, tên và tài liệu metric phải nêu ranh giới.

### 2.2. Ranh giới đã xác nhận khác bản ghi lớn nhất nhìn thấy

Giả sử tác vụ song song hoàn tất thay đổi ở vị trí sau trong khi một phần trước đó còn lỗi. Lấy `MAX(position)` của các bản ghi hoàn tất có thể làm lag có vẻ thấp dù còn một khoảng chưa được áp dụng.

Mốc “đã áp dụng tới X” phải theo semantics nguồn, có bằng chứng phần bắt buộc tới X đã hoàn tất. Nếu hệ thống giữ nhiều khoảng tiến độ, dashboard cần phản ánh khoảng còn thiếu và ranh giới đầy đủ đã xác nhận.

Tương tự, reader đã nhận dữ liệu vào RAM không có nghĩa raw đã bền vững. Số đo đọc nhanh không được dùng thay số đo bảo vệ đường khôi phục.

## 3. Chọn đơn vị đo đúng câu hỏi

### 3.1. Lag theo vị trí

Vị trí nguồn có thể là token, chuỗi, cấu trúc nhiều thành phần, số thứ tự hoặc vị trí byte theo giao thức. Chỉ lấy hiệu hai vị trí khi nguồn định nghĩa phép tính đó và kết quả có đơn vị rõ.

Không mặc định:

```text
position_head - position_consumer = số giây chậm
position lớn hơn = có thể so giữa mọi nguồn/partition
khoảng số không xuất hiện = log đã mất
```

Với offset theo partition, phải giữ đúng partition và generation tương ứng. Với token không có phép trừ, dùng API/metric được hỗ trợ hoặc chuyển sang một số đo khác có căn cứ.

### 3.2. Lag theo lượng công việc

Có thể đo backlog bằng số change, transaction hoặc byte. Các đơn vị trả lời những câu hỏi khác nhau:

- Change count cho biết số thay đổi, nhưng một thay đổi có thể rất lớn.
- Transaction count giúp quan sát công việc theo giao dịch, nhưng transaction có kích thước rất khác nhau.
- Byte backlog giúp đánh giá đường truyền và áp lực lưu trữ khi biết byte thuộc lớp nào.

Không so tốc độ byte đã nén ở raw với tốc độ byte log chưa nén rồi tính thời gian bắt kịp trực tiếp. Cũng không lấy số dòng đích làm số change nguồn nếu có update, delete, lọc hoặc ghép nhiều sự kiện.

### 3.3. Lag theo thời gian

Với một thay đổi xác định, có thể ghi:

```text
source_commit_at
raw_durable_at
applied_at
published_at
```

Khi timestamp có nghĩa và đồng hồ đủ tin cậy:

```text
Độ trễ tiếp nhận = raw_durable_at - source_commit_at
Độ trễ áp dụng sau raw = applied_at - raw_durable_at
Độ trễ công bố sau apply = published_at - applied_at
Độ trễ đầu cuối = published_at - source_commit_at
```

Đây là thời gian đi qua pipeline của thay đổi đã quan sát được. Nó không tự cho biết có bao nhiêu thay đổi chưa tới hoặc một thay đổi cũ đang bị chặn ở đâu.

Ngoài phân bố độ trễ của các thay đổi đã hoàn tất, cần tuổi phần pending cũ nhất, backlog và phạm vi nguồn đã được bao phủ. Chỉ nhìn các bản ghi xử lý thành công có thể bỏ qua chính phần đang mắc kẹt.

### 3.4. Event time không thay source commit time

Một thanh toán có event time hôm qua nhưng được cập nhật ở nguồn hôm nay không nhất thiết bị CDC chậm một ngày. Event time diễn tả nghiệp vụ; commit time diễn tả thời điểm thay đổi được nguồn xác nhận theo hợp đồng.

Theo dõi dữ liệu muộn theo nghiệp vụ vẫn cần thiết, nhưng phải tách khỏi độ trễ sao chép. Nếu không, người vận hành có thể sửa connector cho một vấn đề thuộc quy trình nhập liệu nguồn.

## 4. Nguồn ít hoạt động và bẫy tuổi bản ghi cuối

### 4.1. Không có change mới không đồng nghĩa connector chậm

Nếu nguồn không có thay đổi trong hai giờ, `now - last_received_event_time` có thể tăng hai giờ dù consumer đã bắt kịp hoàn toàn. Metric đó là tuổi sự kiện gần nhất theo cách đo đã chọn, chưa phải bằng chứng replication lag.

Ngược lại, một bảng liên tục nhận bản ghi mới không chứng minh bảng khác cùng pipeline đã đủ. Một change mới đến có thể chỉ thuộc phạm vi không bị lỗi.

Nên đặt cạnh nhau:

```text
Head nguồn đã quan sát và thời điểm quan sát
Ranh giới tiếp nhận bền vững đã xác nhận
Trạng thái có/không có backlog theo phạm vi
Tuổi dữ liệu đo và trạng thái connector
Tuổi phần pending lâu nhất
```

### 4.2. Heartbeat phải đi qua ranh giới cần kiểm tra

Một heartbeat chỉ được phát bởi tiến trình giám sát có thể cho biết tiến trình đó còn sống. Nó không tự kiểm tra đường CDC từ nguồn qua raw tới đích.

Heartbeat đi qua cùng tuyến dữ liệu có thể giúp đo tiến độ hoặc độ trễ của tuyến theo bảo đảm thực tế. Tuy nhiên, cần biết nó bao phủ partition/bảng nào, có giữ thứ tự với change nghiệp vụ không và có thể vượt phần pending hay không.

Không suy “heartbeat đã đến, mọi giao dịch trước đó của mọi bảng đã áp dụng” nếu thiết kế không bảo đảm điều đó. Nếu heartbeat không thể đại diện cho toàn phạm vi, dùng nó cho tính sống của tuyến và giữ phép kiểm tra đầy đủ riêng.

### 4.3. Clock skew và timestamp không hợp lệ

Nếu đồng hồ nguồn đi trước máy đo, lag có thể âm. Không ép tất cả số âm về 0 rồi coi hệ thống tốt. Cần xác định timestamp đến từ đâu, được ghi khi nào và đồng hồ có vấn đề hay không.

Một source commit timestamp cũng có thể có độ phân giải hạn chế hoặc cách biểu diễn riêng. Không dùng timestamp làm khóa duy nhất hoặc cursor thay cho position nguồn chỉ vì nó thuận tiện trên dashboard.

## 5. Retention cấu hình và khả năng đọc lại thực tế

### 5.1. Thời hạn đặt trong cấu hình chưa đủ

“Giữ log 24 giờ” là một chính sách hoặc mục tiêu cấu hình, không tự chứng minh vị trí cần đọc hiện vẫn truy cập được. Cơ chế thực tế có thể còn chịu ràng buộc bởi dung lượng, consumer, tác vụ dọn log, backup, transaction dài hoặc điều kiện vận hành khác.

Phải xác minh bằng cơ chế được nguồn/connector hỗ trợ:

- Vị trí đầu tiên còn đọc lại được cho đường CDC đang dùng.
- Vị trí nguồn cần tiếp tục, gồm context mà connector cần.
- Dung lượng log đang giữ, tốc độ tăng và các giới hạn liên quan.
- Trạng thái consumer/subscription hoặc cơ chế tương đương.
- Lỗi hoặc trạng thái cho biết checkpoint đã nằm ngoài lịch sử còn phục vụ.

Log còn trên đĩa không tự nghĩa connector có quyền hoặc có giao thức để đọc lại phần đó. Ngược lại, một khoảng token không liên tiếp chưa đủ kết luận dữ liệu đã bị dọn.

### 5.2. Hai kiểu rủi ro cần phân biệt

Có hệ thống có thể dọn phần cũ theo chính sách, khiến consumer chậm mất đường tiếp tục. Có cơ chế giữ log cần cho consumer và tạo áp lực dung lượng lên nguồn nếu consumer không tiến. Một hệ thống có thể có nhiều giới hạn tác động cùng lúc.

Cần tìm hiểu hành vi thực tế khi chạm giới hạn: chặn ghi, báo lỗi, vô hiệu hóa consumer, dọn lịch sử hay hành vi khác theo nền tảng. Không mặc định mọi nguồn đều mất log hoặc đều giữ log vô hạn.

Việc tăng thời hạn giữ có thể giảm rủi ro gap nhưng làm nguồn giữ nhiều tài nguyên hơn. Thay đổi cần được lập kế hoạch cùng owner nguồn và phải có năng lực xử lý phù hợp sau đó.

### 5.3. Định nghĩa vị trí sớm nhất còn cần

Đường tiếp tục có thể cần đọc từ ranh giới trước checkpoint hiển thị: chẳng hạn context giao dịch, phase snapshot hoặc phạm vi chưa được lưu đầy đủ. Hãy lấy vị trí cần thực sự theo semantics connector, không suy từ một hàng cuối ở đích.

Nếu đã có raw đầy đủ và bền vững để replay, phần chưa áp dụng có thể không còn cần log nguồn, với điều kiện thiết kế cho phép xác nhận nguồn tại ranh giới raw đó. Khi ấy rủi ro chuyển một phần sang retention và độ bền của raw.

Không ACK nguồn dựa trên dữ liệu còn trong RAM hoặc raw thiếu payload/schema/metadata cần thiết. Nếu nguồn dọn log sau ACK, pipeline có thể mất cả hai đường khôi phục.

## 6. Khoảng an toàn phải được đo theo từng giới hạn

### 6.1. Khoảng thời gian trước nguy cơ hết retention

Trong một mô hình giữ theo thời gian đã được xác nhận, giả sử:

```text
R = cửa sổ giữ log có hiệu lực
A = tuổi phần log sớm nhất còn cần
M_time = R - A
```

`M_time` là ước lượng khoảng thời gian còn lại nếu con trỏ cần không tiến và điều kiện giữ không đổi. Nó không phải cam kết rằng mọi nguồn luôn giữ đúng từng giây, cũng không phản ánh giới hạn dung lượng chưa được tính.

Nếu chỉ có timestamp của bản ghi mới nhất ở đích, không tự lấy nó thay tuổi vị trí sớm nhất còn cần. Delete, transaction pending và thay đổi không tạo hàng active đều có thể làm suy luận đó sai.

### 6.2. Khoảng dung lượng

Với mô hình dung lượng đơn giản:

```text
H = phần dung lượng có thể tăng thêm trước ngưỡng đang xét
g = tốc độ log tăng trong điều kiện consumer không giải phóng được
T_capacity = H / g, với g > 0
```

Phải nói rõ ngưỡng là ngưỡng vận hành có dự phòng hay giới hạn tài nguyên thật. Chạm ngưỡng vận hành không tự nghĩa dữ liệu đã mất; đó là lúc phải hành động trước khi chạm điều kiện nguy hiểm.

Nếu log được giữ vì nhiều consumer hoặc transaction dài, consumer đang theo dõi bắt kịp chưa chắc giải phóng được dung lượng. Cần tìm yếu tố thực sự đang giữ log, không mặc định tốc độ đọc của một connector bằng tốc độ giải phóng nguồn.

### 6.3. Khoảng an toàn là một ước lượng có điều kiện

Với các dự báo tương thích, có thể lấy thời gian ngắn nhất tới các điều kiện cần phản ứng. Nhưng không gộp token, byte và timestamp trực tiếp vào một phép MIN.

Dashboard nên giữ từng thành phần:

| Thành phần | Đơn vị | Ý nghĩa |
|---|---|---|
| Tuổi log sớm nhất còn cần | giờ | Đã sử dụng bao nhiêu cửa sổ giữ theo thời gian |
| Headroom theo thời gian | giờ | Ước lượng còn bao lâu nếu không tiến |
| Dung lượng tới ngưỡng vận hành | GiB | Khoảng dự phòng trước mức cần can thiệp |
| Thời gian tới ngưỡng dung lượng | giờ | Dự báo theo tốc độ tăng đã chọn |
| Tuổi metric | giây/phút | Dự báo dựa trên số đo mới đến mức nào |

Khi thiếu một thành phần bắt buộc, đánh dấu không biết hoặc suy giảm độ tin cậy. Không thay dữ liệu thiếu bằng một con số an toàn giả.
## 7. Tốc độ bắt kịp quan trọng hơn một số lag đơn lẻ

### 7.1. Mô hình backlog đơn giản

Gọi:

```text
B = backlog đầu kỳ, cùng một đơn vị công việc
g = tốc độ nguồn tạo thêm công việc mỗi giờ
c = tốc độ consumer hoàn tất đúng ranh giới đang xét mỗi giờ
```

Trong mô hình tốc độ không đổi:

```text
Thay đổi backlog mỗi giờ = g - c
Nếu c > g: thời gian bắt kịp xấp xỉ B / (c - g)
Nếu c = g: backlog không giảm
Nếu c < g: backlog tiếp tục tăng
```

Hoàn tất phải là hoàn tất theo ranh giới đang đo. Tốc độ đọc socket không thay tốc độ lưu raw bền vững; số hàng đã gửi vào sink chưa chắc là số hàng sink đã commit.

Đây là dự báo vận hành, không phải bảo đảm. Tốc độ có thể đổi do transaction lớn, schema change, xung đột ghi, giới hạn nguồn, retry hoặc giờ cao điểm. Nên quan sát theo nhiều cửa sổ và kịch bản tải, thay vì dùng một mẫu rất ngắn.

### 7.2. Vì sao lấy backlog chia throughput có thể sai

Nếu còn 72 GiB và consumer xử lý 12 GiB/giờ, phép chia `72 / 12 = 6 giờ` chỉ đúng cho giả định không phát sinh thêm công việc trong lúc xử lý.

Nếu nguồn tiếp tục tạo 8 GiB/giờ, khả năng thu hẹp thực chỉ còn 4 GiB/giờ. Thời gian bắt kịp trong mô hình là `72 / 4 = 18 giờ`.

Ngoài ra, tăng số worker không bảo đảm c tăng tuyến tính. Nguồn có thể giới hạn đọc, sink có thể bị khóa hoặc thứ tự giao dịch có thể hạn chế song song. Cần đo năng lực commit thực tế của ranh giới bị chậm.

### 7.3. Khi nào so với headroom

Nếu consumer chưa thể hoạt động, so thời gian phát hiện, điều tra, khôi phục và dự phòng với headroom khi không tiến. Đây là phép so trực tiếp hữu ích để ưu tiên can thiệp.

Khi consumer đã chạy và backlog đang giảm, không lấy thời gian bắt kịp lớn hơn headroom tính cho trường hợp đứng yên rồi kết luận chắc chắn sẽ mất log. Con trỏ đang tiến làm thay đổi tuổi log cần và dung lượng giữ.

Phải mô phỏng hoặc theo dõi diễn biến trong cùng kịch bản: tốc độ tạo log, tiến độ thực, chính sách dọn và những yếu tố giữ log khác. Headroom khi đứng yên là một kịch bản xấu cần biết, không phải đồng hồ đếm ngược cố định sau mọi lần restart.

## 8. Tình huống tính toán: tiếp nhận nhanh nhưng áp dụng chưa bắt kịp

### 8.1. Dữ kiện và giả định

Đây là tình huống giả định độc lập, không phải số đo từ một hệ thống thật. Tại thời điểm t = 0, có một nguồn, một tuyến có thứ tự và một consumer quyết định phạm vi log được phép giải phóng.

| Đại lượng | Giá trị |
|---|---:|
| Log nguồn còn giữ vì consumer chưa xác nhận | 72 GiB |
| Ngưỡng vận hành cho lượng log đang giữ | 96 GiB |
| Giới hạn dung lượng của mô hình | 120 GiB |
| Tốc độ phát sinh log g | 8 GiB/giờ |
| Tuổi phần log sớm nhất còn cần tại t = 0 | 9 giờ |
| Cửa sổ giữ theo thời gian trong kịch bản | 24 giờ |
| Tốc độ giữ raw bền vững sau khi phục hồi c | 12 GiB log tương đương/giờ |
| Backlog raw chưa áp dụng tại t = 0 | 18 GiB log tương đương |
| Tốc độ áp dụng vào đích a | 10 GiB log tương đương/giờ |

GiB ở đây bằng 2^30 byte. Các tốc độ công việc và backlog được quy về cùng lượng log nguồn tương đương. GiB pending ở raw không phải số GiB file raw thật trên object storage; hệ số nén, metadata và bản sao không được tính trong mô hình này.

Giả định thêm:

- Các tốc độ không đổi, công việc có thể xử lý theo tốc độ đã cho.
- Không có consumer khác, transaction mở dài hoặc điều kiện khác giữ log nguồn.
- Lưu raw đầy đủ, bền vững cho phép xác nhận tiến độ nguồn; phần đã xác nhận đủ điều kiện giải phóng theo cơ chế giả định.
- Lượng log đang giữ ở nguồn bằng backlog tiếp nhận trong mô hình, không có phần nền hay overhead khác.
- Việc khôi phục ở các phép tính “đang chạy” hoàn tất ngay tại t = 0; không tính thời gian warm-up.
- Pipeline giữ đúng thứ tự cần thiết và không có gap; bước công bố sau apply chưa được mô hình hóa.

Các giả định này làm phép tính tự chứa. Hệ thống thật cần bổ sung các phần bị loại khỏi mô hình trước khi dùng để quyết định dung lượng hoặc cam kết phục hồi.

### 8.2. Nếu consumer không tiến

Khoảng tới ngưỡng vận hành:

```text
(96 - 72) / 8 = 3 giờ
```

Khoảng tới giới hạn dung lượng của mô hình:

```text
(120 - 72) / 8 = 6 giờ
```

Khoảng còn lại theo cửa sổ giữ thời gian:

```text
24 - 9 = 15 giờ
```

Do đó, rủi ro cần hành động sớm nhất trong kịch bản này là ngưỡng dung lượng vận hành sau ba giờ. Không nên yên tâm chỉ vì còn 15 giờ theo phép tính thời gian giữ.

Ba giờ không phải mốc tự động mất dữ liệu; đó là mốc vượt vùng dự phòng đã chọn. Hành vi tại giới hạn 120 GiB phải theo hợp đồng của nguồn. Nếu nguồn dừng ghi thay vì dọn log, đó vẫn là tác động nghiêm trọng nhưng khác một gap CDC.

### 8.3. Nếu tiếp nhận phục hồi ngay

Backlog tiếp nhận giảm với tốc độ:

```text
12 - 8 = 4 GiB/giờ
```

Thời gian bắt kịp nguồn:

```text
72 / 4 = 18 giờ
```

Trong mô hình này lượng log cần giữ giảm từ 72 GiB về 0, nên không tiến tới ngưỡng 96 GiB trong giai đoạn phục hồi lý tưởng. Không thể lấy `18 > 3` rồi kết luận chắc chắn vượt ngưỡng: ba giờ được tính cho consumer đứng yên, còn 18 giờ được tính cho consumer đang giải phóng nhanh hơn nguồn phát.

Khi thực hiện, cần kiểm tra backlog thật có giảm và vị trí cần có tiến không. Một đồ thị throughput 12 GiB/giờ không đủ nếu việc ACK hoặc giải phóng log thực tế bị một yếu tố khác chặn.

### 8.4. Raw vẫn có thể tăng trong khi nguồn an toàn hơn

Trong 18 giờ bắt kịp nguồn, raw nhận 12 GiB/giờ nhưng applier chỉ xử lý 10 GiB/giờ. Backlog raw tăng:

```text
18 + (12 - 10) × 18 = 54 GiB log tương đương
```

Tại giờ thứ 18, tuyến tiếp nhận đã bắt kịp nguồn nhưng còn 54 GiB chờ áp dụng. Nguồn tiếp tục phát 8 GiB/giờ, thấp hơn năng lực apply 10 GiB/giờ, nên phần pending giảm 2 GiB/giờ.

Thời gian cần thêm để apply bắt kịp:

```text
54 / (10 - 8) = 27 giờ
```

Tổng từ t = 0 tới khi apply bắt kịp là `18 + 27 = 45 giờ`. Có thể kiểm tra cùng kết quả bằng tổng công việc pending ban đầu `72 + 18 = 90 GiB` và khả năng thu hẹp đầu cuối `10 - 8 = 2 GiB/giờ` trong mô hình.

Báo cáo còn có thể chậm thêm vì bước biến đổi/công bố chưa được tính. Không gọi giờ thứ 18 là thời điểm mọi sản phẩm dữ liệu đã sẵn sàng.

### 8.5. Nếu apply chỉ đạt 7 GiB/giờ

Đây là một nhánh thay thế, không cộng vào nhánh apply 10 GiB/giờ. Khi nguồn tiếp tục phát 8 GiB/giờ và apply chỉ đạt 7 GiB/giờ, tồn đọng đầu cuối tăng ít nhất 1 GiB/giờ ở trạng thái tải ổn định của mô hình.

Tăng raw retention có thể giữ đường replay lâu hơn nhưng không tạo năng lực bắt kịp. Cần nâng năng lực xử lý, giảm công việc hợp lệ theo quyết định phạm vi hoặc thay thiết kế. Không tự bỏ update/delete để làm lag giảm.

## 9. Retention ở raw và tầng trung gian

### 9.1. Nguồn bắt kịp chưa nghĩa có thể xóa raw

Nếu ACK nguồn được biện minh bằng raw bền vững, raw phải giữ đủ phần chưa áp dụng và phần cần cho recovery theo hợp đồng. Dọn raw chỉ dựa trên ngày ingest có thể xóa dữ liệu trước khi applier vượt qua nó.

Trong tình huống trên, sau 18 giờ nguồn có thể gần hết backlog nhưng raw vẫn pending 54 GiB log tương đương. Chính sách dọn raw phải biết phần pending đó, không chỉ biết connector đang RUNNING.

Raw retention còn có thể phục vụ rebuild, đối soát và điều tra. Cần định nghĩa riêng các mục đích giữ; applied hoàn tất không tự nghĩa mọi payload được xóa ngay hoặc phải giữ vô hạn.

### 9.2. Broker không thay mọi yêu cầu giữ log

Nếu pipeline có broker giữa nguồn và raw/đích, broker tạo một ranh giới lưu giữ khác với namespace offset riêng. Consumer bắt kịp broker không tự chứng minh connector đã bắt kịp database nguồn.

Cần quan sát từng tuyến:

```text
Database log → connector → broker
Broker → raw durable
Raw/broker → applied
Applied → published
```

Các cửa sổ giữ và điều kiện ACK phải tạo thành đường replay đầy đủ. Không dùng số offset của broker để kết luận log database còn bao nhiêu giờ nếu chưa có quan hệ được xác nhận.

### 9.3. Snapshot cũng tiêu thụ headroom

Một snapshot nền kéo dài có thể cần giữ log để nối sang luồng liên tục. Khi đó pipeline chưa có nhiều change ở đích nhưng nguồn vẫn chịu áp lực log.

Theo dõi phase, thời gian snapshot còn dự kiến, vị trí log cần giữ, tốc độ phát sinh và khả năng catch-up sau snapshot. Không chỉ cấp retention bằng thời gian snapshot trung bình; cần xét sự cố, tải cao và phần bắt kịp sau đó.

Nếu phần log cần để nối ảnh đã mất, snapshot hoàn thành về mặt đọc bảng chưa tự làm tuyến CDC đầy đủ. Phải xác định lại phương án bootstrap hoặc phục hồi có kiểm chứng.

## 10. Thiết kế bộ metric có thể giải thích

### 10.1. Nhóm metric cốt lõi

Bảng dưới dùng tên minh họa. Mỗi metric khi triển khai phải có định nghĩa, đơn vị, nguồn đo và phạm vi rõ.

| Metric khái niệm | Đơn vị | Cách sử dụng |
|---|---|---|
| source_head_observed_at | timestamp | Xác định head nguồn được quan sát mới đến mức nào |
| capture_backlog_bytes | byte theo lớp đã định nghĩa | Đo lượng nguồn chưa được giữ đủ ở ranh giới tiếp nhận |
| raw_pending_work_bytes | byte công việc tương đương | Đo tồn đọng đã nhận nhưng chưa áp dụng |
| oldest_required_log_age | giây | Tuổi phần nguồn còn cần theo semantics connector |
| retention_time_headroom | giây | Dự báo còn lại theo chính sách thời gian đã xác nhận |
| retained_log_bytes | byte | Áp lực log đang giữ tại nguồn |
| source_log_free_capacity | byte | Khoảng dung lượng tới ngưỡng tài nguyên đang xét |
| source_generation_rate | byte/giây | Tốc độ tạo log với đơn vị tương thích backlog |
| durable_capture_rate | byte/giây | Tốc độ hoàn tất giữ raw và tiến độ liên quan |
| apply_completion_rate | đơn vị công việc/giây | Năng lực áp dụng đã xác nhận |
| oldest_pending_age | giây | Phát hiện phần cũ mắc kẹt dù có công việc mới hoàn tất |
| source_to_publish_latency | giây, phân bố | Độ trễ đầu cuối của các thay đổi đã đo được |
| metric_sample_age | giây | Phát hiện dữ liệu giám sát quá cũ |

Vị trí/checkpoint cụ thể nên xuất hiện trong log vận hành hoặc trang điều tra có kiểm soát phù hợp. Không đặt mỗi transaction ID hay raw path làm một label metric mới, vì số chuỗi có thể tăng rất lớn.

### 10.2. Nhãn phạm vi và phiên bản

Các nhãn thường cần cân nhắc gồm môi trường, source identity, connector, dataset/scope, partition nếu có và phase. Chỉ dùng những nhãn giúp xác định phạm vi thật và có cardinality phù hợp.

Khi nguồn đổi generation, connector được thay hoặc phạm vi bảng đổi, một đường biểu đồ liên tục có thể che thay đổi ý nghĩa. Ghi sự kiện cấu hình và danh tính mới để tránh so token hoặc counter không tương thích.

Không gắn label bằng mật khẩu, connection string đầy đủ hoặc payload nghiệp vụ. Dữ liệu điều tra chi tiết cần có quyền và thời hạn lưu phù hợp.

### 10.3. Gauge, counter và tốc độ

Backlog hiện tại thường được diễn tả như gauge. Tổng byte hoàn tất tích lũy có thể là counter; khi tiến trình restart, counter có thể reset theo cách hệ thống xuất metric.

Tính rate phải xử lý reset và cửa sổ lấy mẫu đúng cơ chế công cụ. Một đoạn rate âm do reset không phải consumer đang trả dữ liệu ngược về nguồn.

Một gauge giảm đột ngột cũng cần giải thích: consumer bắt kịp, đổi scope, checkpoint reset, collector lỗi hay log bị dọn? Đặt sự kiện vận hành cạnh biểu đồ giúp phân biệt những trường hợp này.

## 11. Cảnh báo gắn với thời gian phản ứng

### 11.1. Không dùng một ngưỡng lag cho mọi mục đích

Ít nhất có ba nhóm cảnh báo với owner và hành động khác nhau:

- Nguy cơ mất đường tiếp tục hoặc ảnh hưởng nguồn: headroom thấp, log tăng, consumer không tiến.
- Vi phạm độ mới sản phẩm: dữ liệu đã công bố chậm so với mục tiêu đã thống nhất.
- Mất khả năng quan sát: metric cũ, exporter lỗi, head nguồn không đọc được.

Một pipeline có thể đạt mục tiêu retention nhưng vi phạm độ mới; cũng có thể dữ liệu công bố vừa đủ mới nhưng nguồn đang giữ log bất thường vì consumer khác. Không thay cả ba nhóm bằng cờ RUNNING.

### 11.2. Ngưỡng phải đủ thời gian xử lý

Giả sử nhóm vận hành cần thời gian để phát hiện, phân công, chẩn đoán, phục hồi và kiểm chứng. Ngưỡng cảnh báo nguy cơ retention phải dành đủ khoảng cho chuỗi đó, cùng dự phòng theo biến động tải.

Không chọn ngưỡng chỉ vì một con số đẹp như “lag vượt 60 phút”. Một giờ có thể quá muộn khi chỉ còn 40 phút dung lượng, hoặc quá nhạy với tác vụ đã được thiết kế chạy theo lô.

Mức warning có thể báo xu hướng giảm headroom; mức khẩn cần nêu điều kiện nguy hiểm và hành động cụ thể. Số phút/giờ phải do mục tiêu, tải, tốc độ phản ứng và giới hạn nguồn quyết định, không dùng con số minh họa làm mặc định.

### 11.3. Đánh giá xu hướng và độ tin cậy

Nên kết hợp mức backlog, tốc độ tăng, tuổi phần pending và tuổi mẫu đo. Một spike ngắn có thể khác một xu hướng tăng bền vững; tuy vậy không kéo dài khoảng xác nhận tới mức bỏ lỡ một giới hạn cứng sắp chạm.

Dùng cơ chế chống dao động phù hợp để cảnh báo không bật/tắt liên tục quanh một ngưỡng. Khi mute trong bảo trì, phải giữ owner, thời hạn và khả năng phát hiện nguy cơ tài nguyên thật.

Nếu không đọc được oldest available position hoặc metric retention bị thiếu, thông báo độ tin cậy suy giảm. “Không biết” phải khác “lag bằng 0”.

### 11.4. Nội dung cảnh báo giúp người nhận hành động

Một cảnh báo hữu ích có thể chứa:

```text
Nguồn/scope/partition và phase đang bị ảnh hưởng
Ranh giới bị chậm: capture, apply hay publication
Backlog, tuổi phần pending và xu hướng trong cửa sổ đo
Headroom theo thời gian và dung lượng, cùng giả định dự báo
Thời điểm mẫu đo gần nhất; dữ kiện nào đang thiếu
Owner, runbook và thay đổi cấu hình gần thời điểm phát sinh
```

Không nhét payload, thông tin đăng nhập hoặc toàn bộ checkpoint nhạy cảm vào thông báo. Các bằng chứng chi tiết nên có liên kết tới nơi được kiểm soát quyền.

## 12. Chẩn đoán từ biểu hiện tới nút thắt

| Biểu hiện | Giả thuyết cần kiểm tra | Bằng chứng cần thêm |
|---|---|---|
| Capture backlog tăng, raw ít tăng | Reader hoặc đường giữ raw bị chậm | Lỗi nguồn, network, commit raw, giới hạn đọc, retry |
| Capture bắt kịp, raw pending tăng | Apply chậm hơn tiếp nhận | Tốc độ commit sink, xung đột, tài nguyên, transaction lớn |
| Apply bắt kịp, published chậm | Biến đổi/kiểm tra/công bố còn chặn | Run dbt, dependency, kiểm tra, cache, manifest công bố |
| Log nguồn vẫn tăng dù consumer này tiến | Yếu tố khác đang giữ log | Consumer khác, transaction dài, điều kiện dọn log |
| Lag bằng 0 nhưng metric rất cũ | Mất quan sát hoặc số đo không đáng tin | Exporter, thời điểm scrape, quyền đọc head nguồn |
| Throughput cao nhưng oldest pending tăng | Hoàn tất lệch thứ tự hoặc có phần mắc kẹt | Khoảng thiếu, poison record, transaction đang mở |
| Lag âm hoặc nhảy khó giải thích | Timestamp/reset/scope có vấn đề | Clock, generation, metric reset, định nghĩa timestamp |
| Lag giảm rất nhanh sau reset | Có thể vừa bỏ qua phạm vi | Lịch sử reset, source position, raw và đối soát dữ liệu |

Đây là hướng điều tra, không phải kết luận chỉ từ một metric. Cần phân biệt tín hiệu hạ tầng với bằng chứng dữ liệu: CPU thấp không chứng minh pipeline khỏe nếu worker đang chờ một khóa hoặc liên tục retry một lỗi quyền.

Kiểm tra thay đổi gần sự cố: deployment, schema nguồn, phạm vi bảng, kích thước transaction, lịch tác vụ, quota và cấu hình. Một tác vụ backfill có thể cạnh tranh với luồng CDC ngay cả khi hai tác vụ có tên và lịch khác nhau.
## 13. Runbook khi lag tăng và headroom giảm

### 13.1. Xác nhận dữ liệu đo trước khi tác động

Trước hết xác định nguồn, scope, phase và ranh giới bị chậm. Kiểm tra tuổi mẫu đo, lỗi quan sát, source identity và các thay đổi cấu hình liên quan.

Ghi lại bằng chứng tối thiểu: head nguồn đã quan sát, tiến độ durable/applied/publication, oldest required/available theo cơ chế hỗ trợ, lượng log đang giữ và raw pending. Một giá trị lag đơn lẻ không đủ để lập kế hoạch phục hồi.

Không thay đổi checkpoint để làm dashboard xanh. Nếu số đo sai, sửa phép đo và giữ lịch sử giải thích; nếu dữ liệu thiếu, phản ánh đúng trạng thái thiếu.

### 13.2. Bảo vệ đường replay và nguồn giao dịch

Xác định giới hạn đến sớm nhất và yếu tố đang giữ log. Phối hợp owner nguồn khi có áp lực dung lượng hoặc nguy cơ ảnh hưởng giao dịch.

Các hành động có thể cân nhắc theo cơ chế được hỗ trợ gồm sửa lỗi khiến consumer đứng, mở rộng tài nguyên lưu log, điều chỉnh chính sách giữ hoặc bảo toàn một bản dữ liệu có thể replay. Mỗi lựa chọn phải dựa trên dung lượng, tốc độ phát sinh, phạm vi và hành vi nguồn thật.

Không tự xóa subscription, bỏ phần log cần hoặc xác nhận vị trí chưa có dữ liệu bền vững để giải phóng dung lượng. Những hành động đó có thể giảm áp lực tức thời nhưng phá đường tiếp tục; nếu buộc phải chấp nhận gián đoạn dữ liệu, cần quyết định rõ của owner cùng kế hoạch dựng lại và trạng thái sản phẩm tương ứng.

### 13.3. Khôi phục năng lực xử lý ở nút thắt thật

Nếu capture chậm, xem lỗi quyền, nguồn, kết nối, giới hạn đọc và commit raw. Nếu apply chậm, xem skew, transaction lớn, xung đột sink, mức song song và các tác vụ cạnh tranh.

Tăng worker hoặc tăng batch cần tuân thủ thứ tự, atomicity, key/version/delete và giao thức checkpoint. Một thay đổi làm throughput tăng nhưng bỏ qua một partition hoặc một loại operation không phải là phục hồi đúng.

Sau khi điều chỉnh, theo dõi tốc độ hoàn tất, backlog và tuổi phần pending. Cần thấy phần cũ thực sự tiến, không chỉ thấy số bản ghi mới thành công tăng.

### 13.4. Cập nhật dự báo sau khi phục hồi

Đo lại g và c/a trong trạng thái mới. Ước lượng thời gian bắt kịp và khả năng biến động, đồng thời tính raw/broker còn tăng bao nhiêu trong giai đoạn đó.

Nếu c vẫn không lớn hơn g, không báo “đang catch-up” chỉ vì pipeline đã chạy. Cần nêu rõ backlog đứng yên hay tăng, phần tài nguyên nào sẽ chạm giới hạn và thay đổi nào còn cần thực hiện.

Nếu có nhiều nguồn, một tốc độ tổng đủ cao vẫn có thể che một nguồn bị starvation. Theo dõi các phạm vi bắt buộc và owner của từng phần đang chặn sản phẩm.

### 13.5. Xác minh trước khi kết thúc sự cố

Một sự cố chỉ được coi là xử lý xong theo phạm vi đã thống nhất khi có đủ bằng chứng phù hợp:

- Đường đọc lại còn hợp lệ hoặc bootstrap đã được hoàn tất có kiểm chứng.
- Phần pending/khuyết đã được xử lý theo đúng operation và thứ tự cần thiết.
- Tiến độ raw/applied/published phản ánh đúng ranh giới.
- Đối soát khóa, version, delete và giá trị quan trọng đạt yêu cầu.
- Nguồn, raw và sink trở về mức tài nguyên có thể vận hành.
- Sản phẩm dữ liệu đạt điều kiện công bố và người dùng biết phạm vi còn thiếu nếu có.

Giữ lại các mốc thời gian, giả định dự báo, hành động và kết quả. Những dữ kiện này giúp sửa ngưỡng cảnh báo và năng lực hệ thống, thay vì chỉ tăng retention sau mỗi sự cố.

## 14. Khi log cần thiết đã hết hạn

### 14.1. Phát hiện gap khác backlog lớn

Backlog lớn nghĩa còn công việc chưa làm, với điều kiện dữ liệu cần vẫn đọc được. Gap nghĩa một phần cần thiết không còn có thể lấy qua đường hiện tại hoặc chưa chứng minh còn đủ.

Khi nguồn/connector xác nhận vị trí cần nằm ngoài lịch sử còn phục vụ, không tiếp tục từ latest rồi coi luồng đã đầy đủ. Update/delete trong phần bị bỏ có thể làm đích sai lâu dài dù các insert mới vẫn tới.

Một lỗi đọc log cũng có thể do quyền, kết nối hoặc cấu hình, chưa chắc là gap. Chẩn đoán phải dựa trên bằng chứng truy cập và phạm vi lưu giữ, không gắn nhãn mất dữ liệu từ mọi lỗi chung.

### 14.2. Tìm đường khôi phục đủ phạm vi

Có thể còn raw, broker, backup hoặc export được xác nhận đủ payload và metadata. Nếu không, có thể cần snapshot/bootstrap mới nối với log theo giao thức phù hợp.

Snapshot hiện tại có thể dựng lại trạng thái hiện hành nhưng không tự phục hồi mọi thay đổi lịch sử đã mất. Nếu sản phẩm cần lịch sử, phải xác định phần không thể tái tạo và cách xử lý có owner.

Kế hoạch cần phối hợp dữ liệu đích, checkpoint, ledger chống lặp, trạng thái delete/version và phần công bố. Reset một thành phần riêng lẻ có thể tạo duplicate, làm dữ liệu cũ sống lại hoặc tiếp tục bỏ sót một phạm vi.

### 14.3. Báo trạng thái đúng trong thời gian dựng lại

Có thể giữ phiên bản đã công bố trước, gắn trạng thái đang chậm/chưa đủ hoặc tạm ngừng một đầu ra theo hợp đồng sản phẩm. Lựa chọn phụ thuộc mục tiêu người dùng và phạm vi ảnh hưởng.

Không đổi metric gap thành 0 chỉ vì connector mới bắt đầu từ một mốc mới. Lưu sự kiện cutover, phạm vi lịch sử được dựng lại và kết quả đối soát để người dùng hiểu dữ liệu nào có thể sử dụng.

## 15. Lập kế hoạch retention từ tải và phục hồi

### 15.1. Xây dựng các kịch bản cần chịu được

Retention cần xét ít nhất:

```text
Ngừng consumer có kế hoạch hoặc ngoài kế hoạch
Thời gian phát hiện và chẩn đoán
Thời gian khôi phục hạ tầng/quyền/cấu hình
Thời gian snapshot hoặc restore nếu cần
Giai đoạn bắt kịp khi nguồn vẫn tiếp tục phát
Tải đột biến, transaction lớn và nguồn phát nhanh hơn dự kiến
Dự phòng cho sai số dự báo và hành động vận hành
```

Không cộng máy móc mọi thời gian trung bình thành một con số chắc chắn đủ. Với mỗi kịch bản, cần xét con trỏ tiến thế nào, log nào vẫn bị giữ, tốc độ phát thay đổi ra sao và điều kiện nào có thể chạm trước.

Thời gian giữ log cũng không phải toàn bộ RPO/RTO. Mục tiêu phục hồi cần nêu rõ dữ liệu/sản phẩm, phần có thể mất được chấp nhận và thời điểm được coi là phục hồi xong.

### 15.2. Tách dung lượng nguồn, broker, raw và state

Một yêu cầu “giữ 48 giờ” có thể đòi các dung lượng rất khác nhau ở từng tầng do nén, định dạng, metadata, bản sao và kiểu workload.

Dùng tốc độ byte đo đúng lớp, có kịch bản burst và phần nền. Tính cả dữ liệu pending được bảo vệ khỏi dọn sớm và các snapshot/commit còn cần theo giao thức bảng.

Checkpoint nhỏ không có nghĩa chi phí recovery nhỏ. State của engine, raw payload, schema và lịch sử commit có thể là những phần lớn và quan trọng hơn để tiếp tục đúng.

### 15.3. Tăng retention cần có giới hạn và tiêu chí hoàn thành

Nếu tăng giữ log để xử lý một sự cố, ghi rõ mục đích, dung lượng dự kiến, tác động nguồn và thời điểm đánh giá lại. Kiểm tra hiệu lực thay đổi bằng số đo thực tế, không chỉ bằng giá trị cấu hình đã ghi.

Khi nút thắt thông lượng chưa được sửa, thời hạn mới chỉ dời thời điểm gặp rủi ro. Cần theo dõi xu hướng để tránh vòng lặp tăng retention rồi lại đầy tài nguyên.

Sau phục hồi, lựa chọn chính sách lâu dài theo mục tiêu đã thống nhất. Không tự giảm ngay về cấu hình cũ khi raw hoặc consumer khác vẫn còn phạm vi cần replay.

## 16. Phối hợp Spark, dbt, lakehouse và DataOps

### 16.1. Spark và metric của engine

Engine xử lý có thể xuất progress theo batch, nguồn vào và sink, cùng state/checkpoint riêng. Cần ánh xạ những số đó về ranh giới của pipeline: đọc, raw durable, apply hay công bố.

Số input rows, thời lượng batch và throughput là tín hiệu hữu ích, nhưng không tự thay tuổi log nguồn còn cần. Một batch thành công cũng chưa chứng minh mọi side effect bên ngoài đã có semantics chống replay phù hợp.

Giữ sự kiện restart, thay cấu hình, checkpoint reset và thay mức song song cạnh biểu đồ. Không sửa state nội bộ bằng số từ dashboard để giảm lag.

### 16.2. dbt và độ mới của mô hình phục vụ

Mô hình dbt có thể bắt đầu sau khi CDC tiếp nhận đủ một phạm vi, nhưng thời điểm kết thúc run không tự chứng minh nguồn đầu vào đã đầy đủ. Cần hợp đồng về phạm vi dữ liệu, phần pending và điều kiện READY.

Nếu CDC đã bắt kịp mà tổng hợp theo lịch vẫn chưa chạy, đó là độ trễ biến đổi/công bố. Theo dõi dependency, run state, kiểm tra và phạm vi nguồn mà mỗi đầu ra đại diện.

Kiểm tra freshness dựa trên một cột timestamp có thể hữu ích theo định nghĩa đó, nhưng không tự phát hiện mọi delete bị bỏ, mọi partition thiếu hoặc source offset không tiến. Phải phối hợp với số đo CDC và đối soát nội dung.

### 16.3. Lakehouse và commit đích

Theo dõi commit đã được đích xác nhận, xung đột ghi, transaction lớn, tác vụ tối ưu và tài nguyên. Không dùng thời gian file mới nhất làm bằng chứng toàn bộ bảng đã áp dụng đủ CDC.

Các commit riêng của nhiều bảng chưa tự tạo một phiên bản sản phẩm nhất quán. Nếu cần công bố cùng phạm vi, lưu manifest/metadata hoặc dùng cơ chế tương thích để biết tập bảng nào đã sẵn sàng theo thiết kế.

Retention của bảng, snapshot và tệp nền phải theo giao thức được hỗ trợ. Dọn thủ công để giải phóng dung lượng có thể phá replay hoặc khả năng đọc của một phiên bản còn được dùng.

### 16.4. DataOps nối số đo với trách nhiệm

Lưu owner nguồn, connector, raw, applier và sản phẩm. Một cảnh báo lag đầu cuối cần có đường chuyển tới nhóm đang sở hữu nút thắt, thay vì chỉ gửi cùng một biểu đồ cho mọi người.

Lineage nên nối phiên bản đầu ra với phạm vi nguồn/raw/commit và cấu hình đã dùng. Khi lag giảm sau một lần cutover, có thể kiểm tra dữ liệu đã được xử lý hay chỉ đổi mốc bắt đầu.

Tự động hóa có thể thu thập bằng chứng, dự báo và mở quy trình xử lý theo phạm vi được phép. Những hành động bỏ lịch sử, reset state hoặc đổi chính sách nguồn cần tuân thủ thẩm quyền vận hành thực tế; không để một quy tắc “lag cao” tự bỏ dữ liệu bắt buộc.

## 17. Tình huống nghiệm thu hệ thống quan sát

Các ca sau độc lập. Dùng môi trường và dữ liệu thử có phạm vi rõ, không cố làm đầy tài nguyên của nguồn giao dịch đang phục vụ người dùng.

| Ca thử | Bằng chứng cần quan sát |
|---|---|
| Nguồn không phát sinh nghiệp vụ | Không báo lag chỉ vì tuổi bản ghi cuối tăng; vẫn biết tình trạng tuyến |
| Dừng reader có kiểm soát | Capture backlog/tuổi log cần tăng và cảnh báo phù hợp |
| Chậm commit raw | Tiến độ durable khác tiến độ đọc; không ACK phần chưa được bảo vệ |
| Giữ capture nhanh, làm apply chậm | Source lag có thể giảm trong khi raw pending tăng |
| Làm một transaction/partition pending | Oldest pending và phạm vi thiếu không bị MAX tiến độ che |
| Làm exporter ngừng cập nhật | Trạng thái metric cũ xuất hiện; không diễn tả lag bằng 0 |
| Restart làm counter reset | Rate không bị diễn giải thành throughput âm hợp lệ |
| Nguồn đổi generation trong kịch bản thử | Dashboard/log ghi danh tính mới và không so token sai phạm vi |
| Nhiều consumer giữ cùng log | Xác định consumer/yếu tố đang chặn giải phóng thật |
| Mô phỏng log không còn đọc được | Báo gap và chuyển quy trình phục hồi, không tự nhảy latest |
| Apply xong, công bố vẫn chặn | Trạng thái sản phẩm còn chậm dù CDC tiếp nhận đã đủ |
| Tải nguồn tăng trên năng lực xử lý | Dự báo phản ánh backlog tăng và headroom giảm |

Mỗi ca cần trạng thái đầu, thao tác, mốc đo, kỳ vọng và cách đưa hệ thống thử về trạng thái sạch. Các phép tính trong bài là kỳ vọng của mô hình, không phải kết quả thực nghiệm đã được chạy.

Kiểm thử hữu hạn xác nhận cấu hình và tình huống đã thử. Nó không thay các bảo đảm của nền tảng hoặc chứng minh mọi lịch concurrency đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Bản ghi cuối đã cũ

Nguồn không có nghiệp vụ mới trong ba giờ. Connector kết nối bình thường, head nguồn và ranh giới durable được xác nhận tương ứng, không có backlog trong scope đó. Dashboard lấy `now - timestamp bản ghi nghiệp vụ cuối` và báo lag ba giờ.

Số đó đo điều gì? Cần trình bày thêm tín hiệu nào để tránh kết luận sai? Một heartbeat ở riêng tiến trình giám sát có đủ chứng minh đường CDC đầu cuối không?

### Bài 2: Hai giới hạn giữ log

Dùng dữ kiện tình huống ở mục 8, nhưng consumer vẫn chưa hoạt động. Sau hai giờ, chưa có log nào được giải phóng, tốc độ phát sinh vẫn 8 GiB/giờ.

Lượng log đang giữ là bao nhiêu? Còn bao lâu tới ngưỡng vận hành 96 GiB, tới giới hạn 120 GiB và tới hết cửa sổ thời gian 24 giờ của mô hình? Vì sao chỉ nhìn retention theo giờ là thiếu?

### Bài 3: Thời gian bắt kịp nguồn

Dùng nhánh phục hồi ngay tại t = 0, c = 12 GiB/giờ và g = 8 GiB/giờ. Một người tính `72 / 12 = 6 giờ` rồi kết luận sau sáu giờ đã bắt kịp.

Phần nào bị bỏ qua? Tính lại thời gian đúng trong mô hình. Có được so thời gian đó với headroom ba giờ của tình huống đứng yên để kết luận chắc chắn mất log không?

### Bài 4: Raw chưa bắt kịp

Dùng nhánh apply 10 GiB/giờ. Tính raw pending tại giờ thứ 18, thời gian cần thêm sau đó và tổng thời gian để apply bắt kịp. GiB trong câu trả lời có phải dung lượng file raw vật lý không?

Nếu apply chỉ 7 GiB/giờ trong một nhánh khác, tăng raw retention có làm backlog đầu cuối hội tụ về 0 không?

### Bài 5: Số đo đẹp sau reset

Lag capture vừa giảm về 0 sau thao tác reset. Tuy nhiên, có sự kiện vận hành ghi rằng connector được chuyển sang latest, raw không có phần log bị bỏ và chưa có đối soát.

Có thể kết thúc sự cố và công bố dữ liệu đầy đủ không? Update/delete nào có thể còn ảnh hưởng? Cần theo dõi phạm vi thiếu và lựa chọn phục hồi nào?

### Bài 6: Một consumer nhanh, log vẫn tăng

Consumer A đã bắt kịp và ACK hợp lệ, nhưng log nguồn vẫn giữ nhiều. Một consumer B cùng nguồn đã dừng; ngoài ra chưa rõ có transaction dài hay không.

Vì sao tăng tốc A có thể không giảm log? Cần thu thập bằng chứng gì và phối hợp với owner nào trước khi thay chính sách hoặc xóa state?

### Bài 7: Metric ngừng cập nhật

Giá trị lag cuối cùng là 0, nhưng mẫu đó đã cũ 45 phút vì exporter lỗi. Dashboard hiện vẫn tô xanh.

Trạng thái nào nên được thể hiện? Vì sao một cảnh báo về mất quan sát cần tách khỏi cảnh báo sản phẩm chậm? Có nên tự thay mẫu thiếu bằng 0 không?

## 19. Gợi ý tự đối chiếu

**Bài 1:** Đó là tuổi timestamp nghiệp vụ cuối theo cách đo của dashboard, không chứng minh tồn đọng ba giờ. Cần head nguồn và thời điểm quan sát, ranh giới đầy đủ đã xác nhận, backlog, tuổi metric và tình trạng tuyến. Heartbeat chỉ trong tiến trình giám sát không đi qua tuyến dữ liệu nên không đủ chứng minh CDC đầu cuối; heartbeat cùng tuyến cũng chỉ đại diện phạm vi mà thiết kế bảo đảm.

**Bài 2:** Log giữ là `72 + 8 × 2 = 88 GiB`. Còn `(96 - 88) / 8 = 1 giờ` tới ngưỡng vận hành, `(120 - 88) / 8 = 4 giờ` tới giới hạn mô hình. Tuổi log sớm nhất còn cần thành 11 giờ nên còn `24 - 11 = 13 giờ` theo cửa sổ thời gian. Dung lượng cần phản ứng sớm hơn. Các mốc vẫn phụ thuộc giả định không tiến và tốc độ không đổi; chạm ngưỡng vận hành không tự nghĩa đã mất log.

**Bài 3:** Nguồn tiếp tục tạo 8 GiB/giờ. Khả năng thu hẹp là `12 - 8 = 4 GiB/giờ`, nên cần `72 / 4 = 18 giờ`. Không trộn hai kịch bản: headroom ba giờ giả định không giải phóng, còn nhánh đang chạy có backlog giảm. Phải theo dõi tiến độ và điều kiện giữ thật để xác nhận dự báo.

**Bài 4:** Raw pending sau 18 giờ là `18 + (12 - 10) × 18 = 54 GiB log tương đương`. Sau đó cần `54 / (10 - 8) = 27 giờ`, tổng 45 giờ tới apply bắt kịp. Chưa tính công bố. Đó là đơn vị công việc quy về log nguồn, không phải dung lượng raw vật lý. Với apply 7 thấp hơn nguồn 8, backlog đầu cuối không tự hết trong mô hình; thêm retention chỉ tăng vùng đệm.

**Bài 5:** Chưa có bằng chứng đầy đủ. Giảm lag do đổi mốc không khôi phục update/delete đã bỏ và có thể để trạng thái cũ tồn tại. Ghi gap/cutover, tìm raw/broker/backup/export còn đủ hoặc lập snapshot/bootstrap phù hợp. Phải xác định giới hạn phục hồi lịch sử, phối hợp checkpoint/ledger/delete/version và đối soát trước khi công bố đủ.

**Bài 6:** A không nhất thiết là yếu tố giữ log hiện tại. Cần xác định tiến độ/trạng thái B, vị trí sớm nhất còn cần của các consumer, transaction dài và các điều kiện dọn thật của nguồn. Phối hợp owner nguồn và các consumer liên quan. Không xóa state hoặc subscription để giảm dung lượng mà chưa xác định phần replay bị mất và phương án phục hồi theo thẩm quyền.

**Bài 7:** Thể hiện metric cũ/không biết trạng thái lag hiện tại, cùng lỗi quan sát và thời điểm mẫu cuối. Có thể pipeline vẫn khỏe hoặc đã chậm; không đủ dữ kiện để kết luận từ số 0 cũ. Mất quan sát cần hành động sửa exporter/quyền/đường đo, còn vi phạm độ mới cần xử lý tuyến dữ liệu hoặc công bố. Không tự thay mẫu thiếu bằng 0.

## 20. Ghi nhớ

Replication lag có ý nghĩa khi ranh giới, phạm vi, đơn vị và độ mới của phép đo đều rõ. Tách tiếp nhận bền vững, áp dụng và công bố; đo cả phần pending cũ nhất để số liệu hoàn tất mới không che khoảng bị chặn.

Retention phải được kiểm chứng bằng đường đọc lại thực tế, chính sách thời gian và dung lượng, cùng yếu tố đang giữ log. Dự báo bắt kịp cần tính công việc mới tiếp tục phát sinh. Khi còn gap hoặc chưa đối soát, một biểu đồ lag về 0 không thay bằng chứng dữ liệu đầy đủ.