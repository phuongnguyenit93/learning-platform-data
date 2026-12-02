# RPO, RTO và kiểm chứng khả năng phục hồi từ bản sao lưu

Một hệ thống lưu trữ bền vững cần giữ dữ liệu qua sự cố và có khả năng đưa dịch vụ trở lại trạng thái sử dụng được. Ổ đĩa dự phòng, bản sao dữ liệu hoặc một quy trình backup chạy thành công riêng lẻ chưa đủ để chứng minh khả năng phục hồi. Khi hệ thống gặp lỗi, tổ chức cần biết có thể mất tối đa bao nhiêu dữ liệu, mất bao lâu để khôi phục dịch vụ và liệu bản sao lưu có thực sự dùng được hay không.

Hai chỉ số quan trọng để mô tả mục tiêu phục hồi là **Recovery Point Objective (RPO)** và **Recovery Time Objective (RTO)**. RPO xác định mức mất dữ liệu có thể chấp nhận, còn RTO xác định thời gian gián đoạn dịch vụ có thể chấp nhận. Hai chỉ số này cần gắn với quy trình sao lưu, lưu giữ bản sao, khôi phục, kiểm thử và trách nhiệm vận hành.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học tìm hiểu cơ chế lưu trữ và độ tin cậy của hệ thống máy tính. Bài học này kết nối các khái niệm lưu trữ bền vững với cách thiết kế chiến lược backup và phục hồi sau sự cố, từ đó đánh giá được một hệ thống có đáp ứng yêu cầu nghiệp vụ hay không.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích RPO và RTO bằng ngôn ngữ nghiệp vụ và kỹ thuật.
- Phân biệt thời điểm dữ liệu có thể khôi phục với thời gian đưa dịch vụ trở lại hoạt động.
- Chuyển yêu cầu nghiệp vụ thành mục tiêu RPO/RTO có thể đo lường.
- Phân biệt backup, snapshot, replication và archive.
- Chọn chiến lược backup phù hợp với mức độ quan trọng, dung lượng và tốc độ thay đổi dữ liệu.
- Mô tả quy trình khôi phục và nhận diện các phụ thuộc có thể kéo dài thời gian phục hồi.
- Thiết kế bài kiểm thử restore, thu thập bằng chứng và đánh giá kết quả theo RPO/RTO.
- Nhận diện các rủi ro như bản sao lưu bị hỏng, bị mã hóa cùng hệ thống chính hoặc không thể truy cập do thiếu khóa.

## 1. RPO và RTO trả lời hai câu hỏi khác nhau

### 1.1. Recovery Point Objective (RPO)

**RPO** là mức mất dữ liệu tối đa mà tổ chức chấp nhận, được đo bằng khoảng thời gian dữ liệu có thể bị mất khi xảy ra sự cố.

Ví dụ, một dịch vụ có RPO là 30 phút nghĩa là sau khi phục hồi, tổ chức chấp nhận dữ liệu mới nhất có thể chỉ đến thời điểm cách lúc sự cố xảy ra tối đa 30 phút. Các giao dịch sau mốc khôi phục đó có thể cần được tái tạo hoặc chấp nhận mất theo chính sách nghiệp vụ.

RPO không phải là dung lượng dữ liệu được phép mất. Nó là khoảng thời gian của phần dữ liệu có thể không còn sau sự cố. Tuy nhiên, khi tốc độ phát sinh dữ liệu thay đổi, cùng một RPO có thể tương ứng với lượng dữ liệu mất rất khác nhau.

Ví dụ:

- Hệ thống A ghi 10 giao dịch mỗi phút. RPO 15 phút có thể tương ứng khoảng 150 giao dịch.
- Hệ thống B ghi 10.000 sự kiện mỗi phút. Cùng RPO 15 phút có thể tương ứng khoảng 150.000 sự kiện.

Vì vậy, cần kết hợp RPO với phân tích tác động nghiệp vụ để xác định mức mất dữ liệu thực tế có thể chấp nhận.

### 1.2. Recovery Time Objective (RTO)

**RTO** là khoảng thời gian mục tiêu để khôi phục dịch vụ sau khi xảy ra gián đoạn. RTO được đo từ mốc bắt đầu sự cố theo định nghĩa của tổ chức đến khi dịch vụ đạt trạng thái hoạt động được chấp nhận.

Ví dụ, RTO là 4 giờ nghĩa là tổ chức đặt mục tiêu đưa dịch vụ trở lại hoạt động trong vòng 4 giờ kể từ mốc bắt đầu được quy định. Việc chỉ khởi động được máy chủ chưa chắc đã hoàn thành RTO nếu người dùng vẫn không thể đăng nhập, dữ liệu chưa nhất quán hoặc các giao dịch quan trọng chưa xử lý được.

RTO cần xác định rõ trạng thái kết thúc:

- Máy chủ đã khởi động?
- Ứng dụng đã sẵn sàng nhận yêu cầu?
- Các chức năng nghiệp vụ quan trọng đã hoạt động?
- Dữ liệu đã được kiểm tra và đối soát?
- Người dùng hoặc bộ phận vận hành đã xác nhận dịch vụ?

Nếu không thống nhất tiêu chí hoàn thành, nhóm hạ tầng có thể báo phục hồi thành công trong khi bộ phận nghiệp vụ vẫn xem dịch vụ đang gián đoạn.

### 1.3. Phân biệt bằng một ví dụ

Một hệ thống bán hàng có các mục tiêu:

- RPO: 15 phút.
- RTO: 2 giờ.

Nếu sự cố xảy ra lúc 14:00:

- Điểm khôi phục dữ liệu cần gần 14:00 nhất có thể, và độ trễ dữ liệu so với lúc sự cố không được vượt quá 15 phút.
- Dịch vụ cần trở lại trạng thái nghiệp vụ chấp nhận được chậm nhất vào khoảng 16:00.

RPO cho biết có thể phải tái tạo hoặc chấp nhận mất những giao dịch trong khoảng thời gian nào. RTO cho biết nhóm vận hành có bao lâu để phát hiện sự cố, chọn phương án phục hồi, khôi phục dữ liệu, khởi động dịch vụ và xác minh hoạt động.

Hai mục tiêu độc lập về ý nghĩa. Một hệ thống có thể đạt RPO nhưng không đạt RTO, ví dụ dữ liệu được sao lưu gần như liên tục nhưng cần 8 giờ để phục hồi một cơ sở dữ liệu lớn. Ngược lại, hệ thống có thể chuyển sang máy dự phòng rất nhanh nhưng dữ liệu trên máy dự phòng đã chậm 2 giờ, khiến RTO đạt còn RPO không đạt.

## 2. Đọc RPO và RTO trên dòng thời gian

Giả sử một sự cố xảy ra tại thời điểm \(T_f\). Bản sao có thể phục hồi gần nhất được tạo tại \(T_b\). Khoảng cách giữa hai thời điểm là độ mất dữ liệu tiềm năng:

\[
\text{Data loss window} = T_f - T_b
\]

Nếu RPO mục tiêu là \(P\), điều kiện cơ bản là:

\[
T_f - T_b \leq P
\]

Thời gian từ lúc sự cố đến khi dịch vụ đạt trạng thái phục hồi được chấp nhận là thời gian phục hồi thực tế:

\[
\text{Actual recovery time} = T_r - T_f
\]

Trong đó \(T_r\) là thời điểm dịch vụ được xác nhận hoạt động theo tiêu chí đã thống nhất. Để đạt RTO mục tiêu \(R\):

\[
T_r - T_f \leq R
\]

Ví dụ minh họa:

~~~text
13:45             14:00                         15:35
  |                 |                             |
  v                 v                             v
Điểm backup gần    Sự cố xảy ra                 Dịch vụ được
nhất trước sự cố                                 xác nhận phục hồi
  |<--- 15 phút --->|<--------- 95 phút --------->|

RPO thực tế: 15 phút
RTO thực tế: 95 phút
~~~

Trong ví dụ này, nếu mục tiêu là RPO 15 phút và RTO 2 giờ thì cả hai đều đạt. Nếu điểm backup gần nhất là 13:30, RPO thực tế sẽ là 30 phút và mục tiêu RPO 15 phút không đạt, dù dịch vụ vẫn phục hồi sau 95 phút.

RPO và RTO thực tế cần được tính từ bằng chứng thời gian, chẳng hạn timestamp của điểm khôi phục, log hệ thống, thời điểm bắt đầu sự cố, thời điểm ứng dụng sẵn sàng và thời điểm nghiệp vụ xác nhận.

## 3. Chuyển yêu cầu nghiệp vụ thành mục tiêu phục hồi

Không phải mọi dữ liệu đều có cùng mức quan trọng. Một dịch vụ thanh toán, hệ thống quản lý đơn hàng, kho dữ liệu phân tích và kho lưu trữ tài liệu có thể cần RPO/RTO khác nhau.

Quy trình xác định mục tiêu thường bắt đầu bằng **Business Impact Analysis (BIA)**, tức phân tích tác động nghiệp vụ.

### 3.1. Xác định tác động khi dịch vụ gián đoạn

Với mỗi dịch vụ, cần tìm hiểu:

- Dịch vụ hỗ trợ quy trình nghiệp vụ nào?
- Bao nhiêu người dùng hoặc bộ phận phụ thuộc vào nó?
- Gián đoạn trong 15 phút, 1 giờ hay 1 ngày gây hậu quả gì?
- Dữ liệu nào có thể tái tạo, dữ liệu nào không thể tái tạo?
- Có yêu cầu pháp lý, hợp đồng hoặc kiểm toán về lưu giữ dữ liệu không?
- Các hệ thống nào cần hoạt động trước hoặc đồng thời để dịch vụ sử dụng được?

Tác động có thể gồm mất doanh thu, gián đoạn vận hành, vi phạm cam kết với khách hàng, mất dữ liệu giao dịch hoặc ảnh hưởng đến an toàn.

### 3.2. Phân loại mức độ ưu tiên

Một tổ chức có thể chia dịch vụ thành các nhóm. Ví dụ sau chỉ là khung tham khảo; mục tiêu thực tế phải được phê duyệt theo tác động nghiệp vụ và chi phí.

| Nhóm dịch vụ | Ví dụ | RPO tham khảo | RTO tham khảo |
|---|---|---:|---:|
| Tối quan trọng | Thanh toán, giao dịch cốt lõi | Vài giây đến vài phút | Vài phút đến 1 giờ |
| Quan trọng | Đơn hàng, quản lý kho | 5–30 phút | 1–4 giờ |
| Hỗ trợ | Báo cáo nội bộ, phân tích | Vài giờ | 8–24 giờ |
| Lưu trữ dài hạn | Tài liệu ít truy cập | 1 ngày hoặc theo chính sách | 1–vài ngày |

Một hệ thống có thể có nhiều lớp dữ liệu với mục tiêu khác nhau. Ví dụ, dữ liệu giao dịch cần RPO thấp, trong khi dữ liệu báo cáo có thể được tái tạo từ nguồn khác và chấp nhận RPO dài hơn.

### 3.3. Kiểm tra tính khả thi và chi phí

RPO càng thấp thường đòi hỏi ghi nhận thay đổi thường xuyên hơn, truyền dữ liệu liên tục hơn hoặc sử dụng replication. RTO càng thấp thường đòi hỏi hạ tầng dự phòng, tự động hóa, dung lượng sẵn sàng và quy trình chuyển đổi nhanh.

Chi phí không chỉ là dung lượng lưu trữ. Cần tính cả:

- Băng thông truyền bản sao.
- Hạ tầng dự phòng và vùng triển khai khác biệt.
- Phần mềm backup, replication và giám sát.
- Nhân lực trực vận hành và kiểm thử.
- Chi phí lưu giữ nhiều phiên bản.
- Chi phí kiểm tra, bảo vệ và quản lý khóa mã hóa.
- Thời gian ngừng dịch vụ trong các bài diễn tập.

Mục tiêu RPO/RTO cần được thống nhất giữa bộ phận nghiệp vụ, chủ sở hữu dịch vụ, đội hạ tầng, an toàn thông tin và quản lý chi phí. Một mục tiêu chỉ ghi trong tài liệu mà không có nguồn lực thực hiện sẽ không tạo ra khả năng phục hồi thực tế.

## 4. Backup, snapshot, replication và archive

Các khái niệm này đều liên quan đến việc giữ bản sao dữ liệu, nhưng phục vụ các mục đích khác nhau.

### 4.1. Backup

**Backup** là bản sao dữ liệu được tạo để có thể khôi phục sau khi dữ liệu gốc bị mất, hỏng hoặc không còn đáng tin cậy.

Một chiến lược backup thường có:

- Lịch tạo bản sao.
- Phạm vi dữ liệu được sao lưu.
- Điểm khôi phục và metadata đi kèm.
- Chính sách lưu giữ và xóa bản sao.
- Vị trí lưu trữ độc lập với hệ thống nguồn.
- Quy trình khôi phục và kiểm tra.

Backup hữu ích khi cần quay lại một điểm trong quá khứ, ví dụ trước khi người dùng xóa nhầm dữ liệu hoặc trước khi mã độc làm hỏng hệ thống.

### 4.2. Snapshot

**Snapshot** ghi nhận trạng thái của một volume, hệ thống tệp hoặc máy ảo tại một thời điểm. Snapshot có thể được tạo nhanh nhờ cơ chế copy-on-write hoặc redirect-on-write tùy nền tảng.

Snapshot hữu ích cho việc tạo điểm quay lại ngắn hạn, kiểm thử thay đổi hoặc hỗ trợ backup. Tuy nhiên, snapshot thường phụ thuộc vào cùng hệ thống lưu trữ hoặc cùng tài khoản quản trị với dữ liệu nguồn. Nếu toàn bộ mảng lưu trữ bị hỏng, snapshot nằm trên mảng đó cũng có thể mất.

Snapshot cũng có thể chỉ nhất quán ở mức crash-consistent: trạng thái tương tự như máy bị mất điện đột ngột. Với cơ sở dữ liệu hoặc ứng dụng nhiều thành phần, cần cơ chế quiesce, flush hoặc tích hợp ứng dụng để tạo application-consistent snapshot.

Vì vậy, snapshot không mặc nhiên thay thế một bản backup độc lập, có lưu giữ và được kiểm thử khôi phục.

### 4.3. Replication

**Replication** sao chép thay đổi từ hệ thống nguồn sang một hệ thống khác. Replication có thể đồng bộ hoặc bất đồng bộ.

- **Synchronous replication:** thao tác ghi có thể chỉ được xác nhận sau khi dữ liệu đã được ghi ở phía đích theo hợp đồng của hệ thống. Cách này giảm độ trễ mất dữ liệu khi chuyển đổi, nhưng có thể làm tăng độ trễ ghi và phụ thuộc vào kết nối.
- **Asynchronous replication:** hệ thống nguồn xác nhận ghi trước khi bản sao ở đích nhận đủ thay đổi. Cách này thường giảm ảnh hưởng đến độ trễ ghi, nhưng có thể có khoảng trễ replication và mất một phần thay đổi gần nhất khi sự cố xảy ra.

Replication hỗ trợ tính sẵn sàng và chuyển đổi sang hệ thống dự phòng. Nhưng nếu người dùng xóa nhầm một bảng hoặc mã độc mã hóa dữ liệu, thay đổi đó có thể được replication sang bản sao gần như ngay lập tức.

Do đó, replication không thay thế backup có lịch sử phiên bản và khả năng quay về thời điểm trước khi dữ liệu bị hỏng.

### 4.4. Archive

**Archive** lưu giữ dữ liệu trong thời gian dài, thường nhằm đáp ứng yêu cầu pháp lý, kiểm toán, lịch sử hoặc giảm chi phí lưu trữ. Archive có thể dùng lớp lưu trữ có chi phí thấp nhưng thời gian truy xuất dài hơn.

Archive không nhất thiết được thiết kế để khôi phục toàn bộ dịch vụ trong thời gian ngắn. Cần phân biệt mục tiêu lưu giữ dài hạn với mục tiêu phục hồi hoạt động.

### 4.5. So sánh nhanh

| Cơ chế | Mục đích chính | Điểm mạnh | Giới hạn cần lưu ý |
|---|---|---|---|
| Backup | Khôi phục dữ liệu từ điểm đã lưu | Có thể lưu nhiều phiên bản, tách khỏi hệ thống nguồn | Cần thời gian restore và kiểm thử |
| Snapshot | Ghi nhận trạng thái tại thời điểm | Tạo nhanh, thuận tiện quay lui | Có thể phụ thuộc cùng storage; cần xét tính nhất quán |
| Replication | Duy trì bản sao gần thời gian thực | Hỗ trợ failover, giảm gián đoạn | Có thể sao chép cả xóa nhầm và dữ liệu hỏng |
| Archive | Lưu giữ lâu dài | Phù hợp dữ liệu ít truy cập và tuân thủ | Thời gian truy xuất có thể dài, không tối ưu cho RTO thấp |

Một kiến trúc tin cậy có thể sử dụng nhiều cơ chế cùng lúc: replication cho tính sẵn sàng, backup để phục hồi về điểm trước sự cố, archive để lưu giữ dài hạn.

## 5. Các kiểu backup và ảnh hưởng đến phục hồi

### 5.1. Full backup

Full backup sao chép toàn bộ phạm vi dữ liệu được chọn tại thời điểm backup.

Ưu điểm:

- Quy trình restore tương đối đơn giản.
- Một bản full chứa toàn bộ dữ liệu trong phạm vi đã sao lưu.
- Dễ dùng làm mốc cho các chuỗi backup khác.

Hạn chế:

- Tốn thời gian tạo và dung lượng lưu trữ.
- Có thể tạo tải lớn lên hệ thống nguồn và mạng.

### 5.2. Incremental backup

Incremental backup chỉ lưu thay đổi kể từ lần backup gần nhất, có thể là full hoặc incremental tùy công cụ.

Ưu điểm:

- Mỗi lần chạy thường nhỏ và nhanh hơn full.
- Giảm lượng dữ liệu truyền và lưu cho mỗi lần backup.

Hạn chế:

- Restore có thể cần bản full cùng toàn bộ các incremental liên quan.
- Nếu một phần trong chuỗi bị thiếu hoặc hỏng, việc phục hồi có thể thất bại hoặc phải quay về điểm cũ hơn.
- Cần quản lý metadata và thứ tự chuỗi cẩn thận.

### 5.3. Differential backup

Differential backup lưu thay đổi kể từ lần full backup gần nhất.

Ưu điểm:

- Restore thường cần bản full và bản differential gần nhất.
- Ít phụ thuộc vào chuỗi nhiều bản incremental.

Hạn chế:

- Kích thước differential thường tăng dần cho đến lần full tiếp theo.
- Dung lượng và thời gian backup có thể lớn hơn incremental khi gần cuối chu kỳ.

### 5.4. Ví dụ chuỗi backup

Giả sử hệ thống chạy full vào Chủ nhật và tạo incremental mỗi ngày:

~~~text
Chủ nhật: Full
Thứ hai:  Incremental 1
Thứ ba:   Incremental 2
Thứ tư:   Incremental 3
Thứ năm:  Incremental 4

Muốn phục hồi về cuối Thứ tư:
Full Chủ nhật + Incremental 1 + Incremental 2 + Incremental 3
~~~

Nếu dùng differential:

~~~text
Chủ nhật: Full
Thứ hai:  Differential (từ Chủ nhật)
Thứ ba:   Differential (từ Chủ nhật)
Thứ tư:   Differential (từ Chủ nhật)

Muốn phục hồi về cuối Thứ tư:
Full Chủ nhật + Differential Thứ tư
~~~

Đây là mô hình khái quát. Công cụ backup có thể dùng cơ chế deduplication, synthetic full, forever-incremental hoặc cách lưu trữ khác. Cần đọc đúng hợp đồng của sản phẩm và kiểm tra chuỗi restore thực tế.

## 6. Thiết kế chiến lược backup để đáp ứng RPO

Tần suất backup ảnh hưởng đến điểm khôi phục gần nhất, nhưng chỉ đặt lịch chạy không bảo đảm RPO. Cần tính đến thời gian backup, thời điểm chụp nhất quán, lỗi job, độ trễ truyền và khả năng truy cập bản sao.

### 6.1. Backup theo lịch

Nếu một hệ thống tạo điểm backup nhất quán mỗi 15 phút, trong điều kiện mọi lần chạy đều thành công và điểm dữ liệu được ghi nhận đúng, khoảng cách đến điểm backup gần nhất trước sự cố thường không vượt quá khoảng 15 phút.

Tuy nhiên, nếu job thất bại, bị trì hoãn hoặc chỉ hoàn tất sau khi dữ liệu đã thay đổi, RPO thực tế có thể lớn hơn. Hệ thống cần theo dõi tuổi của điểm khôi phục gần nhất, không chỉ theo dõi trạng thái job gần nhất.

### 6.2. Continuous Data Protection và transaction log

Với RPO rất thấp, hệ thống có thể ghi nhận thay đổi thường xuyên hơn bằng:

- Transaction log backup.
- Write-ahead log (WAL) shipping.
- Change data capture (CDC).
- Continuous Data Protection (CDP).
- Replication đồng bộ hoặc bất đồng bộ.

Một số cơ sở dữ liệu hỗ trợ point-in-time recovery bằng cách khôi phục bản full hoặc base backup rồi phát lại log đến một thời điểm cụ thể. Cách này cho phép chọn điểm khôi phục chi tiết hơn chu kỳ full backup.

Cần lưu ý log phải liên tục, đúng thứ tự và có thể truy cập. Nếu thiếu một đoạn log cần thiết, điểm khôi phục mong muốn có thể không còn khả dụng.

### 6.3. Theo dõi độ trễ và tuổi của bản sao

Các chỉ số hữu ích gồm:

- Thời điểm backup gần nhất hoàn tất thành công.
- Tuổi của điểm khôi phục gần nhất.
- Khoảng thời gian giữa các điểm backup.
- Độ trễ replication.
- Tỷ lệ job thành công và thất bại.
- Dung lượng và tốc độ tăng dữ liệu backup.
- Thời gian lưu giữ còn lại.
- Trạng thái kiểm tra tính toàn vẹn của bản sao.

Ví dụ, dashboard có thể hiển thị RPO mục tiêu 15 phút và tuổi điểm khôi phục hiện tại 42 phút. Dù job gần nhất có trạng thái thành công, hệ thống vẫn đang vi phạm mục tiêu RPO vì điểm dữ liệu đã cũ hơn 15 phút.

### 6.4. RPO bằng 0 có ý nghĩa gì?

RPO bằng 0 thường được hiểu là không chấp nhận mất dữ liệu đã được xác nhận ghi theo hợp đồng của hệ thống. Điều này đòi hỏi định nghĩa chính xác giao dịch nào đã được xác nhận, bản sao nào phải ghi bền vững và loại sự cố nào nằm trong phạm vi cam kết.

RPO bằng 0 không thể được tuyên bố chỉ vì có replication. Cần xem xét:

- Replication đồng bộ hay bất đồng bộ.
- Dữ liệu đã được xác nhận ở những miền lỗi nào.
- Hành vi khi mất kết nối hoặc mất cả hai site.
- Tính nhất quán giao dịch giữa các thành phần.
- Phạm vi sự cố: lỗi một máy, một rack, một site hay lỗi logic.

Ngay cả khi không mất giao dịch đã xác nhận trong một tình huống, tổ chức vẫn cần backup phiên bản để khôi phục sau xóa nhầm, hỏng logic hoặc tấn công mã độc.

## 7. Thiết kế chiến lược phục hồi để đáp ứng RTO

RTO không chỉ là thời gian chép dữ liệu. Nó bao gồm toàn bộ các bước từ phát hiện sự cố đến xác nhận dịch vụ hoạt động.

### 7.1. Các thành phần của thời gian phục hồi

Một mô hình phân rã đơn giản:

\[
T_{\text{recovery}} =
T_{\text{detect}} +
T_{\text{decide}} +
T_{\text{provision}} +
T_{\text{restore}} +
T_{\text{validate}} +
T_{\text{resume}}
\]

Trong đó:

- \(T_{\text{detect}}\): phát hiện và xác nhận sự cố.
- \(T_{\text{decide}}\): đánh giá phạm vi, chọn phương án và phê duyệt chuyển đổi.
- \(T_{\text{provision}}\): chuẩn bị máy chủ, mạng, quyền truy cập và storage.
- \(T_{\text{restore}}\): phục hồi dữ liệu hoặc khởi động bản dự phòng.
- \(T_{\text{validate}}\): kiểm tra tính toàn vẹn, tính nhất quán và chức năng.
- \(T_{\text{resume}}\): mở lại dịch vụ, điều phối người dùng và xử lý phần công việc tồn đọng.

Thành phần nào cũng có thể trở thành nút thắt. Nếu restore dữ liệu chỉ mất 20 phút nhưng mất 90 phút để cấp lại quyền truy cập và cấu hình mạng, tối ưu tốc độ đọc backup sẽ không giải quyết được RTO.

### 7.2. Ước lượng thời gian restore

Một ước lượng ban đầu cho thời gian sao chép dữ liệu:

\[
T_{\text{copy}} \approx \frac{D}{B_{\text{effective}}}
\]

Trong đó:

- \(D\): lượng dữ liệu cần phục hồi.
- \(B_{\text{effective}}\): thông lượng thực tế có thể duy trì trong quá trình restore.

Ví dụ, cần khôi phục 2 TB dữ liệu và thông lượng thực tế đạt 200 MB/s:

\[
T_{\text{copy}} \approx
\frac{2{,}000{,}000\ \text{MB}}{200\ \text{MB/s}}
= 10{,}000\ \text{s}
\approx 2.78\ \text{giờ}
\]

Đây chỉ là thời gian truyền dữ liệu lý tưởng theo thông lượng giả định. Thời gian thực tế còn có thể gồm giải nén, giải mã, tái tạo chỉ mục, phát lại transaction log, khởi động ứng dụng và kiểm tra nghiệp vụ. Nếu mạng hoặc storage chia sẻ băng thông với các tác vụ khác, thông lượng hiệu dụng cũng có thể giảm.

Do đó, phải đo thời gian restore bằng dữ liệu và hạ tầng gần với môi trường thật. Không nên dùng tốc độ danh nghĩa của mạng hoặc ổ đĩa làm bằng chứng duy nhất.

### 7.3. Các mô hình dự phòng

Một số chiến lược thường gặp:

| Chiến lược | Trạng thái môi trường dự phòng | Thời gian phục hồi tương đối | Chi phí tương đối |
|---|---|---|---|
| Backup và restore | Chưa chạy dịch vụ, cần dựng lại | Dài hơn | Thấp đến vừa |
| Cold standby | Có tài nguyên nhưng phần lớn chưa khởi động | Vài giờ hoặc lâu hơn tùy quy mô | Thấp đến vừa |
| Warm standby | Hệ thống đã chuẩn bị và dữ liệu được cập nhật định kỳ | Vài phút đến vài giờ | Vừa đến cao |
| Hot standby / active-passive | Bản dự phòng gần sẵn sàng, có dữ liệu cập nhật thường xuyên | Ngắn | Cao |
| Active-active | Nhiều site cùng phục vụ | Có thể chuyển tải nhanh | Rất cao và phức tạp |

Các nhãn trên chỉ mô tả mức sẵn sàng tương đối; thời gian thực tế phụ thuộc thiết kế, dữ liệu, quy trình và kiểm thử. Active-active cũng không loại bỏ nhu cầu backup, bởi lỗi logic hoặc dữ liệu bị xóa có thể lan tới mọi site đang hoạt động.

## 8. Kiến trúc backup có khả năng chống sự cố

Một bản backup chỉ hữu ích nếu còn tồn tại, có thể truy cập, giải mã được và khôi phục đúng.

### 8.1. Quy tắc 3-2-1

Một nguyên tắc phổ biến là:

- Có ít nhất **3 bản dữ liệu**: bản chính và hai bản sao.
- Lưu trên ít nhất **2 loại phương tiện hoặc miền lưu trữ khác nhau**.
- Có ít nhất **1 bản ở ngoài site hoặc miền lỗi chính**.

Một biến thể tăng cường thường được gọi là 3-2-1-1-0:

- Có thêm ít nhất một bản offline hoặc immutable.
- Mục tiêu không có lỗi backup chưa được phát hiện; cần xác minh bằng kiểm tra và restore test.

Các con số này là nguyên tắc thiết kế, không tự động bảo đảm an toàn. Ba bản sao trong cùng một tài khoản quản trị hoặc cùng một vùng lỗi vẫn có thể bị xóa đồng thời.

### 8.2. Bản sao bất biến và ngoại tuyến

**Immutable backup** là bản sao có chính sách ngăn sửa đổi hoặc xóa trong một khoảng thời gian được cấu hình. Cơ chế này giúp hạn chế việc kẻ tấn công hoặc tài khoản bị chiếm quyền xóa các điểm khôi phục.

**Offline backup** được tách khỏi mạng hoặc chỉ kết nối trong thời gian cần thiết. Bản sao offline có thể giảm nguy cơ bị mã độc truy cập đồng thời với hệ thống chính.

Cần quản lý chặt quyền thay đổi chính sách retention, quyền xóa, tài khoản quản trị và quy trình khôi phục quyền truy cập. Nếu một quản trị viên duy nhất có thể vô hiệu hóa mọi bản sao, tính bất biến trên giấy có thể không đủ.

### 8.3. Mã hóa và quản lý khóa

Backup có thể chứa thông tin nhạy cảm nên cần mã hóa khi truyền và khi lưu. Tuy nhiên, nếu khóa mã hóa bị mất, bản sao có thể không thể khôi phục.

Kế hoạch phục hồi cần quy định:

- Khóa được lưu ở đâu và ai có quyền truy cập.
- Cách khôi phục khóa khi hệ thống quản lý khóa chính gặp sự cố.
- Cách luân chuyển và thu hồi khóa.
- Có bản sao bảo vệ cho metadata và cấu hình cần thiết hay không.
- Quy trình kiểm tra giải mã trong bài diễn tập.

Không nên lưu khóa duy nhất trong cùng hệ thống có thể bị mất cùng dữ liệu backup.

### 8.4. Tách miền quản trị và miền lỗi

Một bản sao đặt ở vùng lưu trữ khác nhưng dùng cùng thông tin đăng nhập, cùng quyền xóa hoặc cùng mặt phẳng quản trị có thể vẫn chịu chung rủi ro.

Cần cân nhắc tách biệt:

- Tài khoản hoặc vai trò quản trị backup.
- Miền mạng và quyền truy cập.
- Tài khoản quản lý storage.
- Site, vùng địa lý hoặc nhà cung cấp.
- Quy trình phê duyệt xóa và thay đổi retention.

Tách biệt này giúp giảm khả năng một sự cố hoặc một tài khoản bị chiếm quyền làm mất cả dữ liệu chính lẫn bản sao.

## 9. Quy trình khôi phục từ backup

Một quy trình restore có thể được tổ chức thành các bước sau.

### Bước 1: Phân loại sự cố và xác định phạm vi

Xác định thành phần bị ảnh hưởng, thời điểm bắt đầu, phạm vi dữ liệu và nguy cơ tiếp tục ghi dữ liệu hỏng. Với sự cố bảo mật, cần cô lập hệ thống bị xâm nhập trước khi đưa bản sao trở lại môi trường.

### Bước 2: Chọn điểm khôi phục

Chọn bản backup hoặc điểm PITR phù hợp với RPO và trạng thái dữ liệu. Điểm gần nhất chưa chắc là điểm tốt nhất nếu nó đã chứa dữ liệu bị hỏng hoặc bị mã hóa.

Với sự cố logic, cần tìm điểm trước khi dữ liệu bị thay đổi sai. Điều này có thể khiến điểm khôi phục cũ hơn RPO thông thường; khi đó tổ chức phải đánh giá tác động, khả năng tái tạo giao dịch và quyết định theo quy trình xử lý sự cố.

### Bước 3: Chuẩn bị môi trường sạch

Chuẩn bị máy chủ, storage, mạng, hệ điều hành, runtime, cấu hình và quyền truy cập. Nếu nghi ngờ hệ thống nguồn bị xâm nhập, không nên phục hồi vào một môi trường vẫn còn nguy cơ bị kiểm soát.

### Bước 4: Khôi phục dữ liệu và log

Khôi phục bản full hoặc base backup, sau đó áp dụng differential/incremental hoặc transaction log theo đúng thứ tự và quy tắc của công cụ. Kiểm tra metadata, checksum và trạng thái job.

### Bước 5: Kiểm tra tính nhất quán

Kiểm tra cấu trúc dữ liệu, chỉ mục, quan hệ tham chiếu, log và các ràng buộc ứng dụng. Với cơ sở dữ liệu, dùng công cụ kiểm tra nhất quán do hệ quản trị cung cấp. Một bản backup đọc được ở cấp tệp vẫn có thể chứa database chưa nhất quán ở cấp ứng dụng.

### Bước 6: Khởi động dịch vụ theo thứ tự phụ thuộc

Một dịch vụ có thể phụ thuộc vào DNS, danh tính, chứng thư, khóa, cơ sở dữ liệu, hàng đợi, dịch vụ mạng và hệ thống bên ngoài. Cần khôi phục các thành phần nền tảng theo thứ tự để tránh ứng dụng khởi động nhưng không thể phục vụ người dùng.

### Bước 7: Xác minh nghiệp vụ

Thực hiện kiểm tra sức khỏe, đăng nhập, truy vấn dữ liệu, tạo giao dịch thử, đọc lại dữ liệu và đối soát các số liệu quan trọng. Người phụ trách nghiệp vụ xác nhận rằng dịch vụ đã đạt tiêu chí sử dụng.

### Bước 8: Ghi nhận và theo dõi sau phục hồi

Ghi lại điểm khôi phục, lượng dữ liệu bị mất hoặc cần tái tạo, thời gian từng bước, lỗi phát sinh và thời điểm dịch vụ được xác nhận. Theo dõi hệ thống sau khi mở lại để phát hiện lỗi trễ hoặc backlog.

## 10. Kiểm chứng khả năng phục hồi từ bản sao lưu

Một job backup thành công chỉ chứng minh công cụ đã hoàn tất thao tác theo trạng thái mà nó báo cáo. Nó không chứng minh bản sao có thể khôi phục toàn bộ dịch vụ.

**Restore test** là việc thực sự lấy dữ liệu từ bản backup và khôi phục vào một môi trường kiểm thử hoặc môi trường được kiểm soát để xác minh kết quả.

### 10.1. Các cấp độ kiểm thử

| Cấp độ | Nội dung | Điều được xác minh |
|---|---|---|
| Kiểm tra job | Xem trạng thái, log và metadata | Job có chạy và hoàn tất theo công cụ hay không |
| Kiểm tra tính toàn vẹn | Đọc, kiểm tra hash/checksum hoặc xác minh định dạng | Bản sao có dấu hiệu hỏng ở mức lưu trữ hay không |
| Restore mẫu | Khôi phục một số tệp, bảng hoặc đối tượng | Có thể đọc và khôi phục đối tượng đã chọn |
| Restore toàn bộ thành phần | Khôi phục một cơ sở dữ liệu hoặc máy chủ trong môi trường riêng | Chuỗi backup và cấu hình có đủ để dựng lại thành phần |
| Diễn tập phục hồi dịch vụ | Khôi phục các phụ thuộc và chạy kiểm tra nghiệp vụ | Quy trình có đạt RPO/RTO mục tiêu hay không |
| Diễn tập thảm họa | Mô phỏng mất site hoặc miền lỗi lớn | Con người, quy trình và hạ tầng có thể phục hồi trong tình huống rộng hay không |

Không phải mọi bài kiểm tra đều cần chạy toàn bộ môi trường sản xuất. Có thể dùng môi trường cô lập, dữ liệu đã được xử lý phù hợp và tài khoản kiểm thử, miễn là mô phỏng được các phụ thuộc và giới hạn thực tế cần xác minh.

### 10.2. Kiểm tra tính toàn vẹn chưa đủ

Checksum hoặc hash có thể phát hiện thay đổi ngoài dự kiến trong bản sao. Nhưng nếu dữ liệu đã sai trước khi được backup, hash vẫn có thể hợp lệ vì nó chỉ xác nhận rằng bản sao khớp với giá trị hash đã ghi nhận.

Tương tự, khôi phục được tệp không có nghĩa ứng dụng sử dụng được tệp đó. Cần kiểm tra ở nhiều lớp:

- **Lớp lưu trữ:** dữ liệu có đọc được, đủ block và đúng hash không?
- **Lớp định dạng:** tệp, snapshot hoặc archive có cấu trúc hợp lệ không?
- **Lớp ứng dụng:** cơ sở dữ liệu có mở được, log có phát lại được và chỉ mục có hợp lệ không?
- **Lớp nghiệp vụ:** giao dịch, quan hệ và số liệu có đúng theo yêu cầu không?
- **Lớp dịch vụ:** người dùng có thể thực hiện chức năng quan trọng không?

### 10.3. Kiểm tra điểm khôi phục và RPO

Trong một bài restore test, ghi lại:

- Thời điểm dữ liệu nguồn được chụp hoặc ghi nhận.
- Thời điểm giả lập sự cố.
- Điểm khôi phục được chọn.
- Khoảng cách giữa điểm khôi phục và thời điểm sự cố.
- Số lượng hoặc loại giao dịch cần tái tạo.
- Kết quả đối soát dữ liệu sau restore.

RPO thực tế được tính từ chênh lệch giữa thời điểm sự cố và điểm dữ liệu khôi phục gần nhất có thể sử dụng. Nếu bản sao gần nhất bị lỗi, không nhất quán hoặc không giải mã được, nó không phải điểm khôi phục hợp lệ; cần xét điểm tốt gần nhất tiếp theo.

### 10.4. Kiểm tra RTO

Ghi lại thời gian bắt đầu và kết thúc của từng bước. RTO chỉ kết thúc khi dịch vụ đạt tiêu chí hoạt động đã thống nhất, không phải khi lệnh restore trả về thành công.

Một bảng kết quả có thể gồm:

| Giai đoạn | Thời điểm bắt đầu | Thời điểm kết thúc | Thời lượng |
|---|---|---|---:|
| Phát hiện và xác nhận | 09:00 | 09:10 | 10 phút |
| Quyết định phương án | 09:10 | 09:20 | 10 phút |
| Chuẩn bị môi trường | 09:20 | 09:40 | 20 phút |
| Restore dữ liệu | 09:40 | 10:25 | 45 phút |
| Kiểm tra ứng dụng | 10:25 | 10:45 | 20 phút |
| Xác nhận nghiệp vụ | 10:45 | 11:00 | 15 phút |
| **Tổng** | **09:00** | **11:00** | **120 phút** |

Nếu RTO mục tiêu là 2 giờ, ví dụ này vừa đạt mục tiêu. Tuy nhiên, không có nhiều dư địa cho biến động hoặc sự cố phụ. Một bài kiểm thử lặp lại có thể cho thời gian khác, vì vậy nên đo nhiều lần và xác định mức dự phòng hợp lý.

### 10.5. Tần suất kiểm thử

Tần suất phụ thuộc mức độ quan trọng và tốc độ thay đổi hệ thống. Một chính sách có thể quy định:

- Kiểm tra tự động mỗi lần tạo backup.
- Restore mẫu định kỳ để xác minh khả năng đọc.
- Restore toàn bộ thành phần theo lịch hàng tháng hoặc hàng quý.
- Diễn tập phục hồi dịch vụ hoặc thảm họa theo chu kỳ được phê duyệt.
- Kiểm thử lại sau thay đổi lớn về hệ quản trị, cấu hình, khóa, mạng hoặc nhà cung cấp.

Kiểm thử cũng cần được thực hiện sau khi thay đổi quy trình backup, chuyển vùng lưu trữ, thay đổi định dạng hoặc thay đổi cơ chế mã hóa.

## 11. Đo lường, báo cáo và cải tiến

Một chương trình backup tốt cần có chỉ số vận hành để phát hiện vấn đề trước khi xảy ra sự cố.

### 11.1. Các chỉ số nên theo dõi

- **Backup success rate:** tỷ lệ job backup hoàn tất thành công.
- **Backup age:** tuổi của điểm khôi phục gần nhất có thể sử dụng.
- **Replication lag:** độ trễ giữa dữ liệu nguồn và bản sao.
- **Restore success rate:** tỷ lệ bài restore hoàn tất và đạt tiêu chí.
- **Measured RPO:** độ mất dữ liệu tiềm năng đo được trong bài kiểm thử hoặc sự cố.
- **Measured RTO:** thời gian đưa dịch vụ về trạng thái chấp nhận được.
- **Restore throughput:** thông lượng khôi phục thực tế.
- **Retention coverage:** mức đáp ứng chính sách lưu giữ.
- **Immutable/offline coverage:** tỷ lệ dữ liệu quan trọng có bản sao được bảo vệ khỏi sửa hoặc xóa.
- **Key recovery readiness:** khả năng truy cập khóa cần thiết để giải mã bản backup.

Không nên chỉ báo cáo tỷ lệ job thành công. Một hệ thống có 99,9% job thành công nhưng không có bài restore thành công vẫn chưa chứng minh được khả năng phục hồi.

### 11.2. Phân biệt chỉ số mục tiêu và kết quả thực tế

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| RPO objective | Mức mất dữ liệu tối đa chấp nhận | 15 phút |
| Measured RPO | Độ mất dữ liệu đo được | 8 phút |
| RTO objective | Thời gian phục hồi tối đa chấp nhận | 2 giờ |
| Measured RTO | Thời gian phục hồi đo được | 1 giờ 35 phút |

Nếu kết quả thực tế vượt mục tiêu, cần ghi nhận là không đạt và xác định nguyên nhân. Không nên thay đổi định nghĩa RPO/RTO sau sự cố chỉ để làm cho báo cáo trông đạt yêu cầu.

### 11.3. Phân tích nguyên nhân khi kiểm thử thất bại

Một bài restore test có thể thất bại vì:

- Thiếu một bản incremental hoặc log trong chuỗi.
- Bản backup bị hỏng hoặc metadata không khớp.
- Không đủ dung lượng đích.
- Băng thông hoặc thông lượng storage thấp hơn giả định.
- Thiếu phiên bản phần mềm hoặc cấu hình tương thích.
- Khóa mã hóa không truy cập được.
- Chứng thư, DNS, tài khoản hoặc quyền truy cập đã hết hạn.
- Các phụ thuộc ngoài hệ thống chưa sẵn sàng.
- Tài liệu runbook không rõ hoặc người thực hiện chưa được đào tạo.
- Dữ liệu phục hồi được nhưng không qua kiểm tra nghiệp vụ.

Mỗi lỗi cần có người chịu trách nhiệm, hành động khắc phục, thời hạn và bài kiểm thử xác nhận lại.

## 12. Tình huống thực tế: phục hồi cơ sở dữ liệu đơn hàng

Một hệ thống thương mại điện tử có cơ sở dữ liệu đơn hàng 2 TB. Bộ phận nghiệp vụ đặt:

- RPO tối đa 15 phút.
- RTO tối đa 2 giờ.

Thiết kế ban đầu:

- Full backup hằng ngày.
- Transaction log backup mỗi 5 phút.
- Bản sao backup được chuyển sang vùng lưu trữ độc lập.
- Có một bản immutable với thời gian lưu giữ theo chính sách.
- Bài restore toàn bộ cơ sở dữ liệu được thực hiện định kỳ trong môi trường cô lập.

Khi sự cố giả lập xảy ra lúc 14:00, nhóm phục hồi chọn điểm dữ liệu hợp lệ gần nhất lúc 13:55. Độ mất dữ liệu tiềm năng là 5 phút, nhỏ hơn RPO 15 phút.

Nhóm vận hành cần 20 phút phát hiện và xác nhận sự cố, 10 phút chọn điểm khôi phục và chuẩn bị, 55 phút restore dữ liệu và log, 20 phút kiểm tra cơ sở dữ liệu và ứng dụng, 10 phút xác nhận nghiệp vụ. Tổng thời gian là 115 phút, nhỏ hơn RTO 2 giờ.

Bài kiểm thử đạt cả hai mục tiêu, nhưng kết quả còn rất sát giới hạn RTO. Nhóm vận hành nên tiếp tục giảm thời gian ở các bước chuẩn bị và restore, đồng thời lặp lại kiểm thử khi tải dữ liệu tăng. Nếu cơ sở dữ liệu tăng lên 3 TB mà thông lượng restore không đổi, thời gian phục hồi có thể vượt mục tiêu.

Tình huống này cũng cho thấy chỉ có log backup mỗi 5 phút không bảo đảm RPO nếu log không được chuyển thành công, bị thiếu hoặc không thể phát lại. Cần giám sát độ trễ, kiểm tra chuỗi log và thực hiện restore test.

## 13. Những sai lầm cần tránh

- **Đồng nhất RPO với lịch backup:** lịch chỉ là một cơ chế; cần xác minh điểm khôi phục thực tế.
- **Đồng nhất RTO với thời gian restore dữ liệu:** RTO bao gồm phát hiện, quyết định, chuẩn bị, kiểm tra và mở lại dịch vụ.
- **Xem replication là backup:** replication có thể sao chép cả lỗi logic và hành động phá hoại.
- **Coi snapshot là bản sao độc lập:** snapshot có thể cùng miền lỗi với dữ liệu nguồn.
- **Chỉ kiểm tra trạng thái job:** cần khôi phục thật và xác minh ở cấp ứng dụng, nghiệp vụ.
- **Bỏ qua khóa và cấu hình:** có dữ liệu nhưng không có khóa, quyền hoặc metadata thì vẫn không thể phục hồi.
- **Không kiểm tra phụ thuộc:** dịch vụ có thể cần DNS, danh tính, chứng thư, mạng và hệ thống khác.
- **Không diễn tập:** runbook chưa được thực hiện có thể chứa bước thiếu, lỗi thời hoặc không khả thi.
- **Không tính tốc độ tăng dữ liệu:** quy trình từng đạt RTO có thể thất bại khi dữ liệu lớn hơn.
- **Không bảo vệ bản backup:** tài khoản hoặc mã độc có thể xóa cả dữ liệu chính lẫn bản sao.

## 14. Tự kiểm tra kiến thức

1. Một hệ thống có RPO 30 phút và RTO 3 giờ. Hai chỉ số này giới hạn điều gì?
2. Sự cố xảy ra lúc 10:00, điểm khôi phục hợp lệ gần nhất là 09:42. RPO thực tế là bao nhiêu?
3. Dịch vụ bắt đầu gián đoạn lúc 10:00 và chỉ được bộ phận nghiệp vụ xác nhận hoạt động lúc 12:20. RTO thực tế là bao nhiêu?
4. Vì sao replication không thay thế backup có lịch sử phiên bản?
5. Restore từ full backup và incremental backup cần lưu ý điều gì về chuỗi dữ liệu?
6. Vì sao kiểm tra checksum của bản backup chưa chứng minh ứng dụng có thể hoạt động?
7. Một job backup thành công nhưng điểm khôi phục gần nhất đã cũ 50 phút, trong khi RPO mục tiêu là 15 phút. Hệ thống có đạt RPO không?
8. Vì sao cần đưa DNS, khóa mã hóa, tài khoản và chứng thư vào kế hoạch phục hồi?
9. Một lần restore mất 45 phút nhưng phải chờ cấp quyền truy cập 90 phút. Nếu chỉ tối ưu tốc độ restore, RTO có chắc chắn đạt không?
10. Một hệ thống đạt RPO và RTO trong bài kiểm thử. Điều đó có chứng minh hệ thống sẽ luôn đạt trong mọi sự cố không?

**Gợi ý trả lời:**

1. RPO giới hạn khoảng dữ liệu có thể mất; RTO giới hạn thời gian phục hồi dịch vụ.
2. 18 phút.
3. 2 giờ 20 phút.
4. Replication có thể truyền cả xóa nhầm, dữ liệu hỏng hoặc mã hóa do mã độc sang bản sao.
5. Cần có bản full và đầy đủ các incremental liên quan theo đúng thứ tự; thiếu một phần có thể khiến chuỗi không phục hồi được.
6. Checksum chỉ kiểm tra tính toàn vẹn theo giá trị đã ghi nhận; nó không chứng minh cấu trúc dữ liệu hoặc logic ứng dụng hợp lệ.
7. Không. Tuổi điểm khôi phục 50 phút vượt mục tiêu 15 phút.
8. Vì các thành phần đó là phụ thuộc để giải mã, xác thực, định tuyến và khởi động dịch vụ.
9. Không. Thời gian chờ cấp quyền cũng nằm trong tổng thời gian phục hồi.
10. Không. Bài kiểm thử chứng minh khả năng trong phạm vi và điều kiện đã thử; cần lặp lại, kiểm tra các miền lỗi khác và cập nhật khi hệ thống thay đổi.

## 15. Kết luận

RPO và RTO biến yêu cầu phục hồi thành hai mục tiêu có thể đo lường: mức mất dữ liệu có thể chấp nhận và thời gian đưa dịch vụ trở lại hoạt động. Để đạt các mục tiêu đó, hệ thống cần chiến lược backup phù hợp, bản sao được bảo vệ độc lập, quy trình restore rõ ràng và kiểm thử định kỳ.

Khả năng phục hồi chỉ được chứng minh khi dữ liệu thực sự được khôi phục, ứng dụng hoạt động, nghiệp vụ xác nhận kết quả và thời gian thực tế đáp ứng mục tiêu đã cam kết. Backup tạo ra điểm khôi phục; restore test chứng minh điểm khôi phục đó có thể sử dụng.


