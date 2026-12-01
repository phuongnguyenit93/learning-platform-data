# Xử lý cảnh báo suy giảm dự phòng khi người dùng chưa bị ảnh hưởng

Không phải mọi cảnh báo có giá trị vận hành đều xuất hiện sau khi người dùng gặp lỗi. Một hàng đợi đang tăng nhanh, dung lượng đĩa sắp cạn hoặc connection pool gần bão hòa có thể báo trước sự cố trong khi tỷ lệ thành công và latency vẫn nằm trong SLO. Nếu chờ đến khi người dùng không thể hoàn thành tác vụ mới phản ứng, đội vận hành có thể đã mất phần lớn thời gian cần thiết để khắc phục.

Những tín hiệu này là **cảnh báo suy giảm dự phòng**: chúng cho biết dịch vụ đang mất dần headroom hoặc có nguy cơ không còn đủ năng lực trước một thời điểm có thể ước lượng. Chúng cần được xử lý nghiêm túc nhưng mức độ và kênh phản ứng phải dựa trên thời gian còn lại, độ tin cậy của dự báo, khả năng phục hồi và hậu quả nếu không hành động. Một cảnh báo sớm thường phù hợp với ticket hoặc kênh theo dõi; nếu rủi ro có thể ảnh hưởng người dùng trước khi đội có thể xử lý theo lịch, cần nâng mức phản ứng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện tín hiệu dẫn báo suy giảm trước khi SLI hoặc trải nghiệm người dùng xấu đi.
- Phân biệt cảnh báo dự phòng với cảnh báo triệu chứng và sự cố đã gây tác động.
- Đánh giá severity, urgency và priority dựa trên tác động hiện tại, rủi ro có thể xảy ra và thời gian còn lại.
- Thiết kế ngưỡng, điều kiện duy trì và tiêu chí xác nhận cho cảnh báo sớm.
- Chọn kênh thông báo, owner và điều kiện nâng cấp phù hợp.
- Tránh paging quá mức khi tín hiệu chỉ phản ánh một dao động ngắn hoặc một chỉ số ít liên quan tới khả năng phục vụ.

## 1. Cảnh báo dự phòng là gì?

Cảnh báo dự phòng phát hiện một điều kiện đang tiến gần giới hạn vận hành, dù dịch vụ hiện vẫn đáp ứng yêu cầu người dùng. Nó tập trung vào **nguy cơ sắp mất khả năng phục vụ**, thay vì chỉ phản ánh lỗi đã xảy ra.

Ví dụ:

- Phân vùng đĩa còn 12% dung lượng, tốc độ tăng dữ liệu cho thấy có thể đầy trong khoảng một giờ.
- Hàng đợi xử lý đơn hàng tăng liên tục, thời gian chờ lớn nhất đang tiến gần giới hạn nghiệp vụ.
- Connection pool sử dụng 85% trong thời gian dài, trong khi p95 latency vẫn còn trong SLO.
- Worker xử lý chậm hơn tốc độ công việc mới đi vào, làm backlog tăng dù chưa có tác vụ nào quá hạn.
- Bộ nhớ khả dụng giảm đều sau mỗi đợt tải, cho thấy nguy cơ cạn bộ nhớ nếu xu hướng tiếp diễn.

Một cảnh báo dự phòng tốt chỉ ra **điều gì đang mất headroom, tốc độ suy giảm, thời gian dự kiến chạm giới hạn và hành động cần thực hiện**. Chỉ nói “CPU cao” hoặc “memory high” thường chưa đủ để xác định rủi ro hay mức phản ứng.

## 2. Phân biệt ba lớp cảnh báo

| Loại | Điều được phát hiện | Ví dụ | Phản ứng chính |
|---|---|---|---|
| Cảnh báo dự phòng (leading indicator) | Năng lực hoặc biên an toàn đang suy giảm, nhưng SLI còn đạt | Đĩa có thể đầy trong 60 phút; queue age tăng | Điều tra, bổ sung năng lực hoặc xử lý trước khi có tác động |
| Cảnh báo triệu chứng (symptom alert) | Chỉ số trải nghiệm hoặc SLI đã vượt ngưỡng | p95 latency vượt mục tiêu; tỷ lệ request lỗi tăng | Xác minh tác động và giảm thiểu ngay theo severity |
| Cảnh báo sự cố/tác động | Người dùng hoặc chức năng trọng yếu đã bị ảnh hưởng | Thanh toán thất bại hàng loạt; API không khả dụng | Kích hoạt quy trình incident và phối hợp khẩn cấp |

Ba lớp có thể cùng tồn tại. Cảnh báo dự phòng không thay thế cảnh báo triệu chứng, vì dự báo có thể sai hoặc một lỗi đột ngột có thể bỏ qua giai đoạn suy giảm. Ngược lại, cảnh báo triệu chứng không thay thế cảnh báo dự phòng vì có những giới hạn tài nguyên có thể dự báo trước khi người dùng cảm nhận được.

## 3. Severity, urgency và priority trong tình huống chưa có tác động

Không nên gán mức độ chỉ dựa trên việc hiện tại có người dùng bị ảnh hưởng hay không. Cần xem xét cả hậu quả có thể xảy ra nếu không hành động và độ gần của thời điểm đó.

- **Severity (mức độ nghiêm trọng):** quy mô và hậu quả của tác động thực tế hoặc có khả năng xảy ra. Một dependency duy nhất có thể làm dừng toàn bộ giao dịch thanh toán có thể có severity tiềm tàng cao dù hiện chưa có request lỗi.
- **Urgency (độ khẩn cấp):** còn bao lâu trước khi cần hành động để tránh tác động. Đĩa dự kiến đầy trong 20 phút có urgency cao hơn đĩa dự kiến đầy trong 20 ngày.
- **Priority (mức ưu tiên):** thứ tự xử lý do tổ chức xác định từ severity, urgency, phạm vi, khả năng khắc phục và các công việc cạnh tranh.

Một cảnh báo dự phòng có thể có severity tiềm tàng cao nhưng urgency thấp nếu còn nhiều ngày để xử lý. Một cảnh báo khác có thể có severity trung bình nhưng urgency cao vì giới hạn sẽ bị chạm trước khi ca trực kết thúc. Nhãn P1/P2/P3 hoặc SEV1/SEV2 không có ý nghĩa thống nhất giữa mọi tổ chức; cần dùng ma trận nội bộ đã được công bố.

### 3.1. Ma trận quyết định tham khảo

| Tình trạng | Severity tiềm tàng | Urgency | Cách xử lý gợi ý |
|---|---|---|---|
| Headroom giảm chậm, còn nhiều thời gian và có phương án đơn giản | Thấp đến trung bình | Thấp | Ticket có owner và hạn xử lý |
| Xu hướng tăng ổn định, có thể chạm ngưỡng trong vài ngày | Trung bình | Trung bình | Cảnh báo cho đội sở hữu, lập kế hoạch khắc phục |
| Có thể chạm giới hạn trong vài giờ, cần phối hợp nhiều đội | Cao | Cao | Gửi kênh trực hoặc gọi người phụ trách trong giờ vận hành; đặt thời hạn rõ |
| Có thể gây gián đoạn trước lần phản ứng theo lịch tiếp theo | Cao | Rất cao | Paging đội trực và xử lý như rủi ro sự cố sắp xảy ra |
| SLI đã xấu đi hoặc người dùng bắt đầu bị ảnh hưởng | Theo tác động thực tế | Theo thời gian chịu đựng | Dùng quy trình symptom/incident tương ứng |

Ma trận này là điểm bắt đầu. Tổ chức cần định nghĩa rõ ai được paging, thời gian phản hồi theo từng mức và điều kiện mở incident.

## 4. Đánh giá rủi ro bằng headroom và time-to-impact

Một chỉ số hiện tại chưa đủ để đánh giá cảnh báo dự phòng. Hãy xem cả khoảng cách tới giới hạn và tốc độ thay đổi.

**Headroom** là phần năng lực còn lại trước khi chạm giới hạn đã xác định. Ví dụ, nếu filesystem có 100 GB và còn trống 15 GB, headroom là 15 GB hoặc 15% tổng dung lượng.

**Time-to-impact** là thời gian ước lượng trước khi một giới hạn bị chạm hoặc một SLI có nguy cơ suy giảm, dựa trên tốc độ thay đổi hiện tại. Với dung lượng còn trống `A` và tốc độ tiêu thụ trung bình `r` byte/giây, ước lượng đơn giản là:

\[
\text{Time-to-full} \approx \frac{A}{r}
\]

Ví dụ, filesystem còn 18 GB và đang tăng 300 MB mỗi giờ. Nếu tốc độ này ổn định, thời gian tới khi đầy vào khoảng 60 giờ. Nếu tốc độ tăng lên 2 GB mỗi giờ, thời gian chỉ còn khoảng 9 giờ.

Đây là phép ngoại suy, không phải cam kết. Tốc độ có thể thay đổi theo giờ, batch, retention, chiến dịch hoặc hành vi người dùng. Khi dự báo, hãy ghi rõ cửa sổ dữ liệu, độ tin cậy và giả định; tránh trình bày time-to-impact như một thời điểm chắc chắn.

### 4.1. So sánh thời gian còn lại với thời gian phản ứng

Một quy tắc thực dụng là so sánh thời gian dự kiến tới giới hạn với tổng thời gian cần để nhận cảnh báo, xác minh, phê duyệt và khắc phục:

\[
\text{Safety margin} = \text{Time-to-impact} - \text{Response time}
\]

Nếu safety margin lớn, đội có thể xử lý theo lịch. Nếu margin nhỏ hoặc âm, cần nâng mức phản ứng. Response time cần bao gồm thời gian thông báo và escalation, không chỉ thời gian chạy lệnh sửa chữa.

Ví dụ: hàng đợi dự kiến vượt giới hạn trong 90 phút; đội cần 30 phút để xác minh và 45 phút để tăng worker capacity. Safety margin chỉ còn 15 phút. Dù người dùng chưa bị ảnh hưởng, đây có thể là cảnh báo cần xử lý trong ca trực hiện tại.

## 5. Chọn tín hiệu dẫn báo có ý nghĩa

Tín hiệu dẫn báo tốt có mối liên hệ rõ với giới hạn phục vụ hoặc một SLI. Không phải metric nào tăng đều cũng đáng cảnh báo.

| Tín hiệu | Rủi ro có thể báo trước | Chỉ số cần đối chiếu |
|---|---|---|
| Disk available giảm | Ghi dữ liệu thất bại, log hoặc database ngừng hoạt động | Tốc độ tăng dữ liệu, dung lượng tuyệt đối, thời gian tới đầy |
| Queue depth/age tăng | Tác vụ trễ hoặc quá hạn | Tốc độ enqueue/dequeue, thời gian xử lý, tuổi của phần tử cũ nhất |
| Connection pool gần đầy | Request phải chờ hoặc timeout | Số kết nối active, wait time, DB latency, timeout rate |
| Memory available giảm | OOM hoặc GC pause tăng | Working set, tốc độ tăng, restart, GC pause |
| Worker utilization cao kéo dài | Không còn khả năng hấp thụ burst | Throughput, backlog growth, thời gian xử lý và capacity dự phòng |
| Certificate gần hết hạn | TLS handshake thất bại khi chứng chỉ hết hạn | Ngày hết hạn, thời gian gia hạn và dependency sử dụng chứng chỉ |

Hãy ưu tiên tín hiệu có thể diễn giải thành hành động. CPU 90% trong một thời điểm có thể bình thường nếu hệ thống được thiết kế để tận dụng CPU và latency vẫn ổn định. Queue age tăng liên tục hoặc thời gian tới đầy giảm nhanh thường cung cấp thông tin trực tiếp hơn về rủi ro.

## 6. Đặt ngưỡng cảnh báo dự phòng

Không nên chỉ đặt một ngưỡng phần trăm chung cho mọi service. Ngưỡng phải gắn với giới hạn kỹ thuật, SLO, lưu lượng và thời gian đội ngũ cần để phản ứng.

Các yếu tố cần xem xét:

- **Giới hạn thực tế:** dung lượng tối đa, connection limit, throughput tối đa hoặc deadline của tác vụ.
- **Headroom tối thiểu:** phần năng lực cần giữ để hấp thụ burst, failover hoặc tăng trưởng bất thường.
- **Tốc độ suy giảm:** metric đang tiến gần giới hạn nhanh đến đâu.
- **Độ bền của tín hiệu:** duy trì trong bao lâu để loại bỏ spike ngắn.
- **Mùa vụ và lịch vận hành:** giờ cao điểm, batch, ngày cuối tháng hoặc chiến dịch có thể làm thay đổi baseline.
- **Thời gian khắc phục:** thời gian cần để bổ sung capacity, gia hạn chứng chỉ hoặc xử lý backlog.
- **Tác động tới SLO:** giới hạn nào sẽ làm latency, availability hoặc task completion suy giảm trước.

Ví dụ với filesystem, có thể có hai mức:

- Warning khi dung lượng còn dưới 20% trong 15 phút, để tạo ticket và dự báo time-to-full.
- Page khi dung lượng còn dưới 5% hoặc dự báo sẽ đầy trước thời gian cần để xử lý, đặc biệt với volume ghi dữ liệu của dịch vụ trọng yếu.

Các con số trên chỉ là ví dụ. Volume có tốc độ tăng khác nhau và khả năng mở rộng khác nhau nên cần hiệu chỉnh bằng dữ liệu thực tế.

## 7. Kết hợp điều kiện để giảm cảnh báo sai

Một cảnh báo dự phòng có thể dùng nhiều điều kiện để phân biệt tín hiệu có ý nghĩa với dao động ngắn.

### 7.1. Kết hợp ngưỡng hiện tại và thời gian duy trì

Ví dụ, queue depth phải lớn hơn 500 trong 10 phút mới tạo cảnh báo. Cách này phù hợp khi giá trị có thể dao động ngắn quanh ngưỡng.

### 7.2. Kết hợp mức hiện tại và tốc độ tăng

Queue depth ở mức 600 nhưng giảm đều có thể ít rủi ro hơn queue depth ở mức 400 và tăng 100 phần tử mỗi phút. Theo dõi cả giá trị và xu hướng giúp nhận ra thời điểm cần hành động.

### 7.3. Kết hợp với tín hiệu SLI

Nếu connection pool tăng nhưng p95 latency và error ratio vẫn bình thường, cảnh báo có thể ở mức dự phòng. Nếu latency bắt đầu tăng hoặc request chờ pool vượt ngưỡng, nâng cấp thành cảnh báo triệu chứng.

### 7.4. Dùng điều kiện lưu lượng hoặc hoạt động

Một metric tỷ lệ hoặc dự báo có thể thiếu ý nghĩa khi không có traffic. Chỉ đánh giá trong thời gian service được kỳ vọng hoạt động hoặc khi có đủ mẫu. Với queue, số phần tử và tuổi phần tử thường có ý nghĩa ngay cả khi request rate hiện tại thấp.

## 8. Ví dụ PromQL cho cảnh báo trước tác động

Các truy vấn sau minh họa cách biểu diễn tín hiệu. Cần xác minh metric, nhãn, đơn vị và hành vi thực tế của exporter trước khi dùng.

### 8.1. Dự báo filesystem sẽ đầy trong một giờ

```promql
predict_linear(
  node_filesystem_avail_bytes{mountpoint="/data", fstype!="tmpfs"}[30m],
  3600
) < 0
```

`predict_linear()` ngoại suy xu hướng tuyến tính từ 30 phút gần nhất thêm 3.600 giây. Kết quả âm gợi ý dung lượng khả dụng có thể xuống dưới 0 trong khoảng một giờ nếu xu hướng tiếp diễn. Cần kết hợp với ngưỡng dung lượng tuyệt đối, thời gian duy trì và loại trừ volume có workload theo batch.

### 8.2. Phát hiện queue backlog kéo dài

```promql
queue_depth{queue="orders"} > 500
```

Trong alert rule có thể thêm `for: 10m`. Với queue quan trọng, nên theo dõi thêm tuổi phần tử cũ nhất hoặc thời gian hoàn tất dự kiến, vì backlog 500 công việc có thể bình thường với một hệ thống nhưng nguy hiểm với hệ thống khác.

### 8.3. Phát hiện tốc độ queue tăng

Nếu `queue_depth` là gauge, có thể ước lượng tốc độ thay đổi bằng:

```promql
deriv(queue_depth{queue="orders"}[15m]) > 5
```

Điều kiện này biểu thị queue depth tăng trung bình hơn 5 phần tử mỗi giây theo độ dốc hồi quy trong 15 phút. Đơn vị và ngưỡng cần được xác minh theo hệ thống; nếu queue depth dao động mạnh hoặc có nhiều đợt batch, hãy dùng cửa sổ và ngưỡng phù hợp.

### 8.4. Connection pool gần giới hạn

```promql
(
  db_pool_connections_active
  /
  db_pool_connections_max
) > 0.85
```

Điều kiện này biểu diễn mức sử dụng pool trên 85%. Để biến nó thành cảnh báo dự phòng có ý nghĩa, kết hợp thời gian duy trì và đối chiếu wait time/timeout. Nếu pool đạt 95% trong khi request bắt đầu chờ, có thể cần nâng mức phản ứng.

## 9. Chọn kênh và hành động theo mức rủi ro

Thông báo dự phòng cần có owner và một hạn hành động. Nếu chỉ gửi vào chat chung mà không ai chịu trách nhiệm, cảnh báo có thể bị bỏ qua.

| Mức rủi ro | Kênh gợi ý | Hành động |
|---|---|---|
| Thấp, còn nhiều headroom | Dashboard hoặc digest | Theo dõi xu hướng, đưa vào capacity review |
| Trung bình, cần xử lý trong vài ngày | Ticket có owner và due date | Lập kế hoạch tăng capacity hoặc tối ưu |
| Cao, có thể chạm giới hạn trong ca hiện tại | Kênh trực của đội sở hữu, có xác nhận | Điều tra và xử lý trong ca; cập nhật dự báo |
| Rất cao, có thể gây tác động trước khi phản ứng theo lịch | Pager/on-call và escalation | Xử lý ưu tiên cao, chuẩn bị biện pháp giảm thiểu |
| SLI đã suy giảm hoặc người dùng bị ảnh hưởng | Quy trình incident theo severity | Xác minh tác động, điều phối và khôi phục |

Một cảnh báo dự phòng cần nêu thời hạn phản hồi cụ thể, ví dụ “review trong 4 giờ” hoặc “xử lý trước 17:00 UTC”, nếu đó là quy ước của đội. Không nên dùng `page` cho mọi cảnh báo capacity vì paging liên tục sẽ làm giảm sự chú ý dành cho sự cố thực tế.

## 10. Điều kiện nâng cấp và hạ cấp

Đặt trước các điều kiện chuyển trạng thái để cảnh báo dự phòng không bị treo vô thời hạn hoặc chỉ được nâng cấp theo cảm tính.

### Nâng cấp khi:

- Time-to-impact nhỏ hơn thời gian cần để xử lý cộng với safety margin.
- Headroom giảm dưới ngưỡng nguy hiểm hoặc tốc độ suy giảm tăng rõ rệt.
- Tín hiệu dự phòng được xác nhận bởi một metric độc lập, chẳng hạn queue age tăng cùng queue depth.
- SLI bắt đầu xấu đi, latency tăng hoặc tỷ lệ lỗi vượt ngưỡng.
- Phương án giảm thiểu không còn khả dụng hoặc cần phối hợp nhiều đội.

### Hạ cấp hoặc đóng khi:

- Xu hướng suy giảm đã dừng và headroom được phục hồi đủ lâu.
- Dữ liệu xác nhận dự báo ban đầu không còn đúng, chẳng hạn batch hoàn tất và backlog giảm.
- Công việc đã được giao owner, có kế hoạch và thời hạn rõ ràng; phần rủi ro còn lại được theo dõi theo quy trình.
- Metric không còn đáng tin cậy; khi đó chuyển sang cảnh báo telemetry/data quality thay vì tuyên bố rủi ro đã hết.

Đóng cảnh báo không có nghĩa là bỏ qua công việc. Nếu cần hành động dài hạn, ticket phải giữ owner, due date và tiêu chí hoàn tất.

## 11. Ví dụ tổng hợp: hàng đợi xử lý đơn hàng

Một hệ thống nhận 80 công việc mỗi giây và worker xử lý 82 công việc mỗi giây. Backlog đang ổn định. Sau một thay đổi, throughput giảm còn 70 công việc mỗi giây trong khi tốc độ đầu vào vẫn 80. Queue depth tăng thêm khoảng 10 công việc mỗi giây.

Ban đầu, người dùng vẫn thấy thao tác tạo đơn hàng thành công vì API chỉ ghi sự kiện vào queue. Nhưng nếu backlog tiếp tục tăng, thời gian xử lý đơn hàng sẽ vượt mục tiêu nghiệp vụ và các tác vụ downstream có thể bị trễ.

Một chiến lược cảnh báo có thể gồm:

1. Cảnh báo dự phòng khi queue depth tăng liên tục và queue age tiến gần 50% deadline xử lý.
2. Ticket cho đội sở hữu worker nếu time-to-impact còn nhiều giờ.
3. Nâng cấp sang kênh trực nếu dự báo queue age sẽ vượt deadline trước khi đội có thể xử lý theo lịch.
4. Chuyển sang cảnh báo triệu chứng/incident khi tỷ lệ tác vụ quá hạn hoặc trải nghiệm người dùng bắt đầu xấu đi.
5. Đóng cảnh báo dự phòng sau khi throughput phục hồi, backlog giảm và queue age trở lại vùng an toàn trong khoảng xác nhận.

Không nên chỉ theo dõi queue depth. Một backlog lớn có thể bình thường nếu worker xử lý nhanh và deadline còn xa; backlog nhỏ nhưng queue age cao có thể nguy hiểm nếu một nhóm tác vụ bị kẹt.

## 12. Nội dung cần có trong cảnh báo dự phòng

Thông báo cần giúp người nhận đánh giá mức độ và thời gian còn lại:

- Tên dịch vụ và tài nguyên/hành trình đang mất headroom.
- Giá trị hiện tại, giới hạn, mức nền và cửa sổ đo.
- Tốc độ tăng/giảm và time-to-impact ước lượng.
- Giả định hoặc độ tin cậy của dự báo.
- SLI/SLO hiện tại để xác nhận người dùng chưa bị ảnh hưởng.
- Owner, kênh nhận và hạn phản hồi.
- Bước xác minh đầu tiên, dashboard và runbook.
- Điều kiện nâng cấp nếu xu hướng tiếp tục hoặc SLI suy giảm.

Ví dụ tiêu đề: `Warning: Orders queue headroom falling — production`. Phần mô tả có thể nêu queue depth 18.000, tăng 10/s trong 15 phút, queue age lớn nhất 4 phút, deadline xử lý 20 phút, dự báo chạm deadline sau khoảng 16 phút và SLI task completion hiện vẫn đạt. Người nhận cần kiểm tra throughput worker và thay đổi gần đây ngay trong ca.

## 13. Những lỗi thường gặp

- **Chờ tới khi người dùng bị ảnh hưởng mới hành động:** bỏ lỡ thời gian cần thiết để khắc phục. Theo dõi headroom và time-to-impact.
- **Page mọi metric tăng cao:** CPU hoặc memory có thể tăng hợp lệ trong giờ cao điểm. Gắn tín hiệu với giới hạn phục vụ và SLO.
- **Dùng dự báo như một sự thật chắc chắn:** tốc độ thay đổi có thể đảo chiều. Ghi rõ cửa sổ, giả định và điều kiện xác nhận.
- **Không tính thời gian phản ứng:** dự báo còn một giờ nhưng cần hai giờ để xử lý vẫn là tình huống khẩn cấp.
- **Bỏ qua tín hiệu độc lập:** queue depth tăng nhưng queue age ổn định có thể khác với backlog nhỏ nhưng tác vụ bị kẹt. Kết hợp các chỉ số phù hợp.
- **Không có owner và due date:** cảnh báo dự phòng bị đọc nhưng không được xử lý. Gắn trách nhiệm và hạn rõ ràng.
- **Không có điều kiện nâng cấp:** cảnh báo vẫn ở mức thấp dù time-to-impact giảm nhanh. Đặt ngưỡng chuyển severity/priority.
- **Đóng alert khi metric tạm thời giảm:** xu hướng có thể quay lại hoặc backlog chưa được xử lý. Yêu cầu thời gian phục hồi và tiêu chí hoàn tất.
- **Nhầm chưa có tác động với không có rủi ro:** hệ thống có thể sắp mất khả năng phục vụ. Đánh giá hậu quả tiềm tàng và thời gian còn lại.

## 14. Checklist trước khi bật cảnh báo dự phòng

- [ ] Tín hiệu có mối liên hệ rõ với giới hạn phục vụ hoặc SLI/SLO.
- [ ] Đã xác định headroom, giới hạn và tốc độ thay đổi.
- [ ] Time-to-impact có cửa sổ đo, giả định và độ tin cậy phù hợp.
- [ ] Đã so sánh thời gian còn lại với thời gian phản ứng và khắc phục.
- [ ] Có điều kiện duy trì, minimum sample/traffic khi cần và tiêu chí xác nhận.
- [ ] Severity, urgency và priority được phân biệt theo quy ước tổ chức.
- [ ] Có owner, kênh thông báo và hạn hành động cụ thể.
- [ ] Có điều kiện nâng cấp khi SLI suy giảm hoặc safety margin không còn đủ.
- [ ] Có điều kiện hạ cấp/resolve và ticket theo dõi nếu còn công việc dài hạn.
- [ ] Đã thử tình huống spike ngắn, xu hướng tăng kéo dài, dữ liệu thiếu và phục hồi.

### Bài tập vận dụng

Một cụm worker đang xử lý queue đơn hàng. Người dùng vẫn tạo đơn hàng thành công và SLI hiện đạt mục tiêu. Queue age lớn nhất là 6 phút, deadline nghiệp vụ là 20 phút. Trong 15 phút gần nhất, queue age tăng trung bình 0,5 phút mỗi phút. Đội cần khoảng 30 phút để tăng worker capacity sau khi xác minh.

Hãy trả lời:

1. Đây là cảnh báo dự phòng hay cảnh báo triệu chứng?
2. Ước lượng thời gian còn lại trước khi queue age chạm deadline nếu xu hướng giữ nguyên.
3. Safety margin có đủ để xử lý theo lịch không?
4. Nên định tuyến cảnh báo qua ticket, kênh trực hay pager? Điều kiện nào khiến cần nâng cấp?

**Gợi ý đáp án:** Đây là cảnh báo dự phòng vì SLI và tác vụ người dùng vẫn đạt mục tiêu nhưng queue age đang tiến gần deadline. Còn 14 phút trước deadline; với 30 phút cần để tăng capacity, safety margin âm khoảng 16 phút, chưa tính thời gian thông báo và xác minh. Cần nâng mức phản ứng tới đội trực ngay trong ca, đồng thời xác minh tốc độ tăng và worker throughput. Nếu queue age tiếp tục tăng, tác vụ bắt đầu quá hạn hoặc SLI task completion suy giảm, chuyển sang cảnh báo triệu chứng/incident theo severity.

## Kết luận

Cảnh báo suy giảm dự phòng giúp đội vận hành hành động trước khi người dùng gặp lỗi. Hãy đánh giá headroom, tốc độ suy giảm, time-to-impact và thời gian cần để phản ứng; sau đó phân loại severity, urgency và priority theo quy ước rõ ràng. Dùng ngưỡng có duy trì, tín hiệu xác nhận và điều kiện nâng cấp để tránh paging do dao động ngắn nhưng không bỏ lỡ rủi ro gần. Mỗi cảnh báo cần owner, hạn hành động, bước xác minh và tiêu chí phục hồi để biến dự báo thành công việc vận hành có trách nhiệm.
