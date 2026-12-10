# Giới hạn thời gian phục hồi và mức mất dữ liệu được chấp nhận

Khi một dịch vụ gặp sự cố nghiêm trọng, hai câu hỏi cần được trả lời trước khi thiết kế phương án khôi phục là: **dịch vụ có thể ngừng trong bao lâu** và **dữ liệu có thể mất tối đa đến mức nào**. Hai giới hạn này được mô tả bằng RTO và RPO. Chúng là yêu cầu nghiệp vụ có thể kiểm thử, đồng thời là cơ sở để lựa chọn kiến trúc dự phòng, chiến lược sao lưu, cơ chế nhân bản dữ liệu và quy trình vận hành khi có sự cố.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khôi phục sau sự cố. Nội dung giúp xác định RTO/RPO phù hợp, phân rã chúng thành yêu cầu kỹ thuật, đánh giá rủi ro khi phụ thuộc không phục hồi kịp và thu thập bằng chứng cho thấy mục tiêu đã đạt.

## 1. RTO và RPO trả lời hai câu hỏi khác nhau

### RTO — Recovery Time Objective

**RTO (Recovery Time Objective)** là khoảng thời gian gián đoạn tối đa mà tổ chức chấp nhận trước khi dịch vụ hoặc quy trình nghiệp vụ phải được khôi phục đến mức phục vụ đã thống nhất.

RTO trả lời câu hỏi: *Từ khi sự cố bắt đầu, chúng ta có tối đa bao nhiêu thời gian để đưa dịch vụ trở lại mức sử dụng được?*

Ví dụ, RTO của chức năng tiếp nhận đơn hàng là 60 phút. Khi sự cố xảy ra, nhóm phải khôi phục chức năng này trong vòng 60 phút, tính theo mốc bắt đầu sự cố và tiêu chí phục hồi được quy định trước. Việc máy chủ đã khởi động hoặc health check trả xanh chưa đủ chứng minh chức năng nghiệp vụ đã phục hồi.

### RPO — Recovery Point Objective

**RPO (Recovery Point Objective)** là khoảng thời gian dữ liệu tối đa mà tổ chức chấp nhận có thể mất khi khôi phục sau sự cố. RPO thường được biểu diễn bằng thời gian lùi từ thời điểm sự cố đến điểm dữ liệu nhất quán gần nhất có thể khôi phục.

RPO trả lời câu hỏi: *Sau khi khôi phục, dữ liệu có thể thiếu tối đa bao lâu so với trạng thái ngay trước sự cố?*

Ví dụ, RPO là 5 phút. Nếu sự cố xảy ra lúc 10:00, điểm dữ liệu nhất quán mới nhất được khôi phục phải không sớm hơn 09:55 theo mốc tham chiếu đã thống nhất. Nhóm cần xác minh giao dịch nào được xác nhận trước 09:55 và giao dịch nào có thể phải nhập lại hoặc đối soát.

RTO đo thời gian dịch vụ bị gián đoạn; RPO đo khoảng dữ liệu có thể bị mất. Một hệ thống có thể phục hồi dịch vụ rất nhanh nhưng mất nhiều dữ liệu, hoặc giữ được dữ liệu mới nhưng mất nhiều giờ để đưa ứng dụng hoạt động trở lại. Vì vậy, phải đặt và kiểm thử cả hai mục tiêu.

## 2. Phân biệt mục tiêu với kết quả thực tế

RTO và RPO là **mục tiêu được chấp nhận**, không phải số liệu tự động phản ánh năng lực hiện tại. Khi diễn tập, cần ghi riêng:

- **RTO mục tiêu:** thời gian tối đa đã được chủ sở hữu nghiệp vụ phê duyệt.
- **RTO thực tế:** thời gian đo được từ mốc bắt đầu sự cố đến khi dịch vụ đạt tiêu chí phục hồi.
- **RPO mục tiêu:** mức mất dữ liệu tối đa được chấp nhận.
- **RPO thực tế:** khoảng cách giữa mốc sự cố và điểm dữ liệu nhất quán mới nhất có thể khôi phục.

Một phương án đạt yêu cầu khi RTO thực tế không vượt RTO mục tiêu và RPO thực tế không vượt RPO mục tiêu, đồng thời dữ liệu và chức năng đã qua xác minh. Nếu một trong hai vượt ngưỡng, bài kiểm thử không đạt dù hệ thống cuối cùng vẫn khởi động lại thành công.

Ví dụ, RTO mục tiêu là 60 phút và RPO mục tiêu là 5 phút. Một lần diễn tập mất 48 phút để mở lại luồng nghiệp vụ và khôi phục được dữ liệu nhất quán đến 4 phút trước sự cố. Kết quả đạt cả hai mục tiêu. Nếu dịch vụ trở lại sau 35 phút nhưng dữ liệu thiếu 12 phút, RTO đạt nhưng RPO không đạt.

## 3. Các giới hạn nghiệp vụ liên quan

RTO/RPO cần được xác định trong bối cảnh tác động nghiệp vụ. Một số thuật ngữ giúp mô tả đầy đủ yêu cầu liên tục hoạt động:

- **MTPD (Maximum Tolerable Period of Disruption)** hoặc **MAO (Maximum Acceptable Outage):** khoảng thời gian gián đoạn tối đa mà quy trình nghiệp vụ có thể chịu trước khi hậu quả trở nên không thể chấp nhận. Tổ chức có thể chọn một thuật ngữ theo khung quản trị đang sử dụng và phải định nghĩa rõ.
- **MBCO (Minimum Business Continuity Objective):** mức dịch vụ tối thiểu cần duy trì trong thời gian gián đoạn hoặc khi vận hành ở chế độ dự phòng, ví dụ chỉ tiếp nhận đơn hàng và tạm dừng báo cáo phân tích.
- **WRT (Work Recovery Time):** thời gian cần sau khi hệ thống kỹ thuật được phục hồi để xử lý công việc tồn đọng, đối soát giao dịch, nhập lại dữ liệu hoặc hoàn tất các thao tác thủ công. Cách tổ chức tính WRT vào kế hoạch tổng thể cần được quy định rõ.

RTO phải ngắn hơn giới hạn gián đoạn tối đa của quy trình nghiệp vụ để còn khoảng dự phòng cho xác minh và xử lý công việc tồn đọng. Nếu RTO đã bằng hoặc vượt MTPD/MAO, kế hoạch phục hồi có thể hoàn thành về kỹ thuật nhưng vẫn quá muộn đối với nghiệp vụ.

Ví dụ, một quy trình có MTPD 4 giờ. Chủ sở hữu đặt RTO 2 giờ để còn thời gian kiểm tra dữ liệu, xử lý đơn bị gián đoạn và thông báo cho các bên liên quan trước khi chạm giới hạn chịu đựng. Đây là cách phân bổ minh họa; từng quy trình phải dựa trên phân tích tác động nghiệp vụ (BIA).

## 4. Xác định RTO/RPO từ yêu cầu nghiệp vụ

Không nên chọn RTO/RPO chỉ dựa vào tính năng của công nghệ đang có. Cần bắt đầu từ quy trình, dữ liệu và hậu quả khi dịch vụ ngừng hoặc mất dữ liệu.

### 4.1. Thực hiện phân tích tác động nghiệp vụ

Với mỗi quy trình quan trọng, thu thập:

1. Người dùng, bộ phận và hệ thống phụ thuộc vào quy trình.
2. Tác động khi ngừng theo các khoảng thời gian khác nhau: vài phút, một giờ, một ngày hoặc lâu hơn.
3. Tác động của dữ liệu bị mất, sai lệch, lộ ra ngoài hoặc không thể đối soát.
4. Thời điểm cao điểm, nghĩa vụ hợp đồng, yêu cầu pháp lý và thời hạn xử lý.
5. Chức năng tối thiểu phải hoạt động để nghiệp vụ tiếp tục ở mức chấp nhận được.

Hãy hỏi riêng về gián đoạn và mất dữ liệu. Một đơn hàng có thể được tiếp nhận lại sau khi dịch vụ hoạt động, nhưng một giao dịch thanh toán đã xác nhận mà mất dấu sẽ tạo rủi ro khác. Mức chịu đựng mất dữ liệu có thể khác nhau giữa log kỹ thuật, dữ liệu phân tích có thể tái tạo và sổ giao dịch nghiệp vụ.

### 4.2. Xác định mức ưu tiên và phân nhóm dịch vụ

Không nhất thiết mọi chức năng đều có cùng RTO/RPO. Có thể phân nhóm theo mức độ quan trọng, nhưng phải có chủ sở hữu phê duyệt và tiêu chí rõ ràng.

| Nhóm ví dụ | Chức năng | Yêu cầu có thể đặt ra |
|---|---|---|
| Rất quan trọng | Xác thực, thanh toán, ghi nhận đơn hàng | RTO ngắn; RPO rất thấp hoặc bằng 0 nếu nghiệp vụ không chấp nhận mất giao dịch đã xác nhận |
| Quan trọng | Tra cứu tồn kho, điều phối giao hàng | Có thể chấp nhận chế độ suy giảm hoặc phục hồi theo từng phần; RPO tùy khả năng đối soát |
| Hỗ trợ | Báo cáo phân tích, dashboard nội bộ | Có thể chấp nhận RTO dài hơn và tái tạo dữ liệu từ nguồn chuẩn |

Đây chỉ là ví dụ phân nhóm, không phải chuẩn thời gian áp dụng chung. Cùng một hệ thống có thể chứa các chức năng với mức quan trọng khác nhau. Cần định nghĩa rõ chức năng nào được phục hồi trước và mức dữ liệu nào phải sẵn sàng ở mỗi giai đoạn.

### 4.3. Phê duyệt mục tiêu và giả định

Chủ sở hữu nghiệp vụ, chủ sở hữu dịch vụ, đội vận hành và đội dữ liệu cần thống nhất mục tiêu. Ghi rõ phạm vi sự cố áp dụng, chẳng hạn mất một instance, hỏng một vùng, lỗi logic làm sai dữ liệu hay mất toàn bộ môi trường. Một RTO/RPO đạt trong tình huống mất một node không mặc nhiên đạt trong tình huống mất toàn vùng.

Tài liệu yêu cầu nên chỉ rõ:

- Dịch vụ và quy trình nằm trong phạm vi.
- Mốc bắt đầu đo và tiêu chí kết thúc đo RTO.
- Điểm dữ liệu tham chiếu và cách xác định RPO.
- Chức năng tối thiểu phải hoạt động sau phục hồi.
- Loại sự cố, giả định về hạ tầng và bên phụ thuộc.
- Người có quyền quyết định chuyển đổi, phục hồi và mở lại lưu lượng.

## 5. Định nghĩa phép đo để có thể kiểm thử

Nếu không thống nhất mốc thời gian và tiêu chí hoàn tất, hai nhóm có thể báo hai kết quả RTO khác nhau cho cùng một lần diễn tập.

### 5.1. Đo RTO

Đặt \(t_0\) là thời điểm sự cố bắt đầu theo quy ước. Đặt \(t_r\) là thời điểm dịch vụ đã đạt mức phục hồi được chấp nhận. Khi đó:

\[
RTO_{actual} = t_r - t_0
\]

`Thời điểm phục hồi` phải dựa trên tiêu chí nghiệp vụ, không chỉ là trạng thái tiến trình. Ví dụ, với dịch vụ đặt hàng, chỉ đánh dấu phục hồi khi API nhận được yêu cầu hợp lệ, ghi nhận đúng một đơn, trả trạng thái đúng, dữ liệu đọc lại nhất quán và các luồng cốt lõi đáp ứng ngưỡng latency/error đã định.

Để tìm nút thắt, chia RTO thành các giai đoạn và ghi mốc thời gian:

| Giai đoạn | Ví dụ hoạt động |
|---|---|
| Phát hiện | Monitoring phát cảnh báo hoặc người dùng báo lỗi |
| Đánh giá và quyết định | Xác nhận phạm vi, chọn failover hay restore |
| Chuẩn bị môi trường | Cấp phát hạ tầng, quyền truy cập, mạng và cấu hình |
| Khôi phục dữ liệu/dịch vụ | Promote replica, restore backup, áp dụng log hoặc triển khai thành phần |
| Xác minh | Kiểm tra tính toàn vẹn dữ liệu, luồng nghiệp vụ và SLI |
| Mở lại lưu lượng | Chuyển traffic theo từng phần hoặc toàn bộ, theo dõi ổn định |

RTO nên tính cả những giai đoạn thuộc cam kết phục hồi đã thống nhất. Nếu nhóm báo RTO chỉ bằng thời gian restore dữ liệu và bỏ qua phát hiện, quyết định, xác minh hay mở lại lưu lượng, kết quả có thể thấp hơn thời gian người dùng thực sự bị ảnh hưởng.

### 5.2. Đo RPO

Đặt \(t_0\) là mốc sự cố và \(t_d\) là thời điểm của điểm dữ liệu nhất quán mới nhất có thể khôi phục. Khi đó, khoảng mất dữ liệu thực tế có thể biểu diễn:

\[
RPO_{actual} = t_0 - t_d
\]

Phải dùng điểm dữ liệu **nhất quán**, có thể đọc và đối soát được. Một bản ghi mới nhất tồn tại trong một bảng nhưng thiếu bản ghi liên quan ở bảng khác không phải điểm khôi phục hợp lệ cho nghiệp vụ.

Đối với hệ thống ít phát sinh giao dịch, khoảng cách timestamp có thể lớn dù không có giao dịch nào bị mất. Vì vậy, ngoài mốc thời gian, nên dùng mã giao dịch, sequence number, log vị trí hoặc dữ liệu kiểm chứng để xác định chính xác các giao dịch đã được xác nhận trước sự cố còn tồn tại hay không.

RPO bằng 0 có nghĩa mục tiêu không chấp nhận mất dữ liệu thuộc phạm vi đã xác định. Điều đó đòi hỏi chứng minh mọi thao tác được xác nhận trước mốc sự cố đều được khôi phục đúng và nhất quán. Cấu hình đồng bộ replication tự nó chưa đủ; cần kiểm tra xác nhận ghi, quorum, commit semantics và hành vi khi mất kết nối giữa các node.

## 6. RTO/RPO ảnh hưởng đến lựa chọn kỹ thuật

Mục tiêu càng chặt thường đòi hỏi kiến trúc và vận hành phức tạp hơn, nhưng không có một công nghệ duy nhất phù hợp cho mọi trường hợp. Nhóm cần so sánh khả năng phục hồi, chi phí, độ phức tạp và loại sự cố được bảo vệ.

| Phương án | Ảnh hưởng đến RTO | Ảnh hưởng đến RPO | Rủi ro cần kiểm thử |
|---|---|---|---|
| Backup định kỳ và restore | Có thể dài do cần cấp môi trường, khôi phục và xác minh | Phụ thuộc khoảng backup, log được lưu và thời điểm bản backup hoàn tất | Backup hỏng, restore chậm, thiếu log, không khôi phục được cấu hình hoặc khóa |
| Point-in-time recovery | Thời gian phụ thuộc việc dựng lại dữ liệu đến mốc yêu cầu | Có thể giảm khoảng mất dữ liệu nếu log liên tục và đầy đủ | Log bị thiếu, sai thứ tự, điểm phục hồi không nhất quán |
| Replication bất đồng bộ | Có thể chuyển sang replica nhanh | Có thể mất phần dữ liệu chưa kịp nhân bản | Replica lag, mất các giao dịch mới nhất, dữ liệu sai được nhân bản |
| Replication đồng bộ/quorum | Có thể chuyển đổi nhanh nếu cơ chế bầu chọn hoạt động | Có thể giảm hoặc loại bỏ mất dữ liệu đã commit theo cam kết của hệ thống | Không đạt quorum, tăng latency ghi, split-brain hoặc hiểu sai commit acknowledgement |
| Standby hoặc vùng dự phòng nóng | Thường rút ngắn thời gian cấp phát và khởi động | Phụ thuộc cơ chế đồng bộ dữ liệu tới vùng dự phòng | Cấu hình lệch, credential hết hạn, capacity không đủ, lỗi chung ảnh hưởng cả hai vùng |
| Khôi phục thủ công theo runbook | Thường phụ thuộc con người và thời gian ra quyết định | Phụ thuộc bản backup/replica và thao tác của người vận hành | Tài liệu lỗi thời, quyền truy cập thiếu, thao tác nhầm, phụ thuộc một cá nhân |

Không được suy ra RPO chỉ từ tần suất chạy backup. Nếu backup bắt đầu mỗi 15 phút nhưng chạy mất 8 phút, bị trễ hoặc không hoàn tất, khoảng mất dữ liệu thực tế có thể lớn hơn 15 phút. Cần đo thời điểm dữ liệu cuối cùng thực sự có thể khôi phục, bao gồm log giao dịch và trạng thái nhất quán.

Replication cũng không thay thế backup. Nếu một người dùng xóa nhầm dữ liệu hoặc một lỗi logic ghi dữ liệu sai, thay đổi có thể được nhân bản sang replica gần như ngay lập tức. Muốn khôi phục về thời điểm trước lỗi, có thể cần backup bất biến, point-in-time recovery hoặc bản sao tách biệt khỏi miền lỗi.

## 7. Ràng buộc RTO/RPO giữa các dịch vụ phụ thuộc

Một dịch vụ có thể không phục hồi được nếu một dependency quan trọng phục hồi chậm hơn hoặc dữ liệu của các hệ thống liên quan không đồng bộ. Hãy lập bản đồ phụ thuộc theo luồng nghiệp vụ và phân biệt dependency bắt buộc với dependency có thể tạm bỏ qua.

Ví dụ, luồng đặt hàng phụ thuộc vào xác thực, cơ sở dữ liệu đơn hàng, thanh toán và message broker. Nếu RTO luồng đặt hàng là 60 phút nhưng cơ sở dữ liệu cần 90 phút để restore, mục tiêu đầu cuối không khả thi với phương án hiện tại. Nếu báo cáo phân tích cần 4 giờ để phục hồi nhưng không nằm trên đường xử lý đơn hàng, có thể cho phép phục hồi sau.

Khi nhiều thành phần cần phục hồi tuần tự, tổng thời gian trên đường găng có thể chi phối RTO. Nếu các bước chạy song song, không cộng tất cả thời gian một cách máy móc; cần đo lịch thực thi và điều kiện phụ thuộc thật. Với dữ liệu liên quan giữa nhiều dịch vụ, cần xác định một điểm phục hồi nhất quán hoặc quy trình đối soát để tránh trạng thái nửa cũ nửa mới.

Hãy xác định rõ:

- Thành phần nào phải phục hồi trước để luồng nghiệp vụ chạy được.
- Dependency nào có thể dùng cache, hàng đợi hoặc chế độ suy giảm trong thời gian chờ.
- Dữ liệu nào phải cùng mốc nhất quán và dữ liệu nào có thể tái tạo.
- Khi dependency trở lại, cách đồng bộ, phát lại message và đối soát giao dịch.
- Hành vi khi chỉ một phần hệ thống phục hồi hoặc vùng dự phòng cũng bị ảnh hưởng.

## 8. Thiết kế kiểm thử xác minh RTO và RPO

RTO/RPO phải được kiểm chứng bằng diễn tập có dữ liệu và mốc thời gian. Một lần chạy thử chỉ xác nhận tình huống và cấu hình đã thử; cần ghi rõ phạm vi để tránh mở rộng kết luận quá mức.

### 8.1. Chuẩn bị

1. Chọn quy trình nghiệp vụ và chủ sở hữu phê duyệt mục tiêu RTO/RPO.
2. Chọn kịch bản sự cố: mất node, mất vùng, hỏng storage, lỗi cấu hình, xóa nhầm dữ liệu hoặc hỏng logic.
3. Chuẩn bị dữ liệu kiểm chứng có mã định danh và thời điểm ghi rõ ràng; lưu danh sách giao dịch đã được xác nhận trước thử nghiệm ở nguồn đối chiếu độc lập.
4. Xác định mốc \(t_0\), tiêu chí phục hồi \(t_r\), cách tìm điểm dữ liệu \(t_d\) và người ghi nhận từng mốc.
5. Kiểm tra runbook, quyền truy cập, bản backup, log giao dịch, khóa mã hóa, DNS, chứng thư và dung lượng môi trường phục hồi.
6. Nêu điều kiện dừng, giới hạn tác động và cách đưa hệ thống về trạng thái ổn định.

### 8.2. Thực hiện và đo lường

Trong lúc diễn tập, ghi lại sự kiện theo đồng hồ đồng bộ và lưu log có thể đối chiếu. Đo thời gian phát hiện, quyết định, chuẩn bị, restore/failover, xác minh và mở lại traffic. Với RPO, kiểm tra điểm phục hồi cùng giao dịch cuối cùng đã được xác nhận trước sự cố; so sánh danh sách kỳ vọng với dữ liệu thực tế.

Các tình huống kiểm thử có thể gồm:

- **Mất một node:** xác minh failover, thời gian chuyển đổi, các giao dịch đang xử lý và khả năng ghi sau chuyển đổi.
- **Mất kết nối tới dependency:** kiểm tra timeout, retry, circuit breaker, hàng đợi và hành vi phục hồi khi kết nối trở lại.
- **Mất một vùng triển khai:** khôi phục ở vùng dự phòng, kiểm tra cấu hình, năng lực phục vụ, dữ liệu và định tuyến.
- **Xóa nhầm hoặc hỏng logic dữ liệu:** khôi phục đến thời điểm trước thao tác lỗi; xác minh dữ liệu không bị lỗi tiếp tục lan qua replication.
- **Restore từ backup:** khôi phục vào môi trường tách biệt, áp dụng log nếu có, xác minh tính toàn vẹn và chạy lại luồng nghiệp vụ.

### 8.3. Xác minh sau phục hồi

Chỉ kết luận đạt khi:

- Chức năng tối thiểu theo MBCO hoạt động và các luồng quan trọng hoàn tất đúng.
- RTO thực tế nằm trong giới hạn đã phê duyệt.
- Điểm dữ liệu phục hồi nhất quán và RPO thực tế không vượt mục tiêu.
- Không có giao dịch đã xác nhận bị mất, nhân đôi hoặc sai trạng thái ngoài giới hạn đã định.
- Hàng đợi, replica lag, retry và tác vụ tồn đọng được xử lý theo quy tắc; hệ thống không tiếp tục suy giảm sau khi mở lại traffic.
- Bằng chứng log, metric, trace, danh sách giao dịch và các mốc thời gian được lưu lại.

Một quy trình có thể đạt RTO nhưng không đạt RPO hoặc ngược lại. Báo cáo từng mục tiêu riêng và ghi rõ nguyên nhân, ví dụ thời gian cấp môi trường quá dài, bản backup quá cũ, thiếu transaction log, replica lag hoặc bước xác minh thủ công kéo dài.

## 9. Ví dụ: đặt RTO/RPO cho dịch vụ đặt hàng

Giả sử một nền tảng thương mại điện tử có luồng đặt hàng phụ thuộc vào xác thực, cơ sở dữ liệu đơn hàng, thanh toán và broker. Sau phân tích tác động nghiệp vụ, chủ sở hữu đặt các mục tiêu giả định:

| Thuộc tính | Mục tiêu minh họa | Tiêu chí xác minh |
|---|---:|---|
| RTO luồng tiếp nhận đơn | 60 phút | API tạo đơn hoạt động, đơn được ghi đúng và luồng cốt lõi đáp ứng ngưỡng SLI |
| RPO dữ liệu đơn hàng | 5 phút | Điểm khôi phục nhất quán không lùi quá 5 phút so với sự cố; đối soát giao dịch đã xác nhận |
| MBCO trong thời gian phục hồi | Chỉ tiếp nhận và tra cứu trạng thái đơn cơ bản | Tính năng đề xuất, báo cáo có thể tạm ngừng |

Các con số chỉ nhằm minh họa cách viết yêu cầu. Mục tiêu thực tế cần dựa trên BIA và phê duyệt của chủ sở hữu quy trình.

Trong một diễn tập mất node cơ sở dữ liệu, sự cố bắt đầu lúc 10:00. Nhóm phát hiện lúc 10:03, quyết định failover lúc 10:08, replica sẵn sàng lúc 10:15, xác minh dữ liệu và luồng tạo đơn đến 10:24, rồi mở lại lưu lượng lúc 10:27. Nếu tiêu chí phục hồi đã bao gồm mở lại traffic và hoàn tất kiểm tra, RTO thực tế là 27 phút, nhỏ hơn mục tiêu 60 phút.

Nhóm đối chiếu giao dịch cho thấy điểm dữ liệu nhất quán mới nhất có thể khôi phục là 09:58. RPO thực tế là 2 phút, nhỏ hơn mục tiêu 5 phút. Tuy nhiên, nếu một giao dịch đã trả kết quả thành công lúc 09:59 nhưng không có trong dữ liệu sau failover, nhóm vẫn phải điều tra semantics xác nhận ghi và xử lý nghiệp vụ; timestamp đơn thuần không được dùng để bỏ qua một giao dịch đã xác nhận bị mất.

Trong một diễn tập khác, dịch vụ hoạt động lại sau 20 phút nhưng dữ liệu phục hồi chỉ đến 09:45. Với sự cố lúc 10:00, RPO thực tế là 15 phút. Kết quả này đạt RTO 60 phút nhưng không đạt RPO 5 phút. Cần cải thiện chiến lược nhân bản hoặc log giao dịch và lặp lại diễn tập để xác minh.

## 10. Báo cáo yêu cầu, rủi ro và bằng chứng

Một yêu cầu RTO/RPO có thể kiểm thử nên có cấu trúc rõ ràng:

| Trường | Nội dung cần ghi |
|---|---|
| Quy trình/dịch vụ | Tên luồng nghiệp vụ, owner và phạm vi chức năng |
| Kịch bản sự cố | Node, vùng, dữ liệu, cấu hình hoặc dependency bị ảnh hưởng |
| RTO mục tiêu | Thời gian tối đa, mốc bắt đầu và tiêu chí kết thúc |
| RPO mục tiêu | Khoảng dữ liệu tối đa có thể mất, nguồn đối chiếu và cách đo |
| Mức dịch vụ tối thiểu | Chức năng cần hoạt động trong khi khôi phục |
| Phụ thuộc | Thành phần bắt buộc, thứ tự phục hồi và khả năng suy giảm |
| Phương án khôi phục | Failover, restore, point-in-time recovery hoặc thao tác thủ công |
| Rủi ro | Replica lag, backup lỗi, lỗi chung, thiếu quyền, thiếu capacity, dữ liệu sai |
| Bằng chứng | Mốc thời gian, log, metric, trace, dữ liệu đối soát và kết quả nghiệp vụ |

Khi báo cáo kết quả, nêu cả mục tiêu lẫn số đo thực tế. Ví dụ: “RTO mục tiêu 60 phút; RTO thực tế 27 phút, tính từ lúc mất node đến khi luồng tạo đơn được mở lại sau xác minh. RPO mục tiêu 5 phút; RPO thực tế 2 phút, xác minh bằng transaction marker và đối soát các đơn đã xác nhận.” Nếu thiếu dữ liệu đối chiếu hoặc không đồng bộ được mốc thời gian, ghi kết quả là chưa đủ bằng chứng thay vì tự kết luận đạt.

## 11. Những sai lầm thường gặp

- **Đặt RTO theo khả năng của công nghệ:** RTO phải xuất phát từ tác động nghiệp vụ và được chủ sở hữu phê duyệt.
- **Coi RTO là thời gian máy chủ khởi động:** dịch vụ phải đạt tiêu chí nghiệp vụ và mức SLI đã định mới được tính là phục hồi.
- **Coi lịch backup là RPO:** RPO được chứng minh bằng điểm dữ liệu thực sự khôi phục được, không phải lịch bắt đầu backup.
- **Coi replication là bảo vệ mọi loại mất dữ liệu:** lỗi logic hoặc xóa nhầm có thể được nhân bản; cần phương án phục hồi về thời điểm trước lỗi.
- **Chỉ kiểm thử failover:** failover không thay thế kiểm thử restore backup, point-in-time recovery hoặc mất toàn vùng.
- **Chỉ đo RTO hoặc chỉ đo RPO:** hai mục tiêu độc lập, phải có bằng chứng cho từng mục tiêu.
- **Không tính thời gian xác minh và mở lại lưu lượng:** kết quả sẽ không phản ánh lúc người dùng thực sự có thể sử dụng dịch vụ.
- **Không kiểm tra tính nhất quán liên dịch vụ:** một database khôi phục được chưa có nghĩa giao dịch giữa đơn hàng, thanh toán và broker đã đồng bộ.
- **Dùng một kết quả diễn tập để kết luận cho mọi sự cố:** phải giới hạn kết luận theo kịch bản, môi trường, cấu hình và dữ liệu đã thử.

## 12. Tiêu chí hoàn tất bài kiểm thử

Trước khi đóng một lần diễn tập, nhóm cần xác nhận:

1. RTO/RPO mục tiêu đã có owner, phạm vi và cách đo được phê duyệt.
2. Mốc sự cố, mốc phục hồi và điểm dữ liệu nhất quán được ghi lại bằng bằng chứng có thể đối chiếu.
3. RTO thực tế và RPO thực tế được tính riêng, không vượt mục tiêu tương ứng.
4. Các luồng nghiệp vụ cốt lõi và mức dịch vụ tối thiểu hoạt động đúng sau khôi phục.
5. Dữ liệu đã được đối soát, bao gồm giao dịch đã xác nhận, message đang xử lý và trạng thái giữa các dịch vụ.
6. Runbook, phụ thuộc, quyền truy cập, cấu hình và các giới hạn phát hiện trong diễn tập được cập nhật cho lần thử tiếp theo.

RTO và RPO biến yêu cầu liên tục hoạt động thành giới hạn có thể đo và xác minh. Khi xác định chúng từ tác động nghiệp vụ, làm rõ mốc đo, xét đến phụ thuộc và kiểm thử cả failover lẫn khôi phục dữ liệu, nhóm có thể biết hệ thống phục hồi nhanh đến đâu, dữ liệu còn nguyên vẹn ở mức nào và rủi ro nào vẫn chưa được kiểm soát.
