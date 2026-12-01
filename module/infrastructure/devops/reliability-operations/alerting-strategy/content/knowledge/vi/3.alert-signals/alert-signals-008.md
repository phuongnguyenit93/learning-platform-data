# Xác định tín hiệu dẫn dắt và tín hiệu xác nhận sự cố

Khi thiết kế cảnh báo, không phải mọi tín hiệu đều cho biết cùng một điều. Có tín hiệu xuất hiện trước khi người dùng nhận thấy vấn đề, chẳng hạn hàng đợi tăng nhanh hoặc connection pool gần cạn. Có tín hiệu cho thấy tác động đã xảy ra, chẳng hạn tỷ lệ giao dịch thất bại tăng hoặc SLI độ trễ vượt mục tiêu. Phân biệt hai nhóm này giúp đội vận hành phát hiện nguy cơ sớm, xác minh sự cố bằng bằng chứng phù hợp và chọn thời điểm phản ứng.

**Tín hiệu dẫn dắt (leading signal)** báo hiệu một điều kiện có thể dẫn đến suy giảm dịch vụ trong tương lai gần. **Tín hiệu xác nhận (confirming signal)** cung cấp bằng chứng rằng suy giảm hoặc tác động đang thực sự xảy ra. Một tín hiệu có thể giữ vai trò khác nhau tùy kiến trúc, tải và chuỗi phụ thuộc của dịch vụ; không nên phân loại chỉ dựa trên tên metric.

Sau bài học này, bạn có thể:

- Mô tả chuỗi nhân quả từ thay đổi bên trong hệ thống đến tác động người dùng.
- Phân biệt tín hiệu dẫn dắt, tín hiệu xác nhận và tín hiệu chỉ cung cấp ngữ cảnh.
- Chọn tín hiệu theo thời gian báo trước, mức liên hệ với SLI, độ tin cậy và khả năng hành động.
- Kết hợp nhiều tín hiệu mà không tạo điều kiện AND quá chặt hoặc che mất sự cố.
- Xây dựng ví dụ cảnh báo sớm và cảnh báo xác nhận cho một luồng nghiệp vụ.
- Kiểm tra tín hiệu bằng dữ liệu lịch sử, thử nghiệm có kiểm soát và sự cố thực tế.

## 1. Bắt đầu từ chuỗi nhân quả

Một sự cố thường phát triển qua nhiều lớp. Ví dụ, một worker xử lý chậm khiến hàng đợi tăng, thời gian chờ của tác vụ dài hơn, rồi người dùng thấy giao dịch hoàn tất chậm hoặc thất bại.

~~~mermaid
flowchart LR
    A["Tải tăng hoặc worker chậm"] --> B["Saturation và hàng đợi tăng"]
    B --> C["Tuổi thông điệp và thời gian chờ tăng"]
    C --> D["Độ trễ luồng nghiệp vụ tăng"]
    D --> E["Tỷ lệ giao dịch thất bại tăng"]
    E --> F["SLI suy giảm, error budget bị tiêu thụ"]
~~~

Trong ví dụ này:

- Mức sử dụng worker, tốc độ tăng hàng đợi và số tác vụ đang chờ có thể là tín hiệu dẫn dắt.
- Tuổi của thông điệp cũ nhất cho biết tác vụ đang chờ bao lâu; nó có thể là tín hiệu trung gian rất gần tác động.
- Độ trễ hoàn tất giao dịch, tỷ lệ thất bại và SLO burn rate là các tín hiệu xác nhận tác động đến dịch vụ hoặc người dùng.

Chuỗi này không phải lúc nào cũng tuyến tính. Một dependency có thể hỏng đột ngột và làm giao dịch thất bại ngay mà không có dấu hiệu bão hòa trước đó. Một lỗi logic cũng có thể làm kết quả nghiệp vụ sai trong khi CPU, bộ nhớ và latency vẫn bình thường. Vì vậy, hãy lập bản đồ các đường dẫn sự cố quan trọng thay vì giả định mọi incident đều đi qua một chuỗi giống nhau.

### Ba vai trò tín hiệu cần phân biệt

| Vai trò | Câu hỏi tín hiệu trả lời | Ví dụ | Hành động thường gặp |
|---|---|---|---|
| Dẫn dắt | Điều gì đang thay đổi và có thể gây tác động tiếp theo? | Hàng đợi tăng liên tục, connection pool chờ lâu, dung lượng đĩa giảm nhanh. | Kiểm tra sớm, tăng năng lực, giảm tải hoặc xử lý nguyên nhân trước khi SLI suy giảm. |
| Xác nhận | Người dùng hoặc mục tiêu dịch vụ đã bị ảnh hưởng chưa? | Tỷ lệ request lỗi, độ trễ giao dịch, synthetic check thất bại, SLO burn rate cao. | Page hoặc mở incident theo mức tác động và chính sách trực. |
| Ngữ cảnh | Sự kiện nào có thể giải thích thay đổi đang quan sát? | Deployment mới, thay đổi cấu hình, đợt tăng traffic, bảo trì dependency. | Đưa vào notification và dùng để điều tra; thường không tự tạo page. |

Tín hiệu xác nhận không nhất thiết phải chờ hậu quả nghiêm trọng. Một SLI bắt đầu suy giảm đã là bằng chứng về tác động, dù hệ thống vẫn còn khả năng phục hồi trước khi vi phạm SLO. Tương tự, tín hiệu dẫn dắt không phải lúc nào cũng chỉ là metric hạ tầng; số lần retry tăng hoặc tốc độ xử lý thấp hơn tốc độ tiếp nhận cũng có thể báo trước rủi ro.

## 2. Tín hiệu dẫn dắt: phát hiện nguy cơ trước khi người dùng bị ảnh hưởng

Tín hiệu dẫn dắt hữu ích khi nó xuất hiện đủ sớm để đội vận hành còn thời gian can thiệp. Giá trị của nó phụ thuộc vào ba yếu tố:

1. **Quan hệ nhân quả:** tín hiệu có liên quan hợp lý đến một kiểu suy giảm cụ thể hay chỉ biến động cùng lúc?
2. **Thời gian báo trước:** từ lúc tín hiệu vượt điều kiện đến lúc SLI bị ảnh hưởng còn bao lâu?
3. **Khả năng hành động:** đội có thể làm gì khi nhận cảnh báo và hành động đó có thể ngăn hoặc giảm tác động không?

Một metric tăng trước incident trong một biểu đồ lịch sử chưa đủ để kết luận nó là tín hiệu dẫn dắt tốt. Cần kiểm tra nhiều tình huống, cả những lần metric tăng nhưng không xảy ra sự cố, để biết tín hiệu có dự báo đủ chính xác và ổn định hay không.

### Các nhóm tín hiệu dẫn dắt thường gặp

| Nhóm | Tín hiệu ví dụ | Rủi ro có thể báo trước |
|---|---|---|
| Saturation | CPU, memory, file descriptor, connection pool hoặc thread pool tiến gần giới hạn. | Hệ thống mất headroom, request phải chờ hoặc bị từ chối. |
| Backlog | Độ sâu hàng đợi, số tác vụ pending, tuổi thông điệp cũ nhất, dead-letter queue. | Tác vụ hoàn tất trễ, hết hạn hoặc không thể xử lý kịp. |
| Throughput | Tốc độ xử lý thấp hơn tốc độ tiếp nhận trong một khoảng thời gian. | Backlog sẽ tiếp tục tăng dù số lượng hiện tại chưa lớn. |
| Dependency | Connection wait, replication lag, pool wait, latency nội bộ hoặc tỷ lệ retry. | Dependency có thể trở thành nút thắt cho luồng người dùng. |
| Capacity trend | Dung lượng đĩa, quota, số IP, số worker hoặc số kết nối khả dụng giảm theo thời gian. | Tài nguyên có thể chạm giới hạn trước khi kỳ tải tiếp theo kết thúc. |
| Change context | Deployment, thay đổi cấu hình, migration hoặc thay đổi traffic. | Giúp tập trung điều tra khi tín hiệu kỹ thuật bắt đầu đổi khác. |

### Quan sát tốc độ thay đổi, không chỉ giá trị hiện tại

Giá trị tức thời có thể đánh lừa. Hàng đợi 500 thông điệp có thể bình thường khi hệ thống xử lý 10.000 thông điệp mỗi phút, nhưng rất nguy hiểm nếu worker chỉ xử lý 5 thông điệp mỗi phút và hàng đợi đang tăng nhanh.

Với hàng đợi, cần xem đồng thời:

- **Depth:** hiện có bao nhiêu mục đang chờ?
- **Ingress rate:** mỗi giây có bao nhiêu mục mới được thêm vào?
- **Processing rate:** mỗi giây có bao nhiêu mục được xử lý thành công?
- **Oldest age:** mục cũ nhất đã chờ bao lâu?

Nếu tốc độ tiếp nhận lớn hơn tốc độ xử lý trong thời gian đủ dài, backlog sẽ tăng. Ước lượng đơn giản về thời gian để xử lý hết backlog hiện tại, khi tốc độ xử lý ròng dương, là:

\[
T_{\text{drain}} \approx
\frac{\text{backlog hiện tại}}
{\text{processing rate} - \text{ingress rate}}
\]

Ví dụ, hàng đợi có 12.000 mục, worker xử lý 150 mục/giây và hệ thống tiếp nhận 100 mục/giây. Tốc độ giảm backlog ròng là 50 mục/giây, nên cần khoảng 240 giây để xử lý hết nếu các tốc độ giữ ổn định. Nếu ingress rate bằng hoặc lớn hơn processing rate, backlog không tự giảm; cần tăng năng lực, giảm đầu vào hoặc xử lý nguyên nhân.

Đây chỉ là ước lượng. Tác vụ có thời gian xử lý khác nhau, retry, ưu tiên, giới hạn concurrency và lịch sử backlog có thể làm thời gian thực tế khác đáng kể. Tuổi thông điệp cũ nhất thường gần với trải nghiệm người dùng hơn depth đơn thuần.

### Dùng headroom và xu hướng cho tín hiệu tài nguyên

CPU ở mức 85% không tự động có nghĩa là sự cố sắp xảy ra. Một dịch vụ có thể vận hành ổn định ở mức đó nếu còn đủ năng lực xử lý burst. Ngược lại, bộ nhớ còn 30% nhưng đang tăng rất nhanh do memory leak có thể cần chú ý sớm.

Khi đánh giá tín hiệu tài nguyên, hãy xem:

- Giá trị hiện tại so với giới hạn thực tế.
- Tốc độ tăng hoặc giảm trong nhiều cửa sổ.
- Chu kỳ tải, giờ cao điểm và sự kiện đã biết.
- Thời gian cần để bổ sung tài nguyên hoặc giảm tải.
- Mối liên hệ với queue age, request latency, lỗi và SLO.

Một cảnh báo dung lượng đĩa có thể dựa trên ngưỡng phần trăm còn trống và tốc độ tăng dữ liệu. Nếu dự báo cho thấy đĩa sẽ đầy trước khi đội có thể can thiệp, cảnh báo cần xuất hiện sớm hơn. Dự báo chỉ đáng tin trong khoảng thời gian mà xu hướng hiện tại còn có ý nghĩa; không ngoại suy một đường thẳng quá xa khi tải biến động theo mùa hoặc theo chiến dịch.

## 3. Tín hiệu xác nhận: chứng minh tác động đang xảy ra

Tín hiệu xác nhận thường gần với trải nghiệm người dùng, hợp đồng dịch vụ hoặc kết quả nghiệp vụ. Chúng trả lời câu hỏi: hệ thống có đang phục vụ đúng yêu cầu hay không?

### Các nguồn xác nhận quan trọng

- **SLI từ request thực tế:** tỷ lệ request thành công, độ trễ p95/p99, tỷ lệ timeout hoặc tỷ lệ request bị từ chối.
- **SLI của tác vụ bất đồng bộ:** tỷ lệ job hoàn tất đúng hạn, thời gian từ lúc nhận đến lúc hoàn tất, tỷ lệ job thất bại.
- **Tín hiệu nghiệp vụ:** thanh toán thành công, đơn hàng được tạo, đăng nhập hoàn tất hoặc giao dịch được ghi nhận đúng.
- **Synthetic monitoring:** kiểm tra định kỳ một luồng người dùng từ bên ngoài hoặc từ vị trí độc lập với dịch vụ.
- **Dependency outcome:** tỷ lệ truy vấn database hoặc lời gọi dịch vụ phụ thuộc thất bại, khi dependency đó trực tiếp ảnh hưởng đến request.
- **SLO burn rate:** tốc độ tiêu thụ error budget cho biết mức suy giảm có đang đe dọa mục tiêu trong kỳ hay không.

Ưu tiên tín hiệu đo đúng điều người dùng cần. Ví dụ, HTTP 200 chưa chắc chứng minh thanh toán thành công nếu response chỉ xác nhận đã nhận yêu cầu nhưng giao dịch chưa được xử lý. Với luồng nghiệp vụ nhiều bước, nên có tín hiệu cho kết quả cuối cùng hoặc thời gian hoàn tất toàn luồng.

### Tín hiệu xác nhận cần đủ mẫu và đủ phạm vi

Tỷ lệ lỗi 50% có thể chỉ đến từ một request thất bại trong hai request. Trước khi dùng tỷ lệ để page, hãy xem mẫu số, số lượng lỗi tuyệt đối và phạm vi traffic. Với dịch vụ ít traffic, một lỗi đơn lẻ có thể quan trọng, nhưng ngưỡng cần được thiết kế theo mức độ quan trọng của giao dịch và cách SLI được định nghĩa.

Một tỷ lệ toàn hệ thống cũng có thể che sự cố ở một vùng nhỏ. Ví dụ, 1% người dùng ở một region bị lỗi có thể biến mất trong tỷ lệ tổng hợp toàn cầu. Hãy phân vùng tín hiệu theo những chiều có ý nghĩa vận hành như region, cluster, tenant tier hoặc luồng nghiệp vụ, nhưng tránh nhãn có cardinality cao như user_id và request_id.

Synthetic check bổ sung góc nhìn độc lập nhưng cũng có giới hạn: một probe ở một vị trí không đại diện cho mọi người dùng; probe có thể thất bại do chính môi trường kiểm tra. Khi có thể, so sánh synthetic với telemetry request thực tế và kiểm tra từ nhiều vị trí.

## 4. Tín hiệu xác nhận và tín hiệu dẫn dắt bổ trợ nhau

Không nên yêu cầu mọi cảnh báo phải có cả hai nhóm tín hiệu. Nếu SLI trực tiếp cho thấy checkout thất bại trên diện rộng hoặc SLO burn rate vượt ngưỡng page, đội trực cần phản ứng ngay cả khi không có tín hiệu dẫn dắt trước đó. Một lỗi phần mềm hoặc sự cố dependency đột ngột có thể không để lại dấu hiệu cảnh báo sớm.

Ngược lại, một tín hiệu dẫn dắt có thời gian báo trước ngắn và hành động rõ ràng có thể cần cảnh báo trước khi SLI suy giảm. Ví dụ, filesystem dự kiến đầy trong 15 phút trong khi quy trình mở rộng dung lượng cần 30 phút. Chờ đến khi request ghi dữ liệu thất bại là quá muộn.

### Mẫu kết hợp thường dùng

| Mẫu | Logic | Khi phù hợp | Rủi ro cần kiểm soát |
|---|---|---|---|
| Cảnh báo sớm riêng | Leading signal vượt ngưỡng hoặc tăng nhanh trong thời gian xác định. | Có thời gian can thiệp và hành động phòng ngừa rõ. | False positive nếu tín hiệu không liên hệ đủ chặt với tác động. |
| Xác nhận trực tiếp | Confirming signal cho thấy SLI hoặc luồng người dùng suy giảm. | Tác động cần phản ứng ngay hoặc có nguy cơ vi phạm SLO. | Tín hiệu trễ hoặc tỷ lệ thiếu mẫu có thể làm chậm hay gây nhiễu. |
| Dẫn dắt kèm xác nhận | Leading signal và confirming signal cùng chỉ về một vấn đề. | Dùng để tăng độ tin cậy khi từng tín hiệu riêng lẻ dễ nhiễu. | Điều kiện AND quá chặt có thể bỏ lỡ incident khi một nguồn dữ liệu mất hoặc đến trễ. |
| Một trong nhiều tín hiệu xác nhận | Bất kỳ SLI quan trọng nào vượt ngưỡng đều có thể kích hoạt. | Các triệu chứng độc lập đều cần hành động, ví dụ thanh toán thất bại hoặc login không khả dụng. | Cần grouping để nhiều alert cùng sự cố không tạo quá nhiều page. |
| Dẫn dắt theo mức độ | Cảnh báo sớm ở mức ticket; khi tác động hoặc tốc độ tăng vượt ngưỡng cao hơn thì page. | Muốn có thời gian xử lý và escalation theo mức rủi ro. | Cần định nghĩa rõ ngưỡng nâng mức và tránh page lặp. |

Một nguyên tắc thực tế là giữ đường cảnh báo độc lập cho tín hiệu xác nhận có mức tác động cao. Có thể kết hợp tín hiệu để tăng độ tin cậy của cảnh báo sớm, nhưng không để một metric dẫn dắt thiếu dữ liệu ngăn cảnh báo SLI quan trọng.

### Phân biệt xác nhận độc lập với dữ liệu trùng nguồn

Hai biểu đồ không nhất thiết là hai bằng chứng độc lập. Chẳng hạn, tỷ lệ lỗi và số lỗi tuyệt đối có thể được tính từ cùng một counter. Nếu counter đó bị mất hoặc gắn nhãn sai, cả hai cùng sai theo một cách.

Khi cần xác nhận, hãy cân nhắc nguồn dữ liệu khác nhau:

- Metrics server-side và synthetic check từ bên ngoài.
- Request thành công và kết quả cuối cùng trong hệ thống nghiệp vụ.
- Queue depth và tuổi thông điệp cũ nhất từ broker.
- Application latency và thời gian xử lý được đo tại gateway.

Không phải lúc nào cũng cần hai nguồn độc lập để page. Một SLI được định nghĩa tốt, đo đáng tin và gắn trực tiếp với tác động có thể đủ. Mục tiêu là hiểu giới hạn của bằng chứng, không phải tăng số lượng điều kiện.

## 5. Ví dụ: phát hiện sớm sự cố ở luồng checkout

Giả sử checkout nhận yêu cầu thanh toán, đưa tác vụ vào queue và worker gọi payment provider. Người dùng cần biết giao dịch được hoàn tất trong thời gian phù hợp.

| Tín hiệu | Vai trò | Diễn giải | Phản ứng |
|---|---|---|---|
| Tốc độ nhận tác vụ cao hơn tốc độ xử lý | Dẫn dắt | Backlog có khả năng tiếp tục tăng. | Kiểm tra tải, worker concurrency và dependency. |
| Queue depth tăng liên tục | Dẫn dắt | Công việc đang tích tụ. | Kiểm tra xu hướng và tốc độ giảm backlog dự kiến. |
| Tuổi tác vụ cũ nhất vượt thời gian xử lý kỳ vọng | Dẫn dắt gần tác động | Một số giao dịch có thể sắp trễ SLA nghiệp vụ. | Điều tra worker và payment provider; cân nhắc tăng mức cảnh báo. |
| Connection wait hoặc retry tới payment provider tăng | Dẫn dắt / chẩn đoán | Dependency có thể làm worker chậm. | Kiểm tra giới hạn kết nối, timeout và chính sách retry. |
| Tỷ lệ thanh toán hoàn tất đúng hạn giảm | Xác nhận | Người dùng đã bị ảnh hưởng. | Page đội checkout theo mức độ và phạm vi. |
| Tỷ lệ giao dịch thất bại hoặc timeout tăng | Xác nhận | Luồng nghiệp vụ đang suy giảm. | Mở incident, xác định region và dependency bị ảnh hưởng. |
| SLO burn rate cao | Xác nhận theo mục tiêu | Error budget bị tiêu thụ nhanh. | Ưu tiên khôi phục và đánh giá tác động đến SLO. |

Một thiết kế hợp lý có thể tạo cảnh báo sớm khi queue age tăng liên tục trong vài phút và có đủ backlog để gây trễ. Cảnh báo này có thể là ticket hoặc warning nếu còn thời gian xử lý. Nếu queue age tiến gần giới hạn nghiệp vụ hoặc payment completion SLI bắt đầu suy giảm, mức độ có thể tăng lên page. Nếu SLI xác nhận tác động nghiêm trọng ngay từ đầu, page phải hoạt động độc lập với cảnh báo queue.

### Ví dụ biểu thức minh họa

Các biểu thức sau minh họa cách đặt câu hỏi cho dữ liệu. Tên metric, nhãn và ngưỡng phải được điều chỉnh theo instrumentation và SLO thật.

~~~promql
# Tín hiệu dẫn dắt: số tác vụ đang chờ theo cluster
sum by (cluster) (checkout_queue_depth) > 1000
~~~

~~~promql
# Tín hiệu dẫn dắt gần tác động: tuổi tác vụ cũ nhất
max by (cluster) (checkout_queue_oldest_message_age_seconds) > 120
~~~

~~~promql
# Tín hiệu xác nhận: tỷ lệ request checkout trả về lỗi 5xx
(
  sum by (cluster) (
    rate(http_requests_total{service="checkout", status=~"5.."}[5m])
  )
  /
  sum by (cluster) (
    rate(http_requests_total{service="checkout"}[5m])
  )
) > 0.02
~~~

Các ví dụ trên chưa bao gồm điều kiện traffic tối thiểu, thời gian duy trì, severity, labels sở hữu hoặc annotations. Trong cấu hình thật, cần thêm điều kiện phù hợp để tránh tỷ lệ không ổn định khi số request quá thấp, đồng thời có cảnh báo riêng cho trường hợp không có dữ liệu hoặc không có traffic. Không dùng queue depth cố định làm tiêu chuẩn duy nhất: ngưỡng phải được đặt theo tốc độ xử lý, tuổi tác vụ và thời hạn nghiệp vụ.

## 6. Quy trình chọn tín hiệu cho một dịch vụ

Hãy chọn tín hiệu theo một quy trình có thể kiểm tra được:

1. **Xác định luồng người dùng quan trọng.** Liệt kê thao tác mà người dùng cần hoàn thành và kết quả được xem là thành công.
2. **Định nghĩa SLI và SLO.** Chọn phép đo phản ánh kết quả, đơn vị đủ điều kiện, cửa sổ đo và mục tiêu.
3. **Liệt kê cách luồng có thể hỏng.** Xem lỗi ứng dụng, dependency chậm, thiếu capacity, backlog, mất dữ liệu quan sát và thay đổi triển khai.
4. **Vẽ chuỗi nhân quả.** Với mỗi kiểu hỏng, ghi điều kiện khởi đầu, dấu hiệu trung gian và tác động cuối.
5. **Gán vai trò cho từng tín hiệu.** Đánh dấu leading, confirming hoặc context; ghi rõ lý do và khoảng thời gian báo trước.
6. **Xác định hành động.** Nêu người sở hữu, hành động đầu tiên và thời gian cần phản ứng.
7. **Chọn ngưỡng và cửa sổ.** Dùng dữ liệu bình thường, sự cố trước đây, thử tải và thời gian phục hồi để đặt ngưỡng.
8. **Kiểm tra trường hợp thiếu dữ liệu.** Xác định hành vi khi metric biến mất, exporter ngừng hoạt động hoặc traffic bằng không.
9. **Thử tình huống bình thường và bất thường.** Đo false positive, missed detection và thời gian báo trước.
10. **Rà soát sau incident.** Điều chỉnh vai trò, ngưỡng, nội dung và tuyến nhận dựa trên bằng chứng mới.

### Mẫu bảng kiểm kê tín hiệu

| Trường | Nội dung cần ghi |
|---|---|
| Service / flow | Dịch vụ và luồng người dùng được bảo vệ. |
| Failure mode | Kiểu hỏng mà tín hiệu hướng tới. |
| Signal name | Tên metric, event hoặc phép đo. |
| Role | Leading, confirming hoặc context. |
| Causal link | Vì sao tín hiệu liên quan đến failure mode. |
| Lead time | Khoảng thời gian báo trước ước tính, hoặc ghi rõ không có. |
| Threshold / window | Điều kiện và cửa sổ đánh giá. |
| Data source | Nguồn, độ trễ, độ phủ và người sở hữu dữ liệu. |
| Action / owner | Hành động đầu tiên và đội chịu trách nhiệm. |
| Validation | Sự cố, thử nghiệm hoặc dữ liệu dùng để xác nhận tín hiệu. |

## 7. Đánh giá chất lượng của một tín hiệu

Một tín hiệu tốt cần đúng về kỹ thuật và hữu ích trong vận hành. Hãy đánh giá các khía cạnh sau:

- **Độ liên hệ:** tín hiệu có liên quan đến failure mode và SLI cần bảo vệ không?
- **Thời gian báo trước:** tín hiệu xuất hiện trước tác động bao lâu, và khoảng đó có đủ cho hành động không?
- **Độ phủ:** tín hiệu có bao quát các region, cluster, tenant hoặc loại request quan trọng không?
- **Độ trễ dữ liệu:** metrics pipeline, batch job hoặc exporter có làm tín hiệu đến quá muộn không?
- **Tính ổn định:** metric có bị reset, thiếu mẫu, đổi đơn vị hoặc thay đổi ý nghĩa sau deployment không?
- **Độ đặc hiệu:** khi tín hiệu kích hoạt, bao nhiêu trường hợp thực sự dẫn đến rủi ro hoặc tác động cần xử lý?
- **Độ nhạy:** có incident nào xảy ra mà tín hiệu không đổi hoặc không đạt ngưỡng?
- **Khả năng hành động:** người nhận có thể thực hiện bước cụ thể nào?
- **Quyền sở hữu:** ai chịu trách nhiệm duy trì phép đo và xử lý cảnh báo?

Với tín hiệu dẫn dắt, hãy đo cả lead time và tỷ lệ cảnh báo sớm không dẫn đến sự cố. Với tín hiệu xác nhận, hãy đo độ trễ phát hiện và mức độ phản ánh đúng trải nghiệm người dùng. Không tối ưu một chỉ số riêng lẻ: giảm false positive bằng cách kéo dài cửa sổ quá mức có thể làm thời gian phát hiện tăng và bỏ lỡ sự cố ngắn nhưng nghiêm trọng.

### Đọc lại tín hiệu qua lịch sử incident

Sau mỗi incident, dựng lại dòng thời gian:

- Khi nào tín hiệu dẫn dắt đầu tiên thay đổi?
- Khi nào SLI hoặc tín hiệu nghiệp vụ bắt đầu suy giảm?
- Khi nào alert firing và notification đến người trực?
- Người trực còn bao nhiêu thời gian để ngăn tác động?
- Tín hiệu nào đã nhiễu, thiếu dữ liệu hoặc không có người sở hữu?

Nếu tín hiệu dẫn dắt chỉ thay đổi sau khi SLI đã xấu, nó có thể là tín hiệu xác nhận hoặc chẩn đoán chứ không có giá trị báo trước. Nếu nó thường xuyên kích hoạt mà không có tác động, hãy kiểm tra điều kiện tải, ngưỡng, cửa sổ hoặc giả thuyết nhân quả.

## 8. Các lỗi thường gặp khi kết hợp tín hiệu

- Gọi mọi metric hạ tầng là tín hiệu dẫn dắt dù chưa chứng minh quan hệ với tác động.
- Xem một metric tăng trước incident trong một lần là bằng chứng dự báo đáng tin.
- Dùng CPU hoặc memory cao làm page dù dịch vụ vẫn đáp ứng SLO và còn đủ headroom.
- Chỉ dùng tỷ lệ lỗi mà không kiểm tra mẫu số, lưu lượng thấp hoặc phân vùng người dùng.
- Dùng một tín hiệu tổng hợp toàn cầu khiến sự cố ở một region nhỏ bị che khuất.
- Yêu cầu cả leading và confirming cùng đúng cho mọi page, khiến sự cố đột ngột không được phát hiện.
- Dùng hai phép đo từ cùng một nguồn như thể chúng là xác nhận độc lập.
- Không có alert cho metric mất dữ liệu, exporter chết hoặc traffic biến mất.
- Dùng threshold cố định mà không xem tốc độ thay đổi và thời gian cần để can thiệp.
- Không xác định hành động và owner cho cảnh báo sớm, khiến người trực chỉ nhận thêm một thông báo.

## 9. Kiểm thử thiết kế tín hiệu

Kiểm thử phải chứng minh cả khả năng phát hiện và hành vi khi không có sự cố. Có thể dùng replay dữ liệu lịch sử, dữ liệu tổng hợp, staging hoặc thử tải có kiểm soát.

| Tình huống | Kết quả mong đợi |
|---|---|
| Tải tăng nhưng worker vẫn xử lý nhanh hơn đầu vào | Không page chỉ vì traffic tăng; dashboard vẫn cho thấy tải. |
| Worker chậm và queue depth tăng liên tục | Cảnh báo dẫn dắt xuất hiện trong khoảng thời gian đã định. |
| Queue depth cao nhưng queue age vẫn thấp và đang giảm | Không nâng severity chỉ dựa vào depth. |
| Queue age vượt thời hạn nghiệp vụ | Cảnh báo tăng mức phù hợp, hoặc SLI tác vụ trễ xác nhận tác động. |
| Payment provider ngừng phản hồi đột ngột | SLI lỗi/timeout có thể page dù không có cảnh báo dẫn dắt trước đó. |
| Metric xác nhận bị mất hoặc exporter ngừng hoạt động | Cảnh báo mất telemetry được phát hiện theo chính sách. |
| Một region nhỏ bị lỗi trong khi tổng thể bình thường | Tín hiệu theo region vẫn phát hiện được sự cố. |
| Deployment làm metric đổi tên hoặc đơn vị | Kiểm thử phát hiện rule không còn dữ liệu hoặc ngữ nghĩa bị thay đổi. |

Khi kiểm tra, ghi lại thời điểm tín hiệu dẫn dắt kích hoạt, thời điểm tín hiệu xác nhận thay đổi, thời điểm notification đến người nhận và kết quả hành động. Nếu một cảnh báo sớm không cho đội đủ thời gian xử lý, hãy xem lại thời gian báo trước, ngưỡng và quy trình phản ứng.

## 10. Checklist trước khi đưa thiết kế tín hiệu vào vận hành

- [ ] Mỗi tín hiệu gắn với một luồng người dùng hoặc failure mode cụ thể.
- [ ] Vai trò leading, confirming hoặc context có lý do rõ ràng.
- [ ] Chuỗi nhân quả được mô tả và có bằng chứng từ dữ liệu hoặc thử nghiệm.
- [ ] Lead time của tín hiệu dẫn dắt đủ cho hành động dự kiến, hoặc được ghi rõ là không có.
- [ ] Tín hiệu xác nhận phản ánh SLI, kết quả nghiệp vụ hoặc trải nghiệm người dùng.
- [ ] Ngưỡng xem xét giá trị hiện tại, tốc độ thay đổi, số mẫu và cửa sổ đánh giá.
- [ ] Tín hiệu được phân vùng theo phạm vi cần bảo vệ mà không tạo cardinality quá cao.
- [ ] Có cách phát hiện mất dữ liệu, mất traffic và exporter ngừng hoạt động.
- [ ] Cảnh báo xác nhận quan trọng vẫn hoạt động độc lập khi tín hiệu dẫn dắt thiếu dữ liệu.
- [ ] Mỗi cảnh báo có owner, hành động đầu tiên và mức độ phản ứng.
- [ ] Đã kiểm tra cả false positive, missed detection và thời gian báo trước.
- [ ] Có quy trình rà soát tín hiệu sau incident và thay đổi dịch vụ.

## Kết luận

Tín hiệu dẫn dắt cho biết rủi ro đang hình thành; tín hiệu xác nhận cho biết dịch vụ hoặc người dùng đã chịu tác động. Hãy phân loại chúng dựa trên chuỗi nhân quả và thời điểm xuất hiện, kiểm tra quan hệ bằng dữ liệu thực tế, rồi thiết kế các đường cảnh báo phù hợp với mức độ khẩn cấp. Cảnh báo sớm giúp đội vận hành có thời gian can thiệp; cảnh báo xác nhận bảo đảm sự cố ảnh hưởng đến người dùng vẫn được phát hiện và xử lý ngay cả khi không có dấu hiệu báo trước.
