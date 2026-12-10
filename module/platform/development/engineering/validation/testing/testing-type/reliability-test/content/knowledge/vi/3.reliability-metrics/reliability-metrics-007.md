# RTO, RPO và kết quả thực tế quan sát trong thử nghiệm

*Chương: Chỉ số độ tin cậy*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, kiểm thử độ tin cậy cần chứng minh dịch vụ có thể tiếp tục hoặc khôi phục hoạt động khi process, host, dependency, mạng hay dữ liệu gặp sự cố. Hai mục tiêu thường được dùng để đánh giá khả năng khôi phục sau thảm họa là **RTO (Recovery Time Objective)** và **RPO (Recovery Point Objective)**. Chúng mô tả hai giới hạn khác nhau: thời gian dịch vụ có thể ngừng hoặc suy giảm trước khi phải phục hồi, và lượng dữ liệu doanh nghiệp chấp nhận có thể mất.

Mục tiêu được ghi trong kế hoạch chỉ là cam kết thiết kế. Để biết hệ thống có đáp ứng được hay không, nhóm phải đo kết quả thực tế trong thử nghiệm, xác định chính xác mốc bắt đầu và kết thúc, kiểm tra dữ liệu sau phục hồi, rồi so sánh kết quả với mục tiêu đã phê duyệt. Một dashboard báo process healthy hoặc một bản backup tạo thành công chưa đủ để chứng minh RTO/RPO đạt yêu cầu.

## 1. RTO và RPO đo hai giới hạn khác nhau

### 1.1. RTO — thời gian mục tiêu để khôi phục

**RTO** là khoảng thời gian tối đa mà tổ chức đặt ra để khôi phục dịch vụ sau một sự cố, theo tiêu chí phục hồi đã xác định.

RTO trả lời câu hỏi: *Dịch vụ có thể ngừng hoặc ở trạng thái không đáp ứng yêu cầu trong bao lâu trước khi tác động vượt mức doanh nghiệp chấp nhận?*

RTO phải được gắn với một dịch vụ hoặc luồng nghiệp vụ cụ thể. Ví dụ, một hệ thống đặt hàng có thể cần khôi phục khả năng tạo đơn trong 30 phút, trong khi báo cáo phân tích có thể chấp nhận thời gian phục hồi dài hơn. Không nên gán một RTO duy nhất cho mọi chức năng nếu mức độ quan trọng khác nhau.

### 1.2. RPO — điểm phục hồi dữ liệu mục tiêu

**RPO** là khoảng thời gian dữ liệu tối đa mà doanh nghiệp chấp nhận có thể mất khi xảy ra sự cố. RPO xác định mức lùi tối đa từ thời điểm sự cố đến điểm dữ liệu nhất quán gần nhất có thể khôi phục.

RPO trả lời câu hỏi: *Khi hệ thống được phục hồi, dữ liệu có thể phải quay lại thời điểm nào và lượng cập nhật đã xác nhận nào có thể không còn?*

Ví dụ, RPO 5 phút có nghĩa là tổ chức chấp nhận điểm phục hồi dữ liệu có thể lùi tối đa 5 phút so với thời điểm sự cố theo quy ước đo. Điều này không có nghĩa mọi giao dịch trong 5 phút trước sự cố chắc chắn bị mất. Kết quả thực tế có thể mất ít hơn, không mất dữ liệu đã xác nhận, hoặc vượt mục tiêu nếu replication/backup không đáp ứng.

### 1.3. So sánh RTO và RPO

| Tiêu chí | RTO | RPO |
|---|---|---|
| Tập trung vào | Thời gian phục hồi dịch vụ | Điểm phục hồi dữ liệu |
| Đơn vị thường dùng | Giây, phút, giờ | Giây, phút, giờ; kèm số giao dịch/bản ghi nếu cần |
| Câu hỏi | Khi nào luồng nghiệp vụ hoạt động trở lại? | Dữ liệu có thể phải lùi về thời điểm nào? |
| Bằng chứng | Timeline, probe nghiệp vụ, latency, error rate, khả năng xử lý tải | Commit log, transaction ID, sequence/LSN, snapshot, WAL, đối soát |
| Biện pháp ảnh hưởng | Failover, restart, redeploy, restore, chuyển vùng | Replication, backup, log shipping, snapshot, point-in-time recovery |
| Rủi ro khi vượt mục tiêu | Gián đoạn kéo dài, không đáp ứng nhu cầu nghiệp vụ | Mất hoặc phải tái tạo dữ liệu, sai lệch trạng thái nghiệp vụ |

Một hệ thống có thể đạt RTO nhưng không đạt RPO. Ví dụ, database được khởi động từ bản backup cũ rất nhanh, nhưng dữ liệu sau backup bị mất nhiều hơn giới hạn cho phép. Ngược lại, dữ liệu có thể được bảo toàn đầy đủ nhưng quy trình restore kéo dài khiến dịch vụ vượt RTO.

### 1.4. RTO/RPO trong mối quan hệ với thời gian gián đoạn tối đa

Tổ chức thường xác định thời gian gián đoạn tối đa có thể chấp nhận (Maximum Tolerable Period of Disruption hoặc Maximum Tolerable Downtime) qua phân tích tác động kinh doanh. RTO cần nằm trong giới hạn đó và nên có khoảng dự phòng cho các bước xác minh, truyền thông, xử lý backlog và biến động thực tế.

RTO cũng cần được chia thành các phần có thể quản lý:

- Thời gian phát hiện sự cố.
- Thời gian xác nhận và quyết định phương án phục hồi.
- Thời gian chuyển đổi hoặc khôi phục hạ tầng.
- Thời gian khởi động ứng dụng và dependency.
- Thời gian xác minh tính đúng đắn của dịch vụ và dữ liệu.
- Thời gian đưa traffic trở lại và đạt mức phục vụ cần thiết.

Nếu chỉ tính thời gian chạy lệnh restore, nhóm sẽ bỏ qua phần lớn thời gian mà người dùng vẫn chưa thể hoàn thành nghiệp vụ.

## 2. Xác định tiêu chí phục hồi trước khi đo

Một kết quả RTO chỉ có ý nghĩa khi nhóm biết rõ điều kiện nào được xem là “đã phục hồi”. Process chạy, container healthy, database nhận kết nối hoặc health endpoint trả 200 là các tín hiệu hữu ích, nhưng mỗi tín hiệu chỉ xác nhận một phần.

Tiêu chí phục hồi nên bao gồm:

1. **Khả dụng:** luồng nghiệp vụ quan trọng có thể nhận và xử lý request hợp lệ.
2. **Độ trễ:** latency ở mức tải đại diện nằm trong ngưỡng đã định.
3. **Tính đúng đắn:** thao tác tạo, đọc, cập nhật và đối soát cho kết quả đúng.
4. **Tính nhất quán:** replica, cache, index hoặc các kho dữ liệu dẫn xuất đạt mức nhất quán được cam kết.
5. **Năng lực:** hệ thống xử lý được mức traffic cần thiết, không chỉ một probe đơn lẻ.
6. **Tồn đọng:** queue và backlog có xu hướng giảm hoặc đã trở về ngưỡng chấp nhận.
7. **Ổn định:** hệ thống không lập tức tái diễn lỗi, restart loop hoặc tiếp tục cạn tài nguyên.

Có thể quy định hai mốc phục hồi nếu nghiệp vụ cần:

- **Service restored:** luồng người dùng quan trọng hoạt động lại và đáp ứng tiêu chí tối thiểu.
- **Fully recovered:** dữ liệu, replica, queue, tác vụ nền và năng lực xử lý đã trở về trạng thái vận hành bình thường.

RTO chính thức phải chỉ rõ mốc nào được dùng. Nếu mục tiêu áp dụng cho khả năng tiếp nhận giao dịch mới, mốc service restored có thể là kết thúc RTO; thời gian xả backlog cần được theo dõi như một chỉ số phục hồi riêng. Nếu nghiệp vụ yêu cầu mọi dữ liệu và tác vụ tồn đọng hoàn tất trước khi mở lại, tiêu chí RTO phải bao gồm các điều kiện đó.

## 3. Đo RTO thực tế trong thử nghiệm

### 3.1. Chốt mốc bắt đầu và kết thúc

Định nghĩa mốc bắt đầu trước khi chạy để tránh thay đổi cách tính sau khi biết kết quả.

Các mốc có thể ghi riêng:

- **Fault injected:** thời điểm nhóm bắt đầu tạo điều kiện lỗi.
- **Service impact begins:** thời điểm luồng nghiệp vụ bắt đầu vi phạm tiêu chí đã chọn.
- **Incident detected:** thời điểm monitoring hoặc người trực phát hiện.
- **Recovery action begins:** thời điểm bắt đầu failover, restore hoặc mitigation.
- **Service restored:** thời điểm probe nghiệp vụ xác nhận dịch vụ đạt tiêu chí phục vụ.
- **Fully recovered:** thời điểm hoàn tất các tiêu chí dữ liệu, backlog và ổn định bổ sung.

Với bài diễn tập phục hồi, RTO quan sát thường được tính từ mốc sự cố/gián đoạn đã thống nhất đến mốc service restored. Nếu chính sách bắt đầu đồng hồ từ thời điểm phát hiện hoặc khai báo incident, phải ghi rõ quy ước đó. Nên lưu cả thời điểm fault injected và service impact begins để có thể đánh giá thời gian phát hiện bị bỏ sót.

Công thức tổng quát:

\[
RTO_{\text{observed}} =
T_{\text{service restored}} - T_{\text{recovery start point}}
\]

Trong đó recovery start point phải là mốc đã quy định trong kế hoạch. Không tự ý chọn mốc bắt đầu muộn hơn chỉ để kết quả nhỏ đi.

### 3.2. Phân rã thời gian phục hồi

Một timeline hữu ích cho phép thấy thời gian bị tiêu tốn ở đâu:

\[
T_{\text{RTO}} =
T_{\text{detect}} +
T_{\text{decide}} +
T_{\text{execute}} +
T_{\text{validate}}
\]

Đây là cách phân rã vận hành. Nếu đồng hồ RTO bắt đầu từ lúc service impact begins thì thời gian phát hiện và quyết định cũng phải được tính. Nếu quy ước bắt đầu từ lúc incident được khai báo, hai phần đó cần được báo cáo riêng để không bị che khuất.

| Giai đoạn | Cần ghi nhận | Câu hỏi phân tích |
|---|---|---|
| Phát hiện | Thời điểm cảnh báo, probe đầu tiên thất bại | Monitoring phát hiện nhanh đến đâu? |
| Xác nhận và quyết định | Thời điểm xác định phạm vi, chọn runbook | Có mất thời gian vì thiếu thông tin hoặc quyền xử lý không? |
| Thực thi | Bắt đầu failover/restore/redeploy, hoàn tất thao tác | Công cụ và quy trình có hoạt động như dự kiến không? |
| Xác minh | Probe nghiệp vụ, kiểm tra dữ liệu, mở traffic | Có điều kiện nào làm chậm việc xác nhận an toàn? |
| Ổn định | Latency, error rate, queue và tài nguyên | Dịch vụ có phục hồi bền vững hay chỉ tạm thời? |

### 3.3. Ví dụ tính RTO quan sát

Giả sử một bài diễn tập database failover có timeline sau:

| Mốc | Thời điểm ví dụ |
|---|---|
| Fault được inject | 10:00:00 |
| Luồng thanh toán bắt đầu thất bại | 10:00:20 |
| Monitoring phát hiện | 10:01:10 |
| Người trực xác nhận incident | 10:02:00 |
| Bắt đầu chuyển sang replica dự phòng | 10:04:00 |
| Database mới nhận ghi | 10:12:00 |
| Probe giao dịch thành công và dữ liệu được xác minh | 10:16:00 |
| Queue tồn đọng trở về ngưỡng bình thường | 10:25:00 |

Nếu chính sách tính RTO từ thời điểm service impact begins đến khi luồng thanh toán đạt tiêu chí phục vụ, RTO quan sát là:

\[
10{:}16{:}00 - 10{:}00{:}20 = 15 \text{ phút } 40 \text{ giây}
\]

Nếu mục tiêu RTO là 20 phút, bài thử đạt mục tiêu service restored. Tuy nhiên, queue chỉ trở về ngưỡng bình thường lúc 10:25, vì vậy thời gian fully recovered kể từ service impact begins là 24 phút 40 giây. Nếu tiêu chí RTO bao gồm xử lý backlog, kết quả sẽ không đạt 20 phút. Kế hoạch cần quy định trước cách phân biệt hai mốc.

### 3.4. Đo bằng probe nghiệp vụ

Probe nên mô phỏng thao tác có ý nghĩa, ví dụ:

- Tạo một đơn hàng kiểm thử và xác minh đơn được lưu.
- Gửi một payment thử nghiệm và truy vấn trạng thái cuối cùng.
- Đọc lại dữ liệu vừa ghi qua đường đọc mà người dùng thực sự sử dụng.
- Gửi message có định danh riêng, xác minh consumer xử lý đúng một lần theo quy tắc nghiệp vụ.
- Thực hiện thao tác cập nhật và đối chiếu trạng thái ở các hệ thống liên quan.

Probe phải dùng dữ liệu và tài khoản thử nghiệm, có khả năng dọn dẹp hoặc đánh dấu bản ghi, không gây tác dụng phụ cho người dùng. Một probe chỉ gọi health endpoint không chứng minh toàn bộ luồng nghiệp vụ đã phục hồi.

### 3.5. Đồng hồ và độ chính xác đo

Để đo thời lượng, nên dùng đồng hồ monotonic trong cùng một tiến trình đo vì nó không bị nhảy khi đồng hồ hệ thống được đồng bộ lại. Để nối sự kiện giữa nhiều host, cần timestamp UTC và đồng bộ thời gian theo nguồn được quản lý. Ghi lại độ lệch đồng hồ nếu có.

Không trừ trực tiếp hai timestamp từ các máy có clock skew đáng kể rồi xem kết quả là chính xác. Nếu timestamp giữa các thành phần không đáng tin cậy, hãy ghi rõ độ bất định và dùng timeline từ hệ thống điều phối hoặc probe có nguồn thời gian đáng tin cậy.

## 4. Đo RPO thực tế và xác minh dữ liệu

### 4.1. Xác định điểm phục hồi gần nhất có thể sử dụng

RPO không chỉ là khoảng cách giữa thời điểm backup gần nhất và thời điểm sự cố. Hệ thống có thể dùng replication liên tục, transaction log, write-ahead log (WAL), snapshot hoặc point-in-time recovery. Điểm phục hồi phải là điểm **nhất quán và có thể sử dụng**, không phải timestamp mới nhất nhìn thấy trong một thành phần.

Với một kho dữ liệu, có thể xác định điểm phục hồi qua:

- Timestamp commit của giao dịch cuối cùng còn tồn tại.
- Transaction ID, sequence number hoặc log sequence number (LSN) cuối cùng có thể phục hồi.
- Điểm snapshot và phần log có thể replay an toàn.
- Mốc đồng bộ của replica đã được xác minh.
- Kết quả đối soát giữa nguồn dữ liệu và bản phục hồi.

Với nhiều kho dữ liệu, cần xác định một điểm nhất quán xuyên hệ thống. Một database có thể phục hồi đến 10:00:00 trong khi message broker chỉ có dữ liệu đến 09:58:00. Nếu hai hệ thống phải đồng bộ theo cùng giao dịch, chỉ chọn timestamp mới nhất của database sẽ tạo trạng thái không nhất quán.

### 4.2. Công thức RPO quan sát

Theo cách đo dựa trên thời gian:

\[
RPO_{\text{observed}} =
T_{\text{disruption}} - T_{\text{latest consistent recoverable point}}
\]

Thời điểm disruption và điểm dữ liệu phải dùng cùng quy ước thời gian. Với dữ liệu giao dịch, cần kiểm tra các commit đã được xác nhận trước sự cố còn tồn tại hay không. Khoảng thời gian RPO là một cách biểu diễn mức lùi của dữ liệu; số giao dịch bị mất, giá trị bị ảnh hưởng và phạm vi nghiệp vụ nên được báo cáo bổ sung.

### 4.3. Ví dụ tính RPO quan sát

Giả sử sự cố xảy ra lúc 14:30:00. Sau khi khôi phục, nhóm xác minh rằng điểm dữ liệu nhất quán gần nhất có thể sử dụng là 14:27:40.

\[
RPO_{\text{observed}} =
14{:}30{:}00 - 14{:}27{:}40
= 2 \text{ phút } 20 \text{ giây}
\]

Nếu mục tiêu RPO là 5 phút thì khoảng lùi thời gian quan sát nằm trong mục tiêu. Nhóm vẫn phải đối soát các giao dịch đã được xác nhận từ 14:27:40 đến 14:30:00 để xác định giao dịch nào thực sự mất, giao dịch nào chưa được xác nhận và giao dịch nào có thể replay.

Không được suy ra “mất 2 phút 20 giây dữ liệu” đồng nghĩa mọi dữ liệu trong khoảng đó đều mất. RPO biểu thị điểm phục hồi theo thời gian; kết quả đối soát cho biết tác động thực tế đến từng bản ghi hoặc giao dịch.

### 4.4. Phân biệt dữ liệu đã xác nhận và dữ liệu đang xử lý

Khi client gửi request, có nhiều trạng thái khác nhau:

1. Request đã tới service.
2. Service đã gửi thao tác ghi đến dependency.
3. Dependency đã ghi nhưng chưa xác nhận cho service.
4. Service đã nhận xác nhận commit.
5. Service đã trả kết quả thành công cho client.
6. Dữ liệu đã được sao chép đến miền phục hồi.

Nếu kết nối mất giữa các bước, client có thể không biết thao tác đã commit hay chưa. Khi đánh giá data loss, phải phân loại:

- **Acknowledged write:** hệ thống đã xác nhận thành công theo hợp đồng; nếu mất sau phục hồi, đây là vấn đề nghiêm trọng cần tính vào kết quả.
- **Unacknowledged/in-flight write:** thao tác đang xử lý khi sự cố xảy ra; cần xác định có được replay hoặc tra cứu trạng thái không.
- **Rejected write:** thao tác đã bị từ chối rõ ràng; không nên tính như dữ liệu đã mất.
- **Duplicate effect:** retry làm phát sinh tác dụng phụ nhiều lần; đây là lỗi toàn vẹn dữ liệu, dù không phải khoảng lùi RPO theo thời gian.
- **Derived data lag:** dữ liệu dẫn xuất hoặc replica chưa bắt kịp; cần đánh giá theo mức nhất quán đã cam kết.

Dùng request ID, transaction ID, idempotency key, message ID và commit sequence để nối request với bản ghi sau phục hồi.

### 4.5. Đối soát dữ liệu sau restore hoặc failover

Quy trình đối soát có thể gồm:

- Đếm và so sánh các bản ghi theo khóa nghiệp vụ.
- Kiểm tra giao dịch đã xác nhận có còn tồn tại không.
- Kiểm tra bản ghi trùng hoặc thiếu.
- Kiểm tra trạng thái quan hệ giữa các bảng và hệ thống.
- Kiểm tra checksum hoặc hash cho tập dữ liệu phù hợp.
- Kiểm tra sequence, offset, LSN hoặc checkpoint.
- Xác minh invariant nghiệp vụ như tổng tiền, tồn kho, số dư hoặc trạng thái đơn hàng.
- Kiểm tra message đã xử lý và message còn trong queue để tránh bỏ sót hoặc xử lý lặp.

Kết quả đối soát cần phân loại chênh lệch theo nguyên nhân: mất dữ liệu, cập nhật chưa đồng bộ, xử lý trùng, giao dịch pending hoặc sai lệch do dữ liệu thử nghiệm. Nếu không có nguồn sự thật hoặc danh sách giao dịch đã xác nhận trước sự cố, nhóm có thể không đủ bằng chứng để kết luận RPO.

## 5. RTO/RPO phụ thuộc vào chiến lược phục hồi

Các cơ chế khác nhau tạo ra thời gian và điểm phục hồi khác nhau. Không có một cơ chế phù hợp cho mọi dịch vụ.

| Chiến lược | Cách hoạt động | Tác động thường gặp đến RTO/RPO | Bằng chứng cần kiểm tra |
|---|---|---|---|
| Restart process | Khởi động lại process lỗi | RTO có thể ngắn; RPO phụ thuộc trạng thái bền vững và xử lý dang dở | Startup, readiness, request/message dang dở |
| Restart host/workload | Chuyển workload sang node khác | RTO phụ thuộc scheduler và capacity; dữ liệu local có thể bị ảnh hưởng | Node event, placement, volume, probe nghiệp vụ |
| Active-passive failover | Chuyển traffic/ghi sang bản sao dự phòng | RTO phụ thuộc phát hiện và chuyển đổi; RPO phụ thuộc replication | Leader/follower state, replication lag, write validation |
| Active-active | Nhiều vùng cùng phục vụ | Có thể giảm gián đoạn nhưng cần xử lý xung đột và consistency | Routing, quorum, conflict resolution, data reconciliation |
| Backup restore | Khôi phục từ snapshot hoặc backup | RTO có thể dài; RPO phụ thuộc tuổi backup và log replay | Backup timestamp, restore duration, point-in-time, invariant |
| Point-in-time recovery | Phục hồi snapshot và replay log đến mốc chọn | RPO có thể nhỏ hơn khoảng backup; RTO phụ thuộc kích thước và tốc độ replay | Snapshot, WAL/binlog, replay point, transaction validation |
| Rebuild/replay | Tạo lại dữ liệu từ event log hoặc nguồn sự thật | RTO phụ thuộc tốc độ tái tạo; RPO phụ thuộc độ đầy đủ của log | Event coverage, ordering, idempotency, reconciliation |

### 5.1. Replication đồng bộ và bất đồng bộ

**Synchronous replication** thường chỉ xác nhận ghi sau khi điều kiện đồng bộ đã đạt theo cấu hình. Điều này có thể giảm nguy cơ mất dữ liệu đã xác nhận khi một node gặp lỗi, nhưng tăng latency ghi và có thể làm giảm khả năng ghi khi replica hoặc đường mạng không sẵn sàng.

**Asynchronous replication** cho phép primary xác nhận trước khi replica dự phòng nhận đủ dữ liệu. Cách này có thể giảm latency ghi và cho phép tiếp tục hoạt động khi replica chậm, nhưng tạo replication lag và nguy cơ mất các commit chưa được chuyển sang điểm phục hồi.

Tên gọi synchronous hoặc asynchronous chưa đủ để kết luận RPO bằng 0 hay khác 0. Cần đọc chính sách acknowledgement, số replica bắt buộc, quorum, durability của storage và hành vi failover. Kết quả thực tế phải được xác minh bằng transaction ID hoặc log sequence sau khi chuyển đổi.

### 5.2. Backup và point-in-time recovery

Backup định kỳ thường tạo khoảng cách giữa thời điểm hiện tại và điểm khôi phục. Transaction log hoặc WAL có thể cho phép replay đến một thời điểm gần hơn, nhưng chỉ khi log được lưu đầy đủ, không bị hỏng và có thể truy cập sau sự cố.

Một bài thử restore cần ghi:

- Thời điểm backup bắt đầu và hoàn tất.
- Điểm dữ liệu nhất quán mà backup đại diện.
- Các log cần replay và log cuối cùng có thể sử dụng.
- Thời gian chuẩn bị môi trường, restore, replay và xác minh.
- Tập giao dịch kiểm tra và kết quả đối soát.
- Thời điểm luồng nghiệp vụ thực sự hoạt động lại.

Đừng tính RTO chỉ bằng thời gian công cụ báo “restore complete”. Phần xác minh, đổi endpoint, cấp quyền, mở traffic và kiểm tra nghiệp vụ có thể kéo dài đáng kể.

### 5.3. Failover không đồng nghĩa đã phục hồi hoàn toàn

Sau failover, hệ thống có thể phục vụ traffic nhưng vẫn còn:

- Replica cũ chưa đồng bộ.
- Queue chưa xử lý hết.
- Cache chứa dữ liệu stale.
- Tác vụ nền bị bỏ lỡ hoặc chạy trùng.
- Connection pool của client vẫn trỏ đến endpoint cũ.
- Giao dịch đang ở trạng thái không xác định.
- Capacity dự phòng thấp hơn mức tải cần thiết.

Do đó, cần ghi cả thời điểm service restored và fully recovered, cùng tiêu chí tương ứng.

## 6. Thiết kế bài kiểm thử đo RTO/RPO

### 6.1. Chuyển mục tiêu thành tiêu chí có thể kiểm chứng

Trước khi thử nghiệm, lập bảng mục tiêu cho từng luồng:

| Trường | Ví dụ minh họa | Cần xác nhận |
|---|---|---|
| Dịch vụ/luồng | Tạo và xác nhận đơn hàng | Phạm vi API và nghiệp vụ |
| RTO mục tiêu | Không quá 20 phút | Mốc bắt đầu và tiêu chí service restored |
| RPO mục tiêu | Không quá 5 phút | Cách xác định disruption và consistent point |
| Tải kiểm thử | 80 request/giây | Phân bố thao tác và concurrency |
| Dữ liệu kiểm thử | Giao dịch có ID duy nhất | Nguồn đối soát và invariant |
| Cơ chế phục hồi | Database failover | Cấu hình replica và quyền chuyển đổi |
| Điều kiện đạt | RTO và RPO trong mục tiêu, giao dịch đúng | Probe, timeline và đối soát |

Các con số chỉ là ví dụ. RTO/RPO phải xuất phát từ phân tích tác động kinh doanh, yêu cầu hợp đồng và khả năng kỹ thuật đã được xác nhận.

### 6.2. Chuẩn bị trước khi inject lỗi

- Chọn môi trường thử nghiệm được cô lập và xác định rõ failure domain.
- Ghi build, cấu hình, topology, số replica và vị trí dữ liệu.
- Tạo tập giao dịch kiểm thử có định danh duy nhất.
- Xác định các thao tác được xem là đã xác nhận.
- Kiểm tra baseline của service, dependency, replication và telemetry.
- Xác nhận backup, snapshot hoặc log có thể dùng để phục hồi.
- Chuẩn bị runbook, quyền thao tác và phương pháp dừng injection.
- Xác định người vận hành, người quan sát và người xác nhận kết quả.
- Ghi rõ RTO/RPO bắt đầu và kết thúc theo quy ước nào.

Nếu baseline đã lỗi, dữ liệu đầu vào không đối soát được hoặc hệ thống quan sát thiếu, hãy xử lý điều kiện đó trước khi bắt đầu. Kết quả của một thử nghiệm không có bằng chứng đáng tin cậy không nên được dùng để xác nhận mục tiêu.

### 6.3. Các bước chạy thử

1. **Ghi baseline:** xác nhận luồng nghiệp vụ hoạt động, ghi danh sách giao dịch và điểm dữ liệu ban đầu.
2. **Bắt đầu tải đại diện:** tạo request hoặc message ở mức đã định, ghi nhận request ID và commit sequence.
3. **Inject fault:** dừng process/host, làm dependency unavailable, tạo network partition hoặc kích hoạt kịch bản restore theo kế hoạch.
4. **Ghi mốc sự cố:** lưu thời điểm fault, thời điểm service impact, thời điểm phát hiện và phạm vi ảnh hưởng.
5. **Thực hiện phục hồi:** chạy failover, restart hoặc restore theo runbook; ghi từng hành động và timestamp.
6. **Probe dịch vụ:** thực hiện giao dịch kiểm thử và xác nhận service restored theo tiêu chí đã thống nhất.
7. **Đối soát dữ liệu:** so sánh giao dịch đã xác nhận trước sự cố với dữ liệu sau phục hồi; xác định latest consistent recoverable point.
8. **Theo dõi ổn định:** kiểm tra latency, error rate, replica, queue và tài nguyên trong khoảng thời gian đã định.
9. **Tính RTO/RPO:** dùng các mốc thời gian đã thống nhất, ghi công thức và nguồn dữ liệu.
10. **Lưu kết quả:** đính kèm timeline, log, trace, metric, kết quả probe và báo cáo đối soát.

### 6.4. Kịch bản kiểm thử thường dùng

| Kịch bản | Mục tiêu RTO | Mục tiêu RPO | Bằng chứng trọng tâm |
|---|---|---|---|
| Process crash khi đang xử lý | Khởi động và phục vụ lại request | Xác định giao dịch/message dang dở có được giữ hoặc replay | Restart timeline, idempotency, transaction state |
| Host/node failure | Workload được chuyển sang node khác | Dữ liệu trên volume hoặc replica có còn đầy đủ | Node event, failover, sequence và probe |
| Database primary failure | Chuyển writer sang replica | Kiểm tra commit cuối cùng được bảo toàn | Replication lag, LSN, acknowledged transaction |
| Network partition | Phục hồi giao tiếp và vai trò hợp lệ | Kiểm tra ghi ở từng phía và xung đột | Quorum, leader state, reconciliation |
| Backup restore | Restore và mở lại luồng nghiệp vụ | Xác định điểm snapshot/log phục hồi | Backup timestamp, restore log, đối soát |
| Data corruption | Khôi phục bản dữ liệu đúng | Xác định phạm vi dữ liệu phải quay lại | Checksum, point-in-time, invariant |
| Region failover | Chuyển traffic sang vùng còn hoạt động | Xác minh replication và dữ liệu liên vùng | Routing timeline, replica state, transaction inventory |

Không cần chạy mọi kịch bản trong một lần. Hãy ưu tiên tình huống có tác động lớn và có khả năng xảy ra, sau đó mở rộng sang tình huống kết hợp khi đã hiểu kết quả từng miền.

## 7. Đọc kết quả: đạt, không đạt hay chưa đủ bằng chứng

Một bài kiểm thử cần đánh giá riêng RTO, RPO và tính đúng đắn dữ liệu. Không nên gộp tất cả thành một kết quả “pass” nếu một trong các phần chưa được xác minh.

| Kết quả | RTO | RPO | Diễn giải |
|---|---|---|---|
| Đạt cả hai | RTO quan sát không vượt mục tiêu | RPO quan sát không vượt mục tiêu | Bằng chứng phục hồi phù hợp với kịch bản đã thử |
| Chỉ đạt RTO | Trong mục tiêu | Vượt mục tiêu | Dịch vụ trở lại nhanh nhưng dữ liệu lùi xa hơn mức chấp nhận |
| Chỉ đạt RPO | Vượt mục tiêu | Trong mục tiêu | Dữ liệu được bảo toàn nhưng thời gian khôi phục quá lâu |
| Không đạt cả hai | Vượt mục tiêu | Vượt mục tiêu | Cần xem lại chiến lược, năng lực và quy trình phục hồi |
| Chưa đủ bằng chứng | Không đo được đáng tin cậy | Không xác minh được điểm dữ liệu | Thiếu timeline, probe, transaction inventory hoặc telemetry |

Ngoài RTO/RPO, cần phân loại tính toàn vẹn:

- Không có giao dịch đã xác nhận nào bị mất.
- Có giao dịch mất nhưng nằm trong phạm vi RPO đã chấp nhận.
- Có giao dịch mất vượt mục tiêu.
- Có giao dịch trùng hoặc sai thứ tự.
- Có giao dịch ở trạng thái pending hoặc không xác định.
- Không thể đối soát vì thiếu nguồn dữ liệu hoặc bằng chứng.

Nếu RTO đạt nhưng có giao dịch bị trùng, bài thử vẫn có thể không đạt yêu cầu nghiệp vụ. RTO/RPO là hai mục tiêu quan trọng nhưng không thay thế các tiêu chí đúng đắn, bảo mật và toàn vẹn dữ liệu.

## 8. Ví dụ báo cáo kết quả thực tế

Giả sử mục tiêu đã được phê duyệt cho dịch vụ đơn hàng:

- RTO mục tiêu: 20 phút từ thời điểm service impact begins đến khi luồng tạo đơn đáp ứng tiêu chí.
- RPO mục tiêu: 5 phút từ thời điểm disruption đến điểm dữ liệu nhất quán gần nhất có thể khôi phục.
- Dữ liệu thử: 12.000 giao dịch có ID duy nhất, trong đó 11.950 giao dịch đã được xác nhận trước sự cố.
- Kịch bản: database primary mất khả dụng, hệ thống failover sang replica dự phòng.

Kết quả quan sát:

| Chỉ số | Mục tiêu | Thực tế | Kết quả |
|---|---:|---:|---|
| Thời gian phát hiện | Theo quy trình vận hành | 1 phút 10 giây | Ghi nhận |
| Thời gian service restored | RTO ≤ 20 phút | 15 phút 40 giây | Đạt |
| Thời gian fully recovered | Theo tiêu chí backlog | 24 phút 40 giây | Cần theo dõi riêng |
| Điểm dữ liệu phục hồi | RPO ≤ 5 phút | Lùi 2 phút 20 giây | Đạt |
| Giao dịch đã xác nhận bị mất | Theo chính sách RPO và nghiệp vụ | 0 | Đạt |
| Giao dịch bị trùng | 0 | 2 | Không đạt tính toàn vẹn |
| Giao dịch pending cần đối soát | Có quy trình xử lý | 8 | Cần xử lý và xác minh |

Kết luận đúng phải nêu: RTO service restored và RPO theo điểm dữ liệu đều nằm trong mục tiêu ở kịch bản này; tuy nhiên hai giao dịch bị trùng khiến kiểm thử chưa đạt toàn bộ tiêu chí nghiệp vụ. Tám giao dịch pending cần được tra cứu trạng thái và đối soát trước khi đóng bài thử. Thời gian xả backlog cũng dài hơn thời gian service restored và phải được báo cáo riêng.

Ví dụ cho thấy một con số RTO/RPO đạt không thể thay thế việc kiểm tra giao dịch. Kết quả cần phản ánh cả thời gian, điểm dữ liệu, số giao dịch mất/trùng và trạng thái phục hồi.

## 9. Mẫu ghi nhận kết quả RTO/RPO

Có thể dùng mẫu sau để chuẩn hóa kết quả. Các giá trị trong dấu ngoặc nhọn cần được thay bằng dữ liệu thực tế:

~~~yaml
test:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  business_flow: "<critical-business-flow>"
  build: "<commit-or-version>"
  environment: "<environment-and-region>"
  scenario: "<failure-scenario>"

objectives:
  rto_target_seconds: 1200
  rto_start_definition: "service impact begins"
  rto_recovery_definition: "critical business probe passes"
  rpo_target_seconds: 300
  rpo_disruption_definition: "declared data-affecting disruption"

timeline:
  fault_injected_at: "<UTC timestamp>"
  service_impact_began_at: "<UTC timestamp>"
  incident_detected_at: "<UTC timestamp>"
  recovery_action_started_at: "<UTC timestamp>"
  service_restored_at: "<UTC timestamp>"
  fully_recovered_at: "<UTC timestamp>"

rto:
  observed_seconds: "<calculated duration>"
  detection_seconds: "<duration>"
  decision_seconds: "<duration>"
  execution_seconds: "<duration>"
  validation_seconds: "<duration>"
  target_met: true

rpo:
  disruption_at: "<UTC timestamp>"
  latest_consistent_recoverable_point: "<UTC timestamp>"
  observed_seconds: "<calculated duration>"
  target_met: true
  replication_position: "<LSN, sequence, offset or snapshot ID>"

data_validation:
  acknowledged_transactions_before_failure: "<count>"
  acknowledged_transactions_recovered: "<count>"
  missing_transactions: "<count>"
  duplicate_transactions: "<count>"
  pending_transactions: "<count>"
  invariant_check: "<pass/fail and evidence>"
  reconciliation_result: "<summary>"

recovery_evidence:
  business_probe: "<probe and result>"
  metrics: ["<dashboard or metric references>"]
  logs_traces: ["<log or trace references>"]
  backup_or_snapshot: "<identifier and timestamp>"
  operator_actions: ["<action and timestamp>"]

assessment:
  rto_result: "pass | fail | inconclusive"
  rpo_result: "pass | fail | inconclusive"
  data_integrity_result: "pass | fail | inconclusive"
  limitations: ["<known evidence gaps>"]
  corrective_actions: ["<owner, action, due date>"]
~~~

Mẫu trên cần được điều chỉnh theo cách hệ thống lưu transaction ID, LSN, offset hoặc snapshot. Không điền giá trị mặc định là đạt khi chưa có bằng chứng. Nếu không đo được một mốc, để trạng thái chưa xác định và giải thích nguyên nhân.

## 10. Những sai lầm thường gặp khi đo RTO/RPO

- **Tính RTO từ lúc bắt đầu chạy lệnh restore:** bỏ qua thời gian phát hiện, quyết định, xác minh và mở traffic. Hãy ghi đủ timeline theo quy ước đã thống nhất.
- **Coi health check là phục hồi:** process healthy nhưng giao dịch vẫn lỗi hoặc dữ liệu sai. Hãy dùng probe nghiệp vụ và kiểm tra dữ liệu.
- **Dùng thời điểm backup gần nhất làm RPO mà không restore:** backup có thể không nhất quán hoặc log cần thiết bị thiếu. Hãy restore và xác minh điểm dữ liệu thực tế.
- **Đồng nhất RPO với số giao dịch bị mất:** RPO là khoảng lùi thời gian; cần báo cáo riêng số giao dịch mất, trùng và pending.
- **Bỏ qua commit chưa rõ trạng thái:** client timeout không chứng minh thao tác chưa được ghi. Hãy tra cứu transaction ID trước khi retry.
- **Chỉ kiểm tra primary hoặc một replica:** các hệ thống liên quan có thể ở điểm đồng bộ khác nhau. Hãy xác định điểm phục hồi nhất quán xuyên hệ thống.
- **Không tính backlog:** service nhận request mới nhưng tác vụ cũ chưa được xử lý. Hãy ghi riêng service restored và fully recovered.
- **Dùng timestamp từ host lệch đồng hồ:** phép trừ thời gian sai. Hãy đồng bộ nguồn thời gian và ghi độ bất định.
- **Đổi tiêu chí sau khi chạy:** làm kết quả không thể so sánh. Hãy phê duyệt định nghĩa mốc bắt đầu, kết thúc và điều kiện đạt trước thử nghiệm.
- **Chỉ báo cáo một lần chạy tốt:** một kết quả không đại diện mọi failure mode. Hãy lưu điều kiện thử và lặp lại các kịch bản quan trọng.

## 11. Checklist trước khi xác nhận RTO/RPO

- [ ] RTO và RPO có chủ sở hữu, phạm vi dịch vụ và nguồn gốc từ yêu cầu nghiệp vụ.
- [ ] Mốc bắt đầu và kết thúc RTO được định nghĩa trước khi thử.
- [ ] Tiêu chí service restored dựa trên probe nghiệp vụ, latency và tính đúng đắn.
- [ ] Mốc disruption và cách xác định điểm phục hồi nhất quán được ghi rõ.
- [ ] Có danh sách giao dịch đã xác nhận trước sự cố để đối soát.
- [ ] Backup, snapshot, log hoặc replica đã được kiểm tra khả năng phục hồi.
- [ ] Timestamp và nguồn thời gian giữa các hệ thống đủ tin cậy.
- [ ] Timeline có thời điểm inject, impact, detect, action, restore và fully recovered.
- [ ] Kết quả có số giao dịch mất, trùng, pending và sai lệch dữ liệu.
- [ ] RTO, RPO và data integrity được đánh giá riêng.
- [ ] Các giới hạn bằng chứng và hành động khắc phục có người phụ trách.

## 12. Biến kết quả thử nghiệm thành cải thiện độ tin cậy

Sau mỗi bài thử, không chỉ ghi “đạt” hoặc “không đạt”. Hãy tìm phần thời gian và dữ liệu gây ra khoảng cách so với mục tiêu:

- Nếu phát hiện chậm, cải thiện probe, cảnh báo, runbook và quyền điều phối.
- Nếu quyết định chậm, chuẩn hóa tiêu chí chọn failover, restore hoặc degraded mode.
- Nếu thực thi chậm, tự động hóa các bước lặp lại và đo năng lực hạ tầng phục hồi.
- Nếu xác minh chậm, chuẩn bị probe nghiệp vụ, transaction inventory và công cụ đối soát.
- Nếu RPO vượt mục tiêu, xem lại replication acknowledgement, tần suất backup, log shipping và điểm phục hồi.
- Nếu có duplicate hoặc trạng thái pending, cải thiện idempotency, transaction status lookup và quy trình replay.
- Nếu backlog kéo dài, đánh giá capacity dự phòng, backpressure và tốc độ consumer sau phục hồi.

Mỗi hành động cần có chủ sở hữu, hạn hoàn thành và cách kiểm chứng lại. Sau khi thay đổi, chạy lại cùng kịch bản với cùng điều kiện hoặc ghi rõ khác biệt để so sánh công bằng. Một kết quả thử nghiệm chỉ chứng minh hệ thống đã đáp ứng tiêu chí trong điều kiện được thử; cần kiểm tra nhiều failure mode, tải và miền lỗi để có bằng chứng rộng hơn.

RTO cho biết dịch vụ mất bao lâu để trở lại tiêu chí phục vụ đã thống nhất; RPO cho biết điểm dữ liệu có thể khôi phục lùi bao xa so với sự cố. Khi đo cả hai bằng timeline đáng tin cậy, probe nghiệp vụ và đối soát giao dịch, nhóm có thể xác định chính xác hệ thống đã phục hồi đến đâu, phần dữ liệu nào bị ảnh hưởng và cải tiến nào cần thực hiện để đáp ứng cam kết độ tin cậy.
