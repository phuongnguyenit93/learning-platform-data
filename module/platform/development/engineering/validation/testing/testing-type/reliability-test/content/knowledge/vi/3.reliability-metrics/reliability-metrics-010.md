# Xác định cửa sổ đo, mẫu số và trường hợp bị loại trừ

Một SLI chỉ có ý nghĩa khi nhóm có thể trả lời chính xác ba câu hỏi: dữ liệu được gom trong khoảng thời gian nào, sự kiện nào được đưa vào phép tính và trường hợp nào được phép loại khỏi phép đo. Ba quyết định này ảnh hưởng trực tiếp đến kết quả SLO. Cùng một tập log có thể cho ra các tỷ lệ khác nhau nếu cửa sổ thời gian, cách đếm request hoặc quy tắc loại trừ khác nhau.

Trong kiểm thử độ tin cậy, cần xác định các quy tắc này trước khi chạy thử hoặc kết luận hệ thống đạt mục tiêu. Chúng phải áp dụng nhất quán cho tải bình thường, fault injection, failover và giai đoạn phục hồi. Nếu thay đổi mẫu số sau khi đã thấy kết quả, nhóm có thể vô tình che khuất lỗi phụ thuộc, timeout hoặc dữ liệu mất trong quá trình khôi phục.

Bài học này tập trung vào cách thiết kế cửa sổ đo, xác định đơn vị và mẫu số, xử lý sự kiện đến muộn hoặc trùng lặp, và xây dựng danh sách loại trừ có lý do kiểm chứng được. Mục tiêu là tạo phép đo có thể tái hiện, giải thích và đối chiếu với dữ liệu nghiệp vụ.

## 1. Cấu trúc của một phép đo SLI

Với SLI dạng tỷ lệ, công thức cơ bản là:

\[
\text{SLI} =
\frac{\text{số sự kiện tốt trong phạm vi đo}}
{\text{tổng số sự kiện đủ điều kiện trong phạm vi đo}}
\times 100\%
\]

Trong công thức này:

- **Sự kiện tốt** là sự kiện thỏa điều kiện chất lượng đã công bố.
- **Mẫu số** là toàn bộ sự kiện đủ điều kiện để đánh giá, gồm cả sự kiện tốt và sự kiện xấu.
- **Phạm vi đo** xác định chức năng, người dùng, môi trường, thời gian và loại lưu lượng được tính.
- **Cửa sổ đo** xác định khoảng thời gian mà các sự kiện được gom lại để đánh giá SLO.

Ví dụ, một API xử lý 10.000 yêu cầu hợp lệ trong cửa sổ 1 giờ. Có 9.980 yêu cầu trả kết quả đúng trong ngưỡng thời gian. SLI là:

\[
\frac{9.980}{10.000}\times 100\%=99,8\%
\]

20 yêu cầu còn lại vẫn thuộc mẫu số nếu chúng là yêu cầu đủ điều kiện nhưng timeout, trả lỗi máy chủ, trả kết quả sai hoặc vượt ngưỡng latency đã định. Không được bỏ chúng khỏi mẫu số chỉ vì nguyên nhân đến từ cơ sở dữ liệu hoặc dịch vụ bên ngoài; nếu người dùng đã gọi dịch vụ và không nhận được kết quả như cam kết, trải nghiệm đó vẫn bị ảnh hưởng.

Trước khi viết truy vấn metric hoặc dashboard, hãy ghi rõ đơn vị đo là request, giao dịch, sự kiện, phiên người dùng hay khoảng thời gian. Các đơn vị này không thể thay thế cho nhau. Một giao dịch có thể phát sinh nhiều request; một request có thể được retry nhiều lần; một sự kiện có thể được giao nhiều lần nhưng chỉ tạo một hiệu ứng nghiệp vụ.

## 2. Chọn cửa sổ đo phù hợp

Cửa sổ đo là khoảng thời gian dùng để tổng hợp sự kiện và đánh giá SLO. Có hai kiểu phổ biến:

| Kiểu cửa sổ | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Cửa sổ lịch cố định | Bắt đầu và kết thúc theo mốc lịch, ví dụ ngày, tuần hoặc tháng | Báo cáo định kỳ, đối chiếu SLA theo tháng, báo cáo quản trị |
| Cửa sổ trượt | Luôn tính trên khoảng thời gian gần nhất, ví dụ 7 hoặc 30 ngày tính lùi từ thời điểm hiện tại | Theo dõi tình trạng gần đây, cảnh báo SLO và quyết định vận hành liên tục |

### 2.1. Cửa sổ lịch cố định

Ví dụ, SLO được đánh giá từ 00:00 ngày đầu tháng đến 23:59:59 ngày cuối tháng theo múi giờ đã quy định. Kết quả có thể đối chiếu trực tiếp với báo cáo tháng và điều khoản SLA.

Ưu điểm là ranh giới báo cáo dễ hiểu, dễ lưu trữ và dễ so sánh giữa các kỳ. Tuy nhiên, một sự cố bắt đầu ngay trước nửa đêm cuối tháng và kết thúc sau nửa đêm đầu tháng sẽ bị chia thành hai cửa sổ. Mỗi tháng có thể có số ngày khác nhau, vì vậy ngân sách lỗi theo thời gian cũng cần tính theo độ dài thực tế của kỳ.

### 2.2. Cửa sổ trượt

Ví dụ, tại thời điểm 15:00 hôm nay, SLO 30 ngày trượt tổng hợp dữ liệu từ 15:00 cách đây 30 ngày đến 15:00 hôm nay. Sau một giờ, ranh giới cửa sổ cũng dịch đi một giờ.

Cửa sổ trượt cho thấy chất lượng dịch vụ gần đây liên tục và không tạo hiệu ứng chia sự cố theo ranh giới tháng. Tuy nhiên, kết quả có thể thay đổi khi dữ liệu cũ rời khỏi cửa sổ, kể cả khi không có sự kiện mới. Dashboard cần hiển thị rõ thời điểm bắt đầu và kết thúc thực tế của cửa sổ.

### 2.3. Chọn độ dài cửa sổ

Cửa sổ ngắn phản ứng nhanh với sự cố nhưng dễ dao động khi lưu lượng thấp. Cửa sổ dài ổn định hơn và phù hợp với mục tiêu dài hạn, nhưng có thể làm loãng một đợt suy giảm mới xảy ra.

Có thể dùng nhiều cửa sổ cho các mục đích khác nhau:

- Cửa sổ ngắn để phát hiện sự cố và kích hoạt cảnh báo.
- Cửa sổ trung bình để theo dõi xu hướng và tốc độ tiêu thụ ngân sách lỗi.
- Cửa sổ dài để kết luận SLO theo kỳ cam kết.

Không nên thay cửa sổ SLO đã công bố chỉ vì một lần chạy thử cho kết quả không thuận lợi. Nếu cần thay đổi, phải ghi lại lý do, ngày hiệu lực, tác động đến khả năng so sánh và cách xử lý dữ liệu lịch sử.

## 3. Xác định mốc thời gian và múi giờ

Một phép đo có thể sai dù công thức đúng nếu các nguồn dữ liệu dùng mốc thời gian khác nhau. Cần thống nhất:

- Múi giờ chuẩn để lưu và tính toán; thông thường nên lưu timestamp theo UTC.
- Múi giờ hiển thị trong báo cáo và điều khoản SLA.
- Mốc bắt đầu và kết thúc của cửa sổ, bao gồm quy tắc biên: đầu khoảng có tính, cuối khoảng có tính hay không.
- Trường timestamp được dùng: thời điểm sự kiện xảy ra, thời điểm server nhận request, thời điểm commit hay thời điểm collector nhận dữ liệu.
- Cách xử lý đồng hồ lệch giữa client, server, database và hệ thống telemetry.

Với SLI đo kết quả nghiệp vụ, thời điểm commit hoặc thời điểm hoàn tất có thể phù hợp hơn thời điểm collector nhận log. Với SLI đo độ trễ, cần có mốc bắt đầu và kết thúc nhất quán trong cùng một phép đo. Nếu một giao dịch bắt đầu trong cửa sổ này nhưng hoàn tất ở cửa sổ kế tiếp, phải quy định giao dịch được gán vào cửa sổ theo thời điểm bắt đầu, thời điểm kết thúc hay quy tắc khác.

Ví dụ, một giao dịch checkout bắt đầu lúc 23:59:59 và hoàn tất lúc 00:00:02. Nếu đo theo thời điểm bắt đầu, toàn bộ giao dịch thuộc cửa sổ cũ. Nếu đo theo thời điểm hoàn tất, nó thuộc cửa sổ mới. Cả hai cách đều có thể dùng, nhưng phải chọn một cách và áp dụng nhất quán để tránh đếm hai lần hoặc bỏ sót.

Với hệ thống phân tán, nên theo dõi độ lệch đồng hồ và ưu tiên nguồn timestamp đáng tin cậy. Không dùng thời điểm ghi log đến collector làm đại diện cho thời điểm xảy ra sự kiện nếu mạng hoặc hàng đợi có thể trì hoãn việc gửi log.

## 4. Xác định mẫu số: đơn vị nào được tính?

Mẫu số cần phản ánh đúng đơn vị mà SLO cam kết. Một số cách đếm thường gặp:

| Đơn vị | Mẫu số gồm | Ví dụ sử dụng |
|---|---|---|
| Request | Mọi request đủ điều kiện được tiếp nhận | SLI tỷ lệ phản hồi API |
| Giao dịch nghiệp vụ | Mọi giao dịch đủ điều kiện bắt đầu trong phạm vi | Tỷ lệ checkout hoàn tất |
| Sự kiện | Mọi sự kiện cần được xử lý theo hợp đồng | Tỷ lệ sự kiện xử lý đúng hạn |
| Probe tổng hợp | Mọi lần kiểm tra được lên lịch và thực thi hợp lệ | Dịch vụ ít lưu lượng hoặc kiểm tra từ nhiều vùng |
| Khoảng thời gian | Mọi đơn vị thời gian trong cửa sổ | Availability theo phút hoặc giây |

Không nên dùng số request làm mẫu số cho một cam kết về giao dịch nếu một giao dịch có thể tạo nhiều request. Ví dụ, một checkout có thể gọi API tồn kho ba lần do retry. Nếu tính ba lần gọi như ba giao dịch, tỷ lệ hoàn tất nghiệp vụ sẽ bị sai lệch.

### 4.1. Request logic và lần thử thực tế

Phải phân biệt request logic do người dùng gửi với attempt ở tầng client hoặc service. Nếu một request logic được thử lại ba lần, có hai cách đo khác nhau:

- SLI ở ranh giới người dùng: đếm một request logic và đánh giá kết quả cuối cùng của nó.
- SLI ở ranh giới thành phần: đếm từng attempt để đo tỷ lệ lỗi, timeout hoặc tải mà thành phần phải xử lý.

Hai phép đo đều hữu ích, nhưng không được trộn vào cùng một mẫu số. Nếu request logic thất bại sau ba attempt, SLI đầu cuối thường ghi nhận một sự kiện xấu; SLI thành phần có thể ghi nhận ba attempt, trong đó có hai attempt thất bại và một attempt thành công.

### 4.2. Giao dịch có nhiều bước

Với luồng nghiệp vụ, cần xác định lúc nào giao dịch đủ điều kiện đi vào mẫu số. Ví dụ, một yêu cầu checkout chỉ được tính sau khi đã vượt qua xác thực và validation đầu vào theo hợp đồng. Từ thời điểm đó, nếu dịch vụ không thể kiểm tra tồn kho, không thể xác định thanh toán hoặc không lưu được đơn hàng thì giao dịch vẫn phải được tính là sự kiện xấu theo SLI hoàn tất checkout.

Nếu một giao dịch bị hủy hợp lệ theo lựa chọn của người dùng, cần phân biệt hủy có chủ đích với hủy do lỗi hệ thống. Không nên loại tất cả trạng thái hủy khỏi mẫu số nếu một phần trong đó là hủy do timeout, lỗi phụ thuộc hoặc xử lý sai.

## 5. Quy tắc cộng gộp và tránh sai lệch do trung bình

Với SLI dạng tỷ lệ request, cách tổng hợp thông thường là cộng tổng sự kiện tốt và tổng sự kiện đủ điều kiện trong cả cửa sổ, rồi mới chia:

\[
\text{SLI}_{window} =
\frac{\sum \text{good events}}
{\sum \text{eligible events}}
\]

Không nên lấy trung bình không trọng số của các tỷ lệ từng phút hoặc từng máy chủ nếu lưu lượng giữa các nhóm khác nhau.

Ví dụ:

| Nhóm | Request tốt | Tổng request | Tỷ lệ |
|---|---:|---:|---:|
| Vùng A | 99 | 100 | 99% |
| Vùng B | 900 | 1.000 | 90% |
| Gộp theo request | 999 | 1.100 | 90,82% |

Trung bình đơn giản của hai tỷ lệ là 94,5%, nhưng tỷ lệ gộp theo số request là 90,82%. Nếu hai vùng có lượng truy cập rất khác nhau, trung bình đơn giản sẽ không phản ánh tỷ trọng sự kiện thực tế.

Khi cần đánh giá công bằng giữa các vùng hoặc tenant, không nhất thiết phải gộp tất cả thành một con số. Hãy báo cáo SLI tổng thể và các lát cắt quan trọng riêng. SLI tổng thể cho biết trải nghiệm chung theo trọng số lưu lượng; lát cắt cho biết nhóm nhỏ có thể đang chịu suy giảm nghiêm trọng.

Với latency dạng histogram, cần tổng hợp bucket hoặc dữ liệu phân phối phù hợp. Không lấy trung bình các giá trị p95 của từng máy chủ để tạo p95 toàn hệ thống. Phân vị không có tính cộng tuyến tính; cần gộp phân phối hoặc histogram trước khi tính phân vị ở phạm vi cần đo.

## 6. Trường hợp được loại trừ và nguyên tắc kiểm soát

Loại trừ là trường hợp không được đưa vào mẫu số theo một quy tắc đã định nghĩa trước. Việc loại trừ chỉ hợp lệ khi trường hợp đó nằm ngoài phạm vi cam kết hoặc không đại diện cho đơn vị đo đã chọn. Không được loại một sự kiện chỉ vì nó làm giảm SLI.

Một quy tắc loại trừ tốt phải:

1. Được ghi rõ trước khi thu thập hoặc đánh giá kết quả.
2. Có lý do nghiệp vụ hoặc kỹ thuật có thể giải thích.
3. Có tín hiệu nhận diện đáng tin cậy và có thể kiểm tra.
4. Áp dụng nhất quán cho mọi cửa sổ và mọi nhóm so sánh.
5. Có số lượng và tỷ lệ sự kiện bị loại được báo cáo riêng.
6. Có chủ sở hữu và quy trình phê duyệt khi thay đổi.

### 6.1. Request không hợp lệ theo hợp đồng

Request thiếu trường bắt buộc, sai định dạng hoặc không vượt qua validation đầu vào có thể được loại khỏi SLI thành công nghiệp vụ nếu SLI chỉ cam kết xử lý request hợp lệ. Điều kiện là quy tắc validation phải được công bố và hoạt động đúng.

Nếu validation thất bại vì hệ thống không tải được schema, không truy cập được dịch vụ xác thực hoặc trả lỗi ngoài hợp đồng, đó có thể là lỗi dịch vụ và không được loại như một request sai đầu vào của người dùng.

### 6.2. Lưu lượng ngoài phạm vi

Traffic kiểm thử nội bộ, bot đã được nhận diện, health check hoặc synthetic probe có thể được tách khỏi SLI request thực của người dùng nếu phạm vi cam kết không bao gồm chúng. Tuy nhiên, synthetic probe có thể có SLI riêng để kiểm tra khả năng sẵn sàng, đặc biệt khi dịch vụ ít lưu lượng.

Không nên loại traffic theo User-Agent hoặc IP một cách tùy tiện nếu các dấu hiệu đó có thể bị giả mạo hoặc trùng với lưu lượng hợp lệ. Cần dùng danh tính hoặc nhãn được kiểm soát và báo cáo riêng khối lượng traffic bị loại.

### 6.3. Hủy do người dùng

Người dùng chủ động hủy thao tác trước khi hệ thống bắt đầu xử lý có thể nằm ngoài SLI hoàn tất nghiệp vụ. Nhưng nếu người dùng hủy vì request chờ quá lâu, dịch vụ timeout hoặc trạng thái không rõ ràng, trường hợp này phản ánh chất lượng dịch vụ và có thể cần tính là xấu.

Để phân biệt, nên ghi nhận lý do hủy và trạng thái xử lý tại thời điểm hủy. Không suy luận rằng mọi sự kiện hủy đều là hành vi chủ động của người dùng.

### 6.4. Bảo trì được thông báo trước

Một SLA có thể quy định khoảng bảo trì được thông báo trước không nằm trong thời gian cam kết. Nếu áp dụng, cần ghi rõ lịch, cách thông báo, chức năng bị ảnh hưởng và cách xử lý trong báo cáo. SLO nội bộ có thể vẫn theo dõi thời gian này để phản ánh trải nghiệm thực tế.

Không được thêm khoảng loại trừ sau khi sự cố đã xảy ra. Một đợt bảo trì ngoài kế hoạch hoặc sự cố vận hành không tự động trở thành ngoại lệ.

### 6.5. Lỗi từ phụ thuộc bên ngoài

Đây là trường hợp thường bị loại sai. Nếu dịch vụ của bạn không hoàn tất được nghiệp vụ vì cổng thanh toán, database hoặc nhà cung cấp khác lỗi, người dùng vẫn chịu ảnh hưởng. Với SLI đầu cuối, các giao dịch đó thường vẫn thuộc mẫu số và được phân loại theo kết quả thực tế.

Có thể duy trì SLI riêng cho phụ thuộc để xác định nguyên nhân và phạm vi trách nhiệm. Nếu SLA có điều khoản loại trừ một phụ thuộc cụ thể, phải áp dụng đúng điều khoản đã thống nhất và báo cáo riêng tác động đến người dùng; việc loại khỏi SLA không có nghĩa lỗi đó không tồn tại.

## 7. Xử lý retry, timeout và request trùng

Retry làm cho một đơn vị nghiệp vụ xuất hiện dưới nhiều lần gọi kỹ thuật. Nếu không phân biệt, SLI có thể bị đếm trùng hoặc bỏ sót.

Ví dụ, client gửi một yêu cầu tạo đơn hàng. Lần gọi đầu bị timeout sau khi server đã commit; client gửi lại cùng idempotency key và nhận kết quả đơn hàng đã tạo. Ở cấp request logic, đây có thể là một giao dịch thành công nhưng có latency dài. Ở cấp attempt, có một attempt timeout và một attempt trả kết quả. Cần xác định SLI nào đang được tính.

Quy tắc thực hành:

- Dùng correlation ID để nối các attempt thuộc cùng một request logic.
- Dùng idempotency key hoặc mã giao dịch để xác định cùng một hiệu ứng nghiệp vụ.
- Không tính mỗi retry như một giao dịch người dùng mới nếu mục tiêu là tỷ lệ hoàn tất nghiệp vụ.
- Với SLI thành phần, ghi riêng số attempt, tỷ lệ retry và tỷ lệ attempt thành công.
- Nếu request không có kết quả cuối cùng vì trạng thái chưa xác định, không tự động xem là thành công hoặc loại khỏi mẫu số; dùng quy tắc trạng thái chưa xác định đã công bố.

Timeout phía client không chứng minh server chưa thực hiện thao tác. Để phân loại chính xác, cần đối chiếu trạng thái commit hoặc trạng thái giao dịch bằng mã tương quan. Với thanh toán, việc tra cứu trạng thái và đối soát giúp tránh gửi lại giao dịch tạo khoản thu thứ hai.

## 8. Sự kiện đến muộn, trùng lặp và thiếu telemetry

Hệ thống telemetry có thể gửi dữ liệu chậm do mạng, collector hoặc hàng đợi. Nếu tính SLI ngay khi sự kiện xảy ra mà không có quy tắc cho dữ liệu đến muộn, kết quả của cửa sổ gần nhất có thể thay đổi sau đó.

Nên phân biệt:

- **Event time:** thời điểm sự kiện thực sự xảy ra hoặc được commit.
- **Ingestion time:** thời điểm hệ thống đo nhận được sự kiện.
- **Processing time:** thời điểm pipeline xử lý và tổng hợp sự kiện.

Với SLI dựa trên kết quả nghiệp vụ, thường cần gán sự kiện theo event time đã chọn. Pipeline có thể chờ một khoảng trễ cho phép trước khi chốt báo cáo hoặc hỗ trợ cập nhật lại cửa sổ khi dữ liệu muộn đến. Với SLA đã chốt kỳ, phải có thời điểm khóa số liệu và quy tắc hiệu chỉnh được công bố.

Sự kiện trùng cần được loại trùng bằng ID ổn định hoặc khóa nghiệp vụ. Không nên chỉ loại trùng dựa trên nội dung giống nhau vì hai request hợp lệ có thể có payload giống nhau nhưng là hai thao tác riêng.

Thiếu telemetry không đồng nghĩa với sự kiện tốt. Nếu một node ngừng gửi metric, việc không thấy lỗi từ node đó không chứng minh node hoạt động bình thường. Cần có chỉ số về độ đầy đủ telemetry, số nguồn đang gửi, khoảng dữ liệu bị thiếu và trạng thái unknown.

Với một cửa sổ không có request, tỷ lệ request tốt không có mẫu số và không thể kết luận bằng phép chia. Hãy hiển thị no data hoặc insufficient traffic, sau đó dùng synthetic probe hay chỉ số thời gian nếu phù hợp. Không tự đặt SLI bằng 100% khi không có sự kiện.

## 9. Mẫu định nghĩa cửa sổ, mẫu số và loại trừ

Trước khi thực hiện kiểm thử, hãy điền một đặc tả như sau:

| Trường | Câu hỏi cần chốt | Ví dụ |
|---|---|---|
| Tên SLI | Đang đo chất lượng nào? | successful_checkout |
| Đơn vị | Request, giao dịch hay sự kiện? | Giao dịch checkout logic |
| Mốc đưa vào mẫu số | Khi nào đơn vị đủ điều kiện? | Sau khi request hợp lệ được tiếp nhận |
| Sự kiện tốt | Điều kiện nào được tính là tốt? | Đơn hàng đúng trạng thái và thanh toán được xác định trong 2 giây |
| Sự kiện xấu | Điều kiện nào được tính là xấu? | Timeout, lỗi server, sai trạng thái hoặc quá ngưỡng |
| Cửa sổ | Cố định hay trượt? | 30 ngày trượt |
| Biên thời gian | Gán theo thời điểm nào? | Thời điểm tiếp nhận request |
| Múi giờ | Lưu và hiển thị theo chuẩn nào? | Lưu UTC, báo cáo UTC+7 |
| Retry | Đếm theo logic hay attempt? | SLI đầu cuối đếm một giao dịch logic |
| Loại trừ | Trường hợp nào nằm ngoài phạm vi? | Request sai hợp đồng; synthetic probe báo riêng |
| Dữ liệu muộn | Chờ bao lâu và cập nhật thế nào? | Chờ watermark trước khi chốt báo cáo |
| Dữ liệu thiếu | Xử lý khi không có telemetry? | Đánh dấu unknown và cảnh báo |
| Nguồn bằng chứng | Đối chiếu từ đâu? | Gateway, trace và bản ghi đơn hàng |
| Chủ sở hữu | Ai duyệt thay đổi quy tắc? | Nhóm sở hữu dịch vụ và SRE |

Ví dụ cấu hình giả định:

~~~yaml
sli:
  name: successful_checkout
  unit: logical_transaction
  eligible_when: valid_request_accepted
  good_when:
    - order_state_is_valid
    - payment_state_is_resolved
    - completion_latency_lte_2s
  window:
    type: rolling
    duration: 30d
    assignment_timestamp: request_accepted_at
  counting:
    retries: one_logical_transaction
    deduplicate_by: transaction_id
  exclusions:
    - invalid_request_by_api_contract
    - controlled_synthetic_probe
  late_events:
    use_event_time: true
    reporting_watermark: defined_by_pipeline
  missing_telemetry: unknown_and_alert
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc của một công cụ. Các giá trị như thời gian chờ dữ liệu muộn, ngưỡng latency và loại trừ phải được quyết định theo hệ thống thực tế. Đặc biệt, không nên dùng một trường loại trừ chung chung như external_error nếu nó có thể xóa khỏi mẫu số các giao dịch thất bại do phụ thuộc.

## 10. Quy trình xác minh phép đo trước khi dùng cho SLO

Một đặc tả tốt vẫn cần được kiểm chứng bằng dữ liệu. Có thể kiểm tra theo trình tự:

1. **Tạo bộ sự kiện chuẩn:** chuẩn bị các trường hợp thành công, timeout, lỗi server, request không hợp lệ, retry, hủy, duplicate và trạng thái chưa xác định.
2. **Tính kết quả kỳ vọng bằng tay:** ghi rõ sự kiện nào thuộc mẫu số, sự kiện nào tốt/xấu và cửa sổ nào nhận sự kiện.
3. **Chạy pipeline đo:** đưa bộ sự kiện qua hệ thống metrics hoặc báo cáo đang dùng.
4. **Đối chiếu:** so sánh số sự kiện đầu vào, số tốt, số xấu, số bị loại và số unknown với kết quả tính tay.
5. **Thử dữ liệu đến muộn:** gửi sự kiện sau khi cửa sổ đã tổng hợp và xác nhận quy tắc cập nhật hoặc khóa kỳ.
6. **Thử dữ liệu trùng:** gửi lại cùng event ID và xác nhận không làm tăng mẫu số hai lần.
7. **Thử thiếu telemetry:** ngắt một nguồn và xác nhận dashboard thể hiện thiếu dữ liệu, không tăng SLI giả tạo.
8. **Thử nhiều mức tải:** lặp lại với lưu lượng thấp và cao để xác nhận cách tổng hợp có trọng số đúng.
9. **Lưu đặc tả và bằng chứng:** ghi phiên bản định nghĩa, truy vấn, bộ dữ liệu, kết quả đối chiếu và người phê duyệt.

### Ví dụ bộ sự kiện cho checkout

| ID giao dịch | Tình huống | Có trong mẫu số? | Kết quả SLI đầu cuối |
|---|---|---:|---|
| TX-01 | Đơn hàng và thanh toán hoàn tất đúng hạn | Có | Tốt |
| TX-02 | Timeout trước khi xác định được trạng thái thanh toán | Có | Xấu hoặc chưa xác định theo quy tắc đã công bố; cần đối soát |
| TX-03 | Request thiếu trường bắt buộc và bị validation từ chối | Không, nếu SLI chỉ áp dụng cho request hợp lệ | Loại trừ có lý do |
| TX-04 | Phụ thuộc tồn kho trả lỗi 5xx | Có | Xấu |
| TX-05 | Client retry cùng idempotency key và nhận lại kết quả đã commit | Một giao dịch logic | Đánh giá kết quả cuối và latency toàn giao dịch |
| TX-06 | Synthetic probe chạy theo lịch | Không trong SLI traffic thật; có SLI probe riêng | Báo cáo riêng |
| TX-07 | Không có telemetry từ node phục vụ | Không tự phân loại là tốt | Unknown, điều tra độ đầy đủ dữ liệu |

Trạng thái unknown cần được quản lý rõ. Với SLO, tổ chức có thể quy định cách xử lý unknown trong báo cáo và cảnh báo, nhưng không nên âm thầm bỏ chúng. Nếu lượng unknown vượt ngưỡng, phép đo có thể không đủ tin cậy để kết luận SLO đạt.

## 11. Áp dụng trong kiểm thử chạy dài hạn và fault injection

Trong soak test, cửa sổ đo cần đủ dài để phát hiện xu hướng rò rỉ tài nguyên, hàng đợi tăng dần hoặc suy giảm theo chu kỳ. Nên lưu số liệu theo các khoảng con và tổng hợp theo cửa sổ đã định nghĩa. Nếu chỉ lấy một snapshot ở cuối bài test, nhóm có thể bỏ lỡ thời điểm SLI bắt đầu suy giảm.

Trong fault injection, phải ghi rõ mốc bắt đầu tạo lỗi, mốc kết thúc lỗi và mốc hệ thống phục hồi. Có thể phân tích riêng:

- Cửa sổ baseline trước khi tạo lỗi.
- Cửa sổ đang chịu lỗi.
- Cửa sổ phục hồi và xả hàng đợi.
- Cửa sổ hậu kiểm để xác nhận dữ liệu hội tụ.

Không nên gộp tất cả thành một tỷ lệ duy nhất nếu mục tiêu là hiểu tác động của từng giai đoạn. SLI toàn cửa sổ vẫn hữu ích để tính mức ảnh hưởng tổng thể, nhưng cần báo cáo lát cắt theo giai đoạn để giải thích kết quả.

Ví dụ, nếu một bài thử kéo dài 60 phút và fault injection diễn ra trong 5 phút, SLI toàn bài có thể vẫn cao do 55 phút còn lại bình thường. Báo cáo cần nêu SLI trong 5 phút chịu lỗi, số giao dịch bị ảnh hưởng, thời gian phát hiện và thời gian phục hồi. Nếu SLO dài hạn được đo trên cửa sổ 30 ngày, bài test 60 phút không thể tự chứng minh mục tiêu 30 ngày; nó chỉ cung cấp bằng chứng về hành vi trong kịch bản.

Với failover, nên xác định sự kiện được tính là tốt khi chức năng thực sự trở lại theo hợp đồng. Việc tiến trình mới khởi động hoặc health check chuyển sang xanh không đủ nếu request vẫn lỗi, dữ liệu chưa đồng bộ hoặc hàng đợi chưa xử lý được.

## 12. Các lỗi thiết kế phép đo cần tránh

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Đổi cửa sổ sau khi thấy kết quả | Làm mất khả năng so sánh và có thể che sự cố | Phiên bản hóa định nghĩa, nêu ngày hiệu lực |
| Lấy trung bình các tỷ lệ theo phút | Bỏ qua khác biệt lưu lượng | Cộng tổng good và eligible trước khi chia |
| Đếm retry như giao dịch mới | Làm sai mẫu số ở cấp người dùng | Ghép attempt theo request logic hoặc transaction ID |
| Loại lỗi từ phụ thuộc | Che ảnh hưởng thực tế đến người dùng | Giữ trong SLI đầu cuối, phân loại nguyên nhân riêng |
| Xem dữ liệu thiếu là thành công | Tạo SLI cao giả tạo | Đánh dấu unknown và theo dõi telemetry completeness |
| Không quy định múi giờ và biên cửa sổ | Sự kiện có thể bị đếm trùng hoặc bỏ sót | Dùng timestamp và quy tắc biên thống nhất |
| Chỉ báo cáo tỷ lệ tổng | Che vấn đề ở vùng hoặc tenant nhỏ | Báo cáo thêm các lát cắt quan trọng |
| Loại bảo trì sau sự cố | Biến ngoại lệ thành cách né vi phạm | Chỉ áp dụng ngoại lệ được thỏa thuận trước |
| Gộp request và giao dịch | Đơn vị đo không còn nhất quán | Chọn đúng đơn vị theo cam kết |
| Chốt báo cáo trước khi dữ liệu đến đủ | SLI thay đổi không kiểm soát | Quy định watermark và thời điểm khóa số liệu |

## 13. Checklist trước khi công bố SLI/SLO

- [ ] Đã chọn đơn vị đo phù hợp: request, giao dịch, sự kiện, probe hoặc thời gian.
- [ ] Đã định nghĩa chính xác thời điểm đưa đơn vị vào mẫu số.
- [ ] Sự kiện tốt, sự kiện xấu và trạng thái chưa xác định có quy tắc rõ.
- [ ] Cửa sổ lịch hoặc cửa sổ trượt, độ dài và mốc biên đã được công bố.
- [ ] Múi giờ, event time, ingestion time và cách xử lý đồng hồ lệch đã rõ.
- [ ] Request logic được phân biệt với attempt và retry.
- [ ] Sự kiện trùng được nhận diện bằng ID ổn định.
- [ ] Danh sách loại trừ có lý do, tín hiệu nhận diện và chủ sở hữu.
- [ ] Lỗi phụ thuộc vẫn được phản ánh trong SLI đầu cuối khi ảnh hưởng người dùng.
- [ ] Số sự kiện bị loại và unknown được báo cáo riêng.
- [ ] Dữ liệu muộn, dữ liệu thiếu và cửa sổ không có traffic có cách xử lý.
- [ ] Tổng hợp tỷ lệ có trọng số đúng; phân vị được tính từ phân phối phù hợp.
- [ ] Bộ sự kiện chuẩn đã xác minh kết quả của pipeline đo.
- [ ] Định nghĩa SLI/SLO có phiên bản và lịch sử thay đổi.

Một SLI đáng tin cậy phụ thuộc vào cách xác định thời gian, đơn vị đo và mẫu số. Cửa sổ cho biết khi nào chất lượng được đánh giá; mẫu số cho biết những sự kiện nào phải chịu trách nhiệm trong phép đo; quy tắc loại trừ xác định ranh giới hợp lệ của cam kết. Khi ba phần này được định nghĩa trước, kiểm thử độ tin cậy có thể so sánh kết quả giữa baseline, giai đoạn lỗi và phục hồi, đồng thời cung cấp bằng chứng đủ rõ để đánh giá SLO.
