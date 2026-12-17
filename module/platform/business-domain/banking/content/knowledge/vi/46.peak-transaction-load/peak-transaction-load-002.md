# Thời gian chấp nhận lệnh và thời gian xác nhận kết quả khách hàng cần

Khi giao dịch ngân hàng tăng đột biến, khách hàng cần biết ngân hàng đã nhận lệnh, lệnh có đủ điều kiện để xử lý hay chưa và tiền đã đến trạng thái cuối cùng nào. Ba câu trả lời này không nhất thiết xuất hiện cùng một thời điểm. Phản hồi nhanh rằng hệ thống đã nhận yêu cầu không có nghĩa lệnh đã được chấp nhận; lệnh được chấp nhận để xử lý cũng chưa chắc đã quyết toán thành công.

Ngân hàng cần xác định riêng thời gian phản hồi tiếp nhận, thời gian ra quyết định chấp nhận/từ chối, thời gian thực hiện ghi sổ và thời gian xác nhận kết quả cuối. Mỗi loại giao dịch có đặc tính khác nhau: chuyển khoản nội bộ có thể hoàn tất trong một giao dịch ghi sổ; chuyển tiền tức thời liên ngân hàng phụ thuộc phản hồi của hệ thống thanh toán; lệnh batch có thể chỉ có kết quả cuối sau giờ xử lý; thanh toán quốc tế có thể đi qua nhiều ngân hàng trung gian.

Ví dụ, khách hàng gửi lệnh chuyển 20 triệu VND. Ngân hàng phản hồi đã tiếp nhận sau 0,5 giây. Sau kiểm tra số dư, quyền và hạn mức, ngân hàng chấp nhận lệnh và giữ tiền. Hệ thống thanh toán liên ngân hàng chưa trả kết quả cuối nên trạng thái khách hàng nhìn thấy phải là đang xử lý. Chỉ khi có xác nhận quyết toán phù hợp, ngân hàng mới thông báo thành công. Nếu timeout xảy ra sau khi ngân hàng đã ghi Nợ hoặc đã gửi lệnh ra ngoài, khách hàng không được khuyến khích tạo lệnh mới để thay thế khi trạng thái cũ chưa rõ.

Bài học tập trung vào kỳ vọng thời gian trong nghiệp vụ ngân hàng, cách định nghĩa SLA theo từng giai đoạn và từng kênh, cách công bố trạng thái cho khách hàng, và yêu cầu giữ đúng số dư, hạn mức, bút toán trong giờ cao điểm. Các con số minh họa trong bài là mục tiêu tham khảo để thiết kế và thương lượng dịch vụ; ngân hàng phải xác lập mục tiêu thực tế theo hệ thống thanh toán, hợp đồng, quy định và năng lực vận hành của mình.

## 1. Khách hàng cần hai câu trả lời khác nhau

Ngay sau khi gửi lệnh, khách hàng cần biết ngân hàng có nhận được yêu cầu hay không. Sau đó, khách hàng cần biết lệnh có được thực hiện thành công hay không. Hai nhu cầu này phải được đo và hiển thị riêng.

| Câu hỏi của khách hàng | Thông tin ngân hàng cần trả lời | Mốc thời gian |
|---|---|---|
| Ngân hàng có nhận được yêu cầu của tôi không? | Đã nhận, mã tham chiếu, thời điểm nhận | Phản hồi tiếp nhận |
| Lệnh có hợp lệ và được nhận xử lý không? | Được chấp nhận hoặc bị từ chối, lý do phù hợp | Quyết định chấp nhận |
| Tiền đã bị giữ hoặc ghi Nợ chưa? | Số tiền giữ, số tiền đã ghi Nợ, số dư khả dụng | Cập nhật số dư |
| Tiền đã đến người nhận chưa? | Đang xử lý, đã quyết toán, thất bại hoặc hoàn | Xác nhận kết quả cuối |
| Nếu chưa có kết quả thì khi nào có cập nhật tiếp? | Trạng thái hiện tại, thời điểm cập nhật tiếp theo hoặc cách tra cứu | Thông báo tiến độ |

Phản hồi tiếp nhận giúp khách hàng không phải gửi lại yêu cầu chỉ vì chưa thấy phản hồi. Quyết định chấp nhận cho biết ngân hàng đã kiểm tra và nhận trách nhiệm xử lý lệnh trong phạm vi đã công bố. Xác nhận cuối cho biết giao dịch đã đạt trạng thái kết thúc nào.

Không gộp các mốc thành một thông báo “thành công” duy nhất. Nếu ngân hàng chỉ xác nhận đã nhận lệnh nhưng giao diện hiển thị thành công, khách hàng có thể giao hàng, ghi nhận công nợ hoặc lập lệnh tiếp theo dựa trên một kết quả chưa xảy ra.

## 2. Phân biệt các mốc xử lý giao dịch

Một lệnh thanh toán thường đi qua nhiều bước. Tên trạng thái có thể khác nhau giữa các ngân hàng, nhưng ý nghĩa nghiệp vụ cần nhất quán.

| Mốc | Ý nghĩa | Bằng chứng nghiệp vụ |
|---|---|---|
| Tiếp nhận yêu cầu | Ngân hàng đã nhận thông điệp và cấp mã tham chiếu | Mã yêu cầu, thời điểm nhận |
| Kiểm tra | Kiểm tra định dạng, tài khoản, quyền, số dư, hạn mức, người nhận và điều kiện sản phẩm | Kết quả từng kiểm tra |
| Chấp nhận tại ngân hàng | Ngân hàng xác nhận lệnh đủ điều kiện và đưa vào luồng xử lý | Trạng thái accepted, thời điểm và nội dung lệnh được chấp nhận |
| Giữ tiền/chiếm hạn mức | Dành trước tiền hoặc hạn mức để tránh sử dụng trùng | Mã hold, số tiền và thời hạn |
| Ghi sổ | Ghi nhận Nợ/Có trên sổ chi tiết và GL theo quy tắc | Mã bút toán, ngày hạch toán |
| Gửi ra hệ thống thanh toán | Chuyển chỉ thị đến clearing, mạng thẻ hoặc ngân hàng nhận | Mã tham chiếu ngoài |
| Xác nhận từ hệ thống ngoài | Nhận thông báo tiếp nhận, từ chối hoặc trạng thái xử lý | Mã phản hồi và trạng thái |
| Quyết toán | Nghĩa vụ thanh toán được hoàn tất theo quy tắc của kênh | Bằng chứng settlement |
| Xác nhận khách hàng | Ngân hàng thông báo trạng thái cuối hoặc trạng thái đang chờ | Thông báo có mã giao dịch và thời điểm |

### 2.1. Tiếp nhận không đồng nghĩa chấp nhận

Tiếp nhận là xác nhận thông điệp đã đến ngân hàng và được cấp mã theo dõi. Ở thời điểm này, ngân hàng có thể chưa kiểm tra xong số dư, quyền, hạn mức hoặc thông tin người nhận. Phản hồi cần ghi rõ lệnh đang được kiểm tra.

Ví dụ: ngân hàng nhận được lệnh lúc 10:00:00.200 và trả mã tham chiếu lúc 10:00:00.500. Việc trả mã tham chiếu không được hiểu là tài khoản đã bị trừ tiền hoặc người nhận chắc chắn sẽ nhận tiền.

### 2.2. Chấp nhận tại ngân hàng không đồng nghĩa quyết toán

Chấp nhận tại ngân hàng nghĩa là lệnh vượt qua các kiểm tra nghiệp vụ và được nhận xử lý theo điều kiện đã công bố. Tùy sản phẩm, ngân hàng có thể giữ tiền ngay, ghi Nợ ngay hoặc chỉ ghi nhận cam kết xử lý trước khi gửi ra hệ thống ngoài.

Đối với chuyển tiền liên ngân hàng, ngân hàng gửi có thể chấp nhận lệnh nhưng hệ thống thanh toán hoặc ngân hàng nhận vẫn có thể từ chối sau đó. Trạng thái phải thể hiện rõ đang xử lý, chưa có kết quả cuối.

### 2.3. Ghi Nợ không đồng nghĩa người nhận đã được ghi Có

Ghi Nợ tài khoản nguồn là một sự kiện kế toán của ngân hàng gửi. Người nhận có thể chưa được ghi Có vì lệnh còn ở clearing, ngân hàng nhận đang kiểm tra hoặc có lỗi định tuyến. Ngân hàng phải theo dõi khoản phải trả/clearing và trạng thái ngoài, không dùng sự kiện ghi Nợ nguồn để kết luận đã thanh toán xong.

### 2.4. Thông báo đã gửi không đồng nghĩa khách hàng đã nhận được

Ngân hàng có thể đã phát thông báo qua ứng dụng, SMS hoặc email nhưng kênh thông báo bị chậm hoặc lỗi. Trạng thái giao dịch phải được lưu độc lập với trạng thái gửi thông báo. Khách hàng cần có cách truy vấn trạng thái hiện tại bằng mã giao dịch ngay cả khi push notification bị thất lạc.

## 3. Mô hình trạng thái khách hàng cần nhìn thấy

Trạng thái phải diễn tả đúng điều ngân hàng đã xác minh. Một mô hình tham khảo:

| Trạng thái hiển thị | Ý nghĩa | Thông tin nên hiển thị |
|---|---|---|
| Đã tiếp nhận | Ngân hàng đã nhận yêu cầu, đang kiểm tra | Mã tham chiếu, thời điểm nhận |
| Đang kiểm tra | Đang kiểm tra quyền, số dư, hạn mức hoặc người nhận | Chưa kết luận giao dịch thành công |
| Đã chấp nhận | Lệnh đủ điều kiện và được đưa vào xử lý | Số tiền được chấp nhận, khoản giữ/ghi Nợ nếu có |
| Đang xử lý | Đã gửi hoặc đang chờ hệ thống thanh toán xử lý | Kênh, mã tham chiếu, thời điểm cập nhật |
| Chờ xác nhận | Chưa nhận được kết quả cuối từ hệ thống ngoài | Thông báo không gửi lệnh mới; cách tra cứu |
| Thành công | Đã có bằng chứng hoàn tất theo định nghĩa của sản phẩm | Số tiền, người nhận, thời điểm, mã giao dịch |
| Thất bại | Có kết quả thất bại cuối cùng | Lý do có thể công bố, trạng thái tiền giữ/hoàn |
| Đang hoàn tiền | Giao dịch thất bại/được hoàn nhưng tiền chưa được ghi Có lại | Số tiền đang hoàn, mốc cập nhật tiếp |
| Đã hoàn tiền | Tiền đã được ghi Có lại hoặc xử lý hoàn tất theo chính sách | Số tiền, thời điểm và tham chiếu hoàn |

Trạng thái nội bộ có thể chi tiết hơn trạng thái hiển thị. Ví dụ ngân hàng có thể có trạng thái chờ gửi, đã gửi, đối tác đã nhận, chờ clearing và đang tra soát. Tuy nhiên, không được làm mất ý nghĩa đối với khách hàng khi rút gọn trạng thái.

### 3.1. Quy tắc chuyển trạng thái

- Trạng thái chỉ được tiến lên khi có sự kiện hoặc bằng chứng tương ứng.
- Timeout không tự động chuyển lệnh thành thất bại.
- Không có phản hồi từ hệ thống ngoài không phải bằng chứng giao dịch thất bại.
- Một lệnh đã ghi Nợ không được quay về trạng thái chưa gửi chỉ vì giao diện mất kết nối.
- Thành công và thất bại là kết quả cuối; nếu có hoàn tiền sau thành công, cần ghi nhận sự kiện hoàn riêng và liên kết lệnh gốc.
- Mỗi lần đổi trạng thái phải lưu thời điểm, nguồn sự kiện và mã tham chiếu.

## 4. Kỳ vọng thời gian theo loại giao dịch

Không thể đặt một SLA duy nhất cho mọi giao dịch. Mức độ hoàn tất phụ thuộc vào việc giao dịch chỉ nằm trong ngân hàng, đi qua hệ thống thanh toán tức thời, xử lý theo lô hay qua nhiều ngân hàng trung gian.

| Loại giao dịch | Phản hồi tiếp nhận/chấp nhận | Xác nhận kết quả cuối | Điều khách hàng cần biết |
|---|---|---|---|
| Truy vấn số dư | Phản hồi nhanh sau khi xác thực và đọc dữ liệu | Kết quả ngay tại thời điểm truy vấn | Thời điểm số dư và loại số dư đang hiển thị |
| Chuyển khoản nội bộ | Sau kiểm tra tài khoản, quyền, số dư và hạn mức | Sau khi ghi Nợ/Có hai tài khoản thành công | Thành công chỉ khi cả hai phía được ghi nhận nhất quán |
| Chuyển tiền liên ngân hàng tức thời | Trả mã nhận và quyết định chấp nhận nhanh | Theo phản hồi của mạng thanh toán/ngân hàng nhận | Đã chấp nhận không đồng nghĩa người nhận đã được ghi Có |
| Chuyển tiền liên ngân hàng theo lô | Nhận lệnh và xác nhận đủ điều kiện trước giờ cắt | Theo chu kỳ clearing/settlement | Hiển thị ngày dự kiến và giờ cắt |
| Thanh toán hóa đơn/thu hộ | Xác nhận đã nhận và kiểm tra mã hóa đơn | Theo xác nhận của đơn vị thu hộ | Phân biệt đã gửi yêu cầu với đơn vị thu hộ đã ghi nhận |
| Thanh toán thẻ | Phản hồi cấp phép nhanh tại điểm bán | Quyết toán/clearing có thể diễn ra sau | Phân biệt giao dịch được cấp phép với giao dịch đã quyết toán |
| Giải ngân khoản vay | Xác nhận hồ sơ và điều kiện giải ngân | Sau khi ghi nhận khoản vay và chuyển tiền theo chỉ thị | Nêu rõ số tiền được duyệt, số tiền thực giải ngân và tài khoản nhận |
| Thu nợ tự động | Xác nhận đã nhận yêu cầu/đến lịch thu | Sau khi kiểm tra số dư và ghi nhận phân bổ gốc, lãi, phí | Nếu thu một phần, nêu số đã thu và nghĩa vụ còn lại |
| Chuyển tiền quốc tế | Xác nhận lệnh được nhận và đủ thông tin | Phụ thuộc ngân hàng trung gian, giờ cắt và kiểm tra của ngân hàng nhận | Cung cấp trạng thái trung gian, mã tham chiếu và mốc cập nhật |

### 4.1. Chuyển khoản nội bộ

Chuyển khoản giữa hai tài khoản trong cùng ngân hàng thường có thể hoàn tất trong một giao dịch ghi sổ nhất quán. Khi khách hàng nhìn thấy thành công, ngân hàng phải bảo đảm:

- Tài khoản nguồn đã ghi Nợ đúng số tiền.
- Tài khoản đích đã ghi Có đúng số tiền.
- Phí được ghi nhận riêng theo biểu phí.
- Hai chân bút toán cân và cùng tham chiếu.
- Số dư khả dụng của cả hai tài khoản đã được cập nhật.

Nếu một chân ghi sổ thành công còn chân kia lỗi, giao dịch không được hiển thị thành công. Ngân hàng phải khôi phục trạng thái nhất quán bằng cơ chế xử lý lỗi và đối soát.

### 4.2. Chuyển tiền tức thời liên ngân hàng

Khách hàng thường kỳ vọng phản hồi nhanh, nhưng thời gian cuối còn phụ thuộc hệ thống thanh toán và ngân hàng nhận. Cần tách:

- Ngân hàng đã tiếp nhận yêu cầu.
- Ngân hàng đã chấp nhận và giữ/ghi Nợ nguồn.
- Hệ thống thanh toán đã nhận thông điệp.
- Ngân hàng nhận đã phản hồi.
- Tiền đã được quyết toán hoặc ghi Có theo bằng chứng của kênh.

Nếu hệ thống ngoài chưa trả kết quả, trạng thái phù hợp là đang xử lý/chờ xác nhận. Ngân hàng nên công bố mốc cập nhật tiếp theo và hướng dẫn tra cứu, thay vì hứa chắc thời điểm tiền đến nếu không kiểm soát được ngân hàng nhận.

### 4.3. Chuyển tiền theo lô

Đối với lệnh batch, khách hàng cần biết:

- Lệnh được tiếp nhận trước hay sau giờ cắt.
- File có đủ điều kiện xử lý hay bị từ chối toàn bộ.
- Các dòng được chấp nhận và các dòng lỗi.
- Tổng số tiền được chấp nhận.
- Thời điểm dự kiến gửi batch và thời điểm dự kiến có kết quả.
- Cách xử lý dòng bị từ chối hoặc chưa có kết quả.

Không trả một trạng thái thành công chung cho cả file nếu chỉ một phần dòng được xử lý. Báo cáo phải tách kết quả theo từng dòng và tổng hợp số tiền đã thành công, thất bại, đang chờ.

### 4.4. Thanh toán thẻ

Cấp phép thẻ và quyết toán thẻ là hai giai đoạn khác nhau. Giao dịch được cấp phép có thể tạo khoản giữ trên tài khoản/thẻ, nhưng số tiền cuối cùng có thể thay đổi khi đơn vị chấp nhận thẻ gửi clearing, ví dụ tiền tip hoặc điều chỉnh theo quy tắc ngành hàng. Khách hàng cần thấy khoản đang giữ và giao dịch đã ghi sổ riêng.

### 4.5. Chuyển tiền quốc tế

Thời gian xử lý phụ thuộc đồng tiền, ngân hàng trung gian, quốc gia, ngày làm việc, giờ cắt và kiểm tra tuân thủ. Ngân hàng nên công bố thời gian dự kiến theo tuyến và loại dịch vụ, đồng thời cập nhật khi có trạng thái mới. Không dùng thời gian phản hồi của ngân hàng gửi để cam kết chắc chắn thời điểm ghi Có tại ngân hàng nhận.

## 5. Định nghĩa SLA và cách đo

SLA phải đo một sự kiện có ý nghĩa nghiệp vụ, không chỉ đo thời gian phản hồi của giao diện hoặc API. Cần thống nhất điểm bắt đầu, điểm kết thúc, đồng hồ thời gian, phạm vi giao dịch và điều kiện loại trừ.

### 5.1. Các chỉ số thời gian

| Chỉ số | Cách hiểu | Mục đích |
|---|---|---|
| Thời gian tiếp nhận | Từ lúc ngân hàng nhận đủ yêu cầu đến phản hồi có mã tham chiếu | Biết hệ thống có nhận được lệnh |
| Thời gian quyết định | Từ lúc nhận đủ dữ liệu đến chấp nhận/từ chối nghiệp vụ | Đo tốc độ kiểm tra quyền, số dư, hạn mức |
| Thời gian giữ/ghi sổ | Từ quyết định chấp nhận đến khi hold hoặc bút toán có hiệu lực | Đo tác động tài chính của lệnh |
| Thời gian gửi kênh ngoài | Từ khi đủ điều kiện gửi đến khi hệ thống ngoài nhận | Đo độ trễ giao tiếp thanh toán |
| Thời gian xác nhận cuối | Từ khi ngân hàng nhận yêu cầu đến khi có kết quả cuối đã xác minh | Đo trải nghiệm hoàn tất của khách hàng |
| Thời gian cập nhật trạng thái | Từ khi có sự kiện mới đến khi khách hàng có thể xem trạng thái đó | Đo độ trễ thông tin |
| Thời gian xử lý ngoại lệ | Từ khi giao dịch chuyển sang pending/unknown đến khi được giải quyết | Đo chất lượng tra soát |

### 5.2. Điểm bắt đầu và kết thúc

Đối với giao dịch số, có thể chọn thời điểm ngân hàng nhận đủ thông điệp hợp lệ tại biên hệ thống làm mốc bắt đầu. Không dùng thời điểm người dùng bấm nút trên thiết bị làm mốc SLA của ngân hàng nếu mạng Internet hoặc thiết bị chưa chuyển được yêu cầu đến ngân hàng; tuy nhiên, trải nghiệm đầu cuối vẫn nên đo riêng từ thao tác khách hàng nếu có khả năng quan sát.

Điểm kết thúc phải phụ thuộc loại chỉ số:

- Tiếp nhận kết thúc khi ngân hàng trả mã tham chiếu.
- Quyết định kết thúc khi có kết quả chấp nhận/từ chối.
- Ghi sổ kết thúc khi số dư sổ cái và sổ chi tiết được cập nhật.
- Xác nhận cuối kết thúc khi có trạng thái cuối đáng tin cậy theo kênh.
- Cập nhật trạng thái kết thúc khi trạng thái mới có thể được khách hàng truy vấn.

Không dừng đồng hồ xác nhận cuối ở thời điểm ngân hàng gửi lệnh ra ngoài nếu khách hàng vẫn chưa biết kết quả.

### 5.3. Phân vị p50, p95 và p99

Thời gian trung bình có thể che khuất nhóm khách hàng phải chờ lâu. Cần theo dõi phân vị:

- p50: một nửa giao dịch có thời gian bằng hoặc nhanh hơn mức này.
- p95: 95% giao dịch hoàn tất trong hoặc nhanh hơn mức này; 5% chậm hơn.
- p99: 99% giao dịch hoàn tất trong hoặc nhanh hơn mức này; 1% chậm hơn.

Đối với giờ cao điểm, p95/p99 thường cho thấy trải nghiệm xấu trước khi giá trị trung bình thay đổi rõ. Cần báo cáo theo loại giao dịch, kênh, đồng tiền, đối tác và khoảng thời gian; không gộp giao dịch nội bộ vài giây với thanh toán quốc tế nhiều ngày thành một con số chung.

### 5.4. Tỷ lệ đúng hạn và tỷ lệ kết quả chưa rõ

Ngoài thời gian, cần đo:

- Tỷ lệ quyết định chấp nhận/từ chối trong SLA.
- Tỷ lệ giao dịch có kết quả cuối trong thời gian công bố.
- Tỷ lệ giao dịch pending/unknown quá SLA.
- Tỷ lệ timeout theo bước: tiếp nhận, kiểm tra, ghi sổ, gửi kênh ngoài, nhận phản hồi.
- Tỷ lệ retry và tỷ lệ retry dẫn đến xử lý trùng.
- Tỷ lệ giao dịch phải tra soát thủ công.
- Tỷ lệ giao dịch bị đảo/hoàn sau khi đã thông báo thành công.

Tỷ lệ thành công phải được định nghĩa theo giao dịch hợp lệ và trạng thái cuối, không phải tỷ lệ API trả HTTP thành công hoặc tỷ lệ hệ thống nhận thông điệp.

## 6. Mục tiêu thời gian tham khảo theo giai đoạn

Các giá trị dưới đây chỉ là ví dụ để thiết kế mục tiêu nội bộ cho một dịch vụ ngân hàng số. Chúng không phải chuẩn bắt buộc chung và không thay thế SLA của hệ thống thanh toán hoặc thỏa thuận với đối tác.

| Giai đoạn | Mục tiêu minh họa | Điều kiện |
|---|---|---|
| Phản hồi tiếp nhận yêu cầu số | p95 không quá 1 giây; p99 không quá 3 giây | Yêu cầu hợp lệ ở biên ngân hàng, đã cấp mã tham chiếu |
| Quyết định sơ bộ tại ngân hàng | p95 không quá 3 giây; p99 không quá 5 giây | Có đủ dữ liệu để kiểm tra tài khoản, quyền, số dư và hạn mức |
| Chuyển khoản nội bộ hoàn tất | p95 không quá 5 giây; p99 không quá 15 giây | Ghi Nợ/Có hai tài khoản hoàn tất nhất quán |
| Gửi yêu cầu sang kênh ngoài | p95 không quá 3 giây sau khi lệnh đủ điều kiện | Kết quả gửi chỉ chứng minh kênh nhận thông điệp |
| Cập nhật trạng thái cho khách hàng | p95 không quá 2 giây sau khi có sự kiện trạng thái | Kênh thông báo/truy vấn hoạt động |
| Xử lý giao dịch pending | Cập nhật tiến độ theo SLA riêng của từng kênh | Có mã tham chiếu và lịch tra cứu |

Ngân hàng có thể đặt mục tiêu khác theo năng lực và loại giao dịch. Với thanh toán liên ngân hàng, batch, thẻ và quốc tế, thời gian xác nhận cuối cần lấy theo quy tắc của mạng thanh toán/đối tác và công bố khoảng thời gian thực tế. Không gán một con số vài giây cho kết quả mà ngân hàng không kiểm soát.

### 6.1. Ví dụ công bố mục tiêu cho khách hàng

Một ngân hàng có thể diễn đạt:

- “Chúng tôi sẽ xác nhận đã nhận yêu cầu ngay sau khi hệ thống cấp mã giao dịch.”
- “Kết quả kiểm tra và chấp nhận lệnh thường có trong vài giây.”
- “Chuyển khoản nội bộ được cập nhật ngay sau khi hai tài khoản ghi sổ thành công.”
- “Chuyển tiền liên ngân hàng đang xử lý sẽ được cập nhật theo phản hồi của hệ thống thanh toán. Vui lòng dùng mã giao dịch để tra cứu và không tạo lệnh mới khi chưa rõ kết quả.”
- “Lệnh thanh toán theo lô được xử lý theo giờ cắt đã công bố; kết quả có thể khác nhau giữa các dòng.”

Các câu này mô tả sự kiện và kỳ vọng, không cam kết kết quả cuối trước khi có bằng chứng.

## 7. Điều kiện để chấp nhận lệnh

Chấp nhận nghiệp vụ cần dựa trên dữ liệu và kiểm soát đã được xác minh. Ngân hàng phải xác định rõ điều kiện nào được kiểm tra trước khi trả trạng thái accepted.

Thông thường gồm:

- Tài khoản nguồn đang hoạt động và được phép thực hiện loại giao dịch.
- Người lập/người ký có quyền và ủy quyền còn hiệu lực.
- Nội dung lệnh đủ trường bắt buộc và đúng định dạng.
- Người thụ hưởng và tuyến thanh toán vượt qua các kiểm tra cần thiết.
- Số dư khả dụng đủ cho số tiền, phí và khoản dự phòng cần giữ.
- Hạn mức theo giao dịch/ngày/tài khoản/pháp nhân/người dùng/kênh còn đủ.
- Không vi phạm hạn chế, phong tỏa hoặc điều kiện hợp đồng.
- Lệnh không phải bản gửi lại đã được xử lý trước đó.
- Ngày giá trị, giờ cắt và trạng thái hệ thống thanh toán cho phép tiếp nhận.

### 7.1. Chấp nhận phải gắn với quyết định về số dư

Nếu ngân hàng thông báo lệnh đã chấp nhận và cam kết xử lý, cần quy định số tiền được bảo đảm bằng cách nào:

- Tạo hold trên số dư khả dụng.
- Ghi Nợ sổ chi tiết theo quy tắc sản phẩm.
- Chiếm hạn mức thanh toán nếu sản phẩm có hạn mức riêng.
- Hoặc ghi rõ đây chỉ là tiếp nhận kỹ thuật, chưa phải chấp nhận tài chính.

Không để trạng thái accepted mang hai ý nghĩa khác nhau giữa giao diện, vận hành và kế toán. Nếu chỉ mới xếp hàng chờ kiểm tra, trạng thái nên là received/processing thay vì accepted.

### 7.2. Ví dụ kiểm tra số dư và hạn mức

Tài khoản có số dư sổ cái 100 triệu VND, hold đang hiệu lực 20 triệu, số dư khả dụng 80 triệu. Khách hàng gửi lệnh chuyển 70 triệu và phí dự kiến 10.000 đồng.

Nếu ngân hàng chấp nhận lệnh bằng cách giữ đủ số tiền và phí:

| Chỉ tiêu | Trước chấp nhận | Sau chấp nhận |
|---|---:|---:|
| Số dư sổ cái | 100.000.000 | 100.000.000 |
| Hold cũ | 20.000.000 | 20.000.000 |
| Hold mới gồm tiền và phí | 0 | 70.010.000 |
| Số dư khả dụng | 80.000.000 | 9.990.000 |

Số dư sổ cái chưa đổi chỉ vì tạo hold. Khi ghi Nợ, hold được tiêu thụ theo cơ chế sản phẩm để không làm giảm khả dụng hai lần. Nếu lệnh bị từ chối trước khi ghi Nợ, hold mới được giải phóng.

### 7.3. Hai lệnh đồng thời

Tài khoản có 100 triệu VND khả dụng. Hai lệnh độc lập, mỗi lệnh 70 triệu, được gửi gần như đồng thời. Không thể để cả hai cùng đọc số dư cũ 100 triệu rồi cùng được chấp nhận mà không kiểm soát tổng nghĩa vụ.

Ngân hàng cần tuần tự hóa hoặc kiểm soát nguyên tử quyết định số dư:

- Lệnh đầu tiên được chấp nhận và giữ/ghi Nợ 70 triệu.
- Số dư khả dụng còn 30 triệu.
- Lệnh thứ hai được kiểm tra trên số dư mới và bị từ chối hoặc chờ bổ sung tiền theo chính sách.

Nếu hai lệnh là retry cùng một chỉ thị, lần gửi lại phải trả trạng thái lệnh gốc và không chiếm thêm 70 triệu. Nếu hai lệnh là hai chỉ thị hợp lệ riêng, mỗi lệnh có mã và quyết định độc lập.

## 8. Phản hồi khi lệnh bị từ chối

Khách hàng cần biết lệnh bị từ chối trước khi ngân hàng chấp nhận hay thất bại sau khi đã gửi ra hệ thống ngoài. Hai trường hợp có tác động tài chính khác nhau.

### 8.1. Từ chối trước khi chấp nhận

Ví dụ số dư không đủ, người lập không có quyền, tài khoản bị phong tỏa hoặc thông tin bắt buộc không hợp lệ:

- Không ghi Nợ tài khoản khách hàng.
- Không tạo hold mới, hoặc giải phóng hold tạm nếu đã tạo trong bước kiểm tra.
- Không ghi nhận phí thực hiện nếu biểu phí không quy định.
- Trả lý do phù hợp và hướng dẫn sửa dữ liệu nếu được phép.

### 8.2. Thất bại sau khi đã chấp nhận

Nếu lệnh đã được chấp nhận, giữ tiền hoặc ghi Nợ rồi sau đó hệ thống ngoài từ chối:

- Giữ lịch sử chấp nhận và lần gửi.
- Xác minh tiền có rời tài khoản thanh toán của ngân hàng hay chưa.
- Nếu chưa quyết toán và nghĩa vụ thanh toán bị hủy, giải phóng hold/đảo khoản phải trả và ghi Có lại khách hàng theo quy tắc.
- Nếu tiền đã quyết toán rồi mới hoàn về, ghi nhận chân tiền hoàn và khoản phải trả khách hàng trước khi ghi Có lại.
- Thông báo khách hàng theo trạng thái hoàn tiền thực tế.

Không dùng cùng một bút toán hoàn cho trường hợp bị từ chối trước clearing và trường hợp tiền đã quyết toán rồi mới quay về.

## 9. Thời gian xác nhận kết quả cuối

Xác nhận cuối cần dựa trên định nghĩa thành công của từng sản phẩm.

### 9.1. Chuyển khoản nội bộ

Thành công khi bút toán ghi Nợ tài khoản nguồn và ghi Có tài khoản đích hoàn tất nhất quán. Nếu hệ thống chỉ ghi Nợ nguồn mà chưa ghi Có đích, phải xử lý như giao dịch chưa hoàn tất và đối soát hai chân.

### 9.2. Chuyển tiền liên ngân hàng

Ngân hàng cần xác định sự kiện nào là bằng chứng đủ để thông báo thành công:

- Hệ thống thanh toán xác nhận đã quyết toán.
- Ngân hàng nhận xác nhận ghi Có.
- Hay quy tắc sản phẩm cho phép xác nhận ở một trạng thái khác.

Không đồng nhất “đã nhận thông điệp” với “đã ghi Có người nhận”. Nếu chỉ có xác nhận ngân hàng gửi đã chuyển thông điệp, trạng thái khách hàng phải phản ánh điều đó.

### 9.3. Thanh toán hóa đơn

Thành công khi đơn vị thu hộ/nhà cung cấp xác nhận đã ghi nhận nghĩa vụ của khách hàng theo mã hóa đơn hoặc mã thanh toán. Việc ngân hàng đã ghi Nợ tài khoản khách hàng nhưng chưa có xác nhận đơn vị thu hộ cần được hiển thị là đang xử lý hoặc chờ xác nhận.

### 9.4. Thu nợ

Kết quả cuối phải nêu rõ đã thu bao nhiêu vào gốc, lãi, phí và còn nghĩa vụ nào. Nếu chỉ thu được một phần do số dư không đủ, không thông báo đã tất toán toàn bộ kỳ trả nợ.

### 9.5. Giao dịch thẻ

Trạng thái cấp phép có thể làm giảm số dư khả dụng thông qua hold. Số tiền ghi sổ cuối có thể khác theo clearing. Khách hàng cần phân biệt khoản đang giữ, khoản đã ghi sổ và khoản hold được giải phóng.

## 10. Khi nào phải trả trạng thái pending hoặc unknown

Pending/unknown là trạng thái cần thiết khi ngân hàng chưa có bằng chứng đủ để kết luận thành công hoặc thất bại. Ví dụ:

- Đã gửi lệnh ra hệ thống thanh toán nhưng timeout khi chờ phản hồi.
- Đối tác đã nhận nhưng chưa trả trạng thái cuối.
- Tài khoản nguồn đã ghi Nợ, nhưng clearing chưa xác nhận.
- Giao dịch batch đã được tiếp nhận, nhưng kết quả từng dòng chưa có.
- Kênh thông báo bị lỗi trong khi trạng thái giao dịch đã thay đổi.

### 10.1. Thông tin khách hàng cần thấy

- Mã giao dịch gốc.
- Số tiền và tài khoản nguồn đã che.
- Trạng thái đang xử lý/chờ xác nhận.
- Số tiền đã giữ hoặc đã ghi Nợ nếu có.
- Thời điểm cập nhật gần nhất.
- Thời điểm dự kiến cập nhật tiếp theo hoặc cách tra cứu.
- Hướng dẫn không tạo lệnh mới khi chưa rõ kết quả.
- Kênh hỗ trợ nếu giao dịch vượt thời gian công bố.

### 10.2. Không tự chuyển pending thành thất bại khi timeout

Timeout chỉ cho biết ngân hàng chưa nhận được phản hồi trong thời gian chờ. Lệnh có thể đã được xử lý ở hệ thống ngoài. Nếu tự đánh dấu thất bại và hoàn tiền, trong khi ngân hàng nhận đã ghi Có, ngân hàng có thể tạo ra một khoản thanh toán trùng khi khách hàng thử lại.

Ngân hàng cần tra cứu trạng thái theo mã tham chiếu gốc, đối chiếu clearing, sao kê và phản hồi đối tác. Chỉ cập nhật thất bại/hoàn khi có căn cứ cuối.

## 11. Retry an toàn và hai lệnh hợp lệ

Trong giờ cao điểm, phản hồi có thể chậm khiến khách hàng bấm gửi lại. Ngân hàng phải phân biệt một chỉ thị được gửi lại với hai chỉ thị thanh toán độc lập.

**Retry cùng lệnh:** cùng mã yêu cầu gốc/idempotency key và cùng nội dung đã xác nhận. Lần gửi lại phải tra cứu lệnh gốc, trả trạng thái hiện tại và không tạo thêm hold, ghi Nợ, phí, bút toán GL hoặc thông điệp thanh toán có tác động tài chính mới.

**Hai lệnh hợp lệ:** khách hàng tạo và xác nhận hai chỉ thị riêng, mỗi lệnh có mã riêng. Cùng một tài khoản có thể bị ghi Nợ hai lần nếu cả hai lệnh đều hợp lệ và số dư/hạn mức đủ. Không gộp hai lệnh chỉ vì cùng số tiền, người nhận hoặc thời điểm gần nhau.

| Dấu hiệu | Retry cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Chỉ thị khách hàng | Một chỉ thị gửi lại | Hai chỉ thị riêng được xác nhận |
| Mã yêu cầu gốc | Cùng mã | Hai mã riêng |
| Hold/chiếm hạn mức | Một lần | Mỗi lệnh một lần |
| Ghi Nợ | Một lần cho lệnh gốc | Mỗi lệnh một lần |
| Phí | Một lần theo lệnh gốc | Theo biểu phí từng lệnh |
| Trạng thái | Trả trạng thái của lệnh gốc | Theo dõi hai vòng đời |
| Đối soát | Mọi lần gửi nối về mã gốc | Đối chiếu từng mã lệnh |

Ví dụ tài khoản có 100 triệu VND khả dụng. Lệnh A chuyển 40 triệu đã được chấp nhận và ghi Nợ nhưng ứng dụng timeout. Khách hàng gửi lại A với cùng mã yêu cầu: ngân hàng không được ghi Nợ thêm. Sau đó khách hàng chủ động tạo lệnh B chuyển thêm 40 triệu với xác nhận riêng; nếu đủ điều kiện, B được chấp nhận độc lập. Nếu cả A và B thành công, tổng ghi Nợ là 80 triệu và số dư còn 20 triệu trước phí.

## 12. Bảo đảm số dư và hạn mức trong giờ cao điểm

Thời gian phản hồi thấp không có ý nghĩa nếu ngân hàng chấp nhận lệnh vượt số dư, ghi Nợ trùng hoặc cập nhật sai hạn mức. Trong tải cao, kiểm tra số dư và hạn mức phải nhất quán với quyết định chấp nhận.

### 12.1. Kiểm tra số dư theo một thời điểm nhất quán

Khi nhiều lệnh cùng tác động một tài khoản:

- Tính số dư khả dụng từ số dư đã ghi sổ, hold và hạn chế còn hiệu lực.
- Tính phí và tổng số tiền cần bảo đảm.
- Kiểm tra lệnh đã chấp nhận nhưng chưa ghi sổ có chiếm dụng số dư hay chưa.
- Đảm bảo hai lệnh đồng thời không cùng sử dụng một phần số dư.
- Cập nhật hold hoặc ghi Nợ theo quyết định một cách nguyên tử.

Không được kiểm tra số dư ở một thời điểm rồi trì hoãn tạo hold, khiến lệnh khác sử dụng cùng số tiền trong khoảng trống đó.

### 12.2. Hạn mức

Hạn mức có thể áp dụng theo giao dịch, ngày, tài khoản, khách hàng, pháp nhân, người lập, người duyệt, kênh và đồng tiền. Cần xác định thời điểm chiếm hạn mức:

- Khi lệnh được tạo.
- Khi lệnh được chấp nhận.
- Khi ghi Nợ.
- Khi gửi sang hệ thống thanh toán.
- Khi quyết toán.

Chọn một quy tắc rõ cho từng loại hạn mức. Nếu lệnh pending tiếp tục chiếm hạn mức, trạng thái và báo cáo phải phản ánh phần đã sử dụng/chưa giải phóng. Khi lệnh thất bại cuối, giải phóng đúng phần hạn mức theo chính sách.

### 12.3. Tải tăng và cơ chế bảo vệ

Khi lưu lượng vượt năng lực xử lý:

- Giữ ưu tiên cho kiểm tra số dư, quyền và hạn mức trước khi chấp nhận.
- Có thể giới hạn tốc độ tiếp nhận hoặc xếp hàng, nhưng phải thông báo đúng trạng thái.
- Không nhận lệnh như đã chấp nhận nếu chưa thể bảo đảm giữ tiền/hạn mức theo cam kết.
- Không bỏ qua kiểm tra người nhận, tuân thủ hoặc phong tỏa để giảm độ trễ.
- Tách giao dịch nội bộ, thanh toán tức thời, batch và quốc tế để đo/điều phối phù hợp.
- Theo dõi hàng đợi, tuổi giao dịch pending và số lượng kết quả chưa rõ.

## 13. Thiết kế thông báo theo trạng thái

Thông báo cần ngắn, chính xác và nêu bước tiếp theo.

| Tình huống | Nội dung thông báo nên thể hiện |
|---|---|
| Đã tiếp nhận | Đã nhận yêu cầu, có mã tham chiếu; đang kiểm tra điều kiện |
| Đã chấp nhận | Lệnh được chấp nhận xử lý; nêu số tiền giữ/ghi Nợ nếu có |
| Đang xử lý liên ngân hàng | Đã gửi/đang chờ hệ thống thanh toán; chưa có kết quả cuối |
| Chờ xác nhận do timeout | Chưa xác định kết quả; giữ mã gốc và hướng dẫn tra cứu, không tạo lệnh mới |
| Thành công | Nêu số tiền, người nhận, thời điểm và mã giao dịch |
| Từ chối trước ghi Nợ | Nêu lý do phù hợp; xác nhận chưa ghi Nợ hoặc hold đã giải phóng nếu đúng |
| Thất bại sau ghi Nợ | Nêu trạng thái hoàn tiền; không khẳng định đã hoàn khi chưa ghi Có lại |
| Đã hoàn tiền | Nêu số tiền đã hoàn, thời điểm và tham chiếu |
| Batch xử lý một phần | Nêu số dòng thành công/thất bại/pending và tổng tiền theo từng nhóm |

Nếu thông báo push bị chậm, màn hình lịch sử giao dịch vẫn phải hiển thị trạng thái hiện tại. Khi trạng thái thay đổi, thông báo sau phải tham chiếu cùng mã giao dịch để khách hàng không nhầm là một giao dịch mới.

## 14. Đối soát khi thời gian xác nhận vượt SLA

Khi giao dịch chưa có kết quả cuối trong thời gian công bố, ngân hàng cần kích hoạt tra soát theo mức độ và kênh. Đối soát phải xác định tiền đang ở đâu và bút toán nào đã phát sinh.

Thông tin cần kiểm tra:

- Mã lệnh và mã yêu cầu gốc.
- Nội dung lệnh đã được chấp nhận.
- Thời điểm tiếp nhận, chấp nhận, giữ tiền và ghi Nợ.
- Số dư sổ cái và số dư khả dụng trước/sau.
- Mã hold và số tiền còn giữ.
- Mã bút toán sổ chi tiết và GL.
- Mã clearing/settlement và phản hồi hệ thống ngoài.
- Sao kê tài khoản dự trữ/nostro.
- Trạng thái ngân hàng nhận.
- Lịch sử retry, hủy, hoàn và đảo.

### 14.1. Đã ghi Nợ, clearing chưa xác nhận

Nếu khách hàng đã bị ghi Nợ 20 triệu và ngân hàng đã ghi nhận khoản phải trả thanh toán 20 triệu:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 20.000.000 | |
| Phải trả thanh toán liên ngân hàng | | 20.000.000 |

Khi mở tra soát, khoản phải trả clearing tiếp tục được theo dõi. Không ghi Nợ khách hàng lần hai và không ghi Có hoàn tiền khi chưa có căn cứ giao dịch thất bại/tiền hoàn.

### 14.2. Từ chối trước khi tiền quyết toán

Nếu hệ thống thanh toán xác nhận từ chối cuối và tiền chưa rời tài khoản thanh toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng | 20.000.000 | |
| Tiền gửi khách hàng | | 20.000.000 |

### 14.3. Đã quyết toán rồi mới hoàn

Nếu tiền đã quyết toán ra ngoài và sau đó được hoàn về, cần ghi nhận tiền hoàn về và khoản phải trả khách hàng, sau đó ghi Có lại tiền gửi khách hàng. Không dùng bút toán từ chối trước quyết toán cho tình huống hoàn sau quyết toán.

### 14.4. Retry sau khi vượt SLA

Vượt SLA không tạo quyền gửi một lệnh mới. Trước khi retry phải xác định:

- Lệnh gốc có được ngân hàng nhận hoặc clearing xử lý không.
- Bút toán ghi Nợ đã phát sinh chưa.
- Hold đã được tạo/tiêu thụ/giải phóng chưa.
- Có mã clearing hoặc settlement chưa.
- Lệnh có kết quả cuối hay vẫn unknown.

Nếu chưa rõ, tiếp tục tra soát cùng mã gốc. Chỉ tạo lệnh mới khi khách hàng có chỉ thị mới và trạng thái lệnh cũ đã được xử lý theo quy tắc.

## 15. Quản lý SLA và escalation

SLA phải được chia theo giai đoạn và theo loại giao dịch. Nếu một giao dịch vượt thời gian quyết định nhưng chưa vượt thời gian quyết toán, ngân hàng vẫn cần thông báo tiến độ và xử lý backlog.

| Tình trạng | Hành động nghiệp vụ |
|---|---|
| Còn trong SLA, trạng thái tiến triển bình thường | Tiếp tục xử lý và cập nhật trạng thái khi có sự kiện |
| Gần hết SLA, không có phản hồi từ kênh ngoài | Tra cứu trạng thái theo mã tham chiếu, chuẩn bị tra soát |
| Vượt SLA xác nhận cuối | Tạo case, gán owner và thông báo khách hàng theo quy trình |
| Có dấu hiệu ghi Nợ trùng hoặc sai người nhận | Ưu tiên cao, khoanh vùng và báo quản lý/đơn vị kiểm soát |
| Chênh lệch ảnh hưởng nhiều tài khoản | Kích hoạt xử lý sự cố vận hành và đối soát diện rộng |
| Vượt SLA đối tác nhiều lần | Escalation theo thỏa thuận dịch vụ và báo cáo chất lượng đối tác |

Mỗi case phải có mã giao dịch gốc, owner, tuổi tồn, số tiền, trạng thái sổ, trạng thái clearing, bằng chứng và thời hạn cập nhật tiếp theo. Chuyển bộ phận không được reset tuổi giao dịch.

## 16. Yêu cầu khi tải cao

Trong các thời điểm trả lương, cuối tháng, ngày đáo hạn tiền gửi hoặc chiến dịch thanh toán, số lệnh đồng thời tăng mạnh. Mục tiêu thời gian phải được giữ cùng với tính đúng của số dư và trạng thái.

- **Độ trễ tiếp nhận:** đo p50/p95/p99 từ lúc ngân hàng nhận đủ yêu cầu đến lúc trả mã tham chiếu.
- **Độ trễ quyết định:** đo p95/p99 từ lúc có đủ dữ liệu đến chấp nhận/từ chối; tách thời gian chờ dữ liệu ngoài.
- **Độ trễ xác nhận cuối:** đo từ lúc ngân hàng nhận lệnh đến kết quả cuối, không dừng ở thời điểm gửi ra hệ thống ngoài.
- **Độ trễ cập nhật khách hàng:** trạng thái mới phải có thể truy vấn nhanh sau khi có sự kiện; thông báo push lỗi không được làm mất trạng thái.
- **Tính đúng số dư:** số dư khả dụng phải phản ánh hold và lệnh đã chấp nhận; không cho hai lệnh đồng thời dùng cùng một phần tiền.
- **Tính đúng hạn mức:** chiếm và giải phóng hạn mức đúng thời điểm đã định nghĩa; không reset/nhân đôi bộ đếm khi retry.
- **Không ghi Nợ trùng:** cùng mã yêu cầu gốc chỉ có một tác động tài chính dù khách hàng gửi lại nhiều lần.
- **Hai lệnh độc lập:** hai chỉ thị riêng được kiểm tra và ghi nhận riêng; cả hai chỉ được chấp nhận nếu tổng nghĩa vụ phù hợp số dư/hạn mức.
- **Pending/unknown:** không tự chuyển thành thành công/thất bại khi chưa có bằng chứng; theo dõi tuổi tồn và SLA.
- **Đối soát:** giao dịch ghi Nợ nhưng chưa clearing, batch chưa có kết quả và chênh lệch GL phải có mã tham chiếu, owner và thời hạn.
- **Bảo vệ hệ thống:** nếu quá tải, giảm tốc độ tiếp nhận hoặc trả trạng thái chưa chấp nhận; không bỏ qua kiểm soát tài chính để đạt chỉ tiêu độ trễ.

SLA cần tách theo loại giao dịch và kênh. Báo cáo cao điểm phải có số lượng giao dịch, p95/p99, tỷ lệ timeout, tỷ lệ pending quá SLA, tỷ lệ hoàn/đảo, backlog clearing và tỷ lệ retry tạo tác động trùng. Một chỉ số trung bình duy nhất không đủ để đánh giá trải nghiệm hoặc rủi ro.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Chức năng chấp nhận lệnh và xác nhận kết quả được nghiệm thu khi đáp ứng:

1. **Tách mốc thời gian:** lưu riêng tiếp nhận, kiểm tra, chấp nhận, giữ tiền, ghi sổ, gửi kênh ngoài, quyết toán và xác nhận khách hàng.
2. **Định nghĩa chấp nhận:** trạng thái accepted có ý nghĩa thống nhất; nếu chỉ nhận thông điệp thì hiển thị là đã tiếp nhận.
3. **Không báo thành công sớm:** không hiển thị thành công khi chỉ có phản hồi tiếp nhận hoặc chấp nhận xử lý.
4. **Trạng thái rõ:** khách hàng phân biệt được đã tiếp nhận, đã chấp nhận, đang xử lý, chờ xác nhận, thành công, thất bại và hoàn tiền.
5. **SLA theo loại giao dịch:** có mục tiêu riêng cho nội bộ, liên ngân hàng tức thời, batch, thẻ, thu nợ, giải ngân và quốc tế.
6. **Điểm đo rõ:** xác định mốc bắt đầu/kết thúc, múi giờ, ngày nghiệp vụ và điều kiện loại trừ.
7. **Phân vị:** báo cáo p50/p95/p99 theo loại giao dịch, kênh, đồng tiền và đối tác.
8. **Cập nhật trạng thái:** trạng thái mới có thể truy vấn sau khi sự kiện được ghi nhận; lỗi push không làm mất kết quả.
9. **Kiểm tra điều kiện:** quyền, tài khoản, người nhận, số dư, hạn mức, phong tỏa và giờ cắt được kiểm tra trước chấp nhận.
10. **Bảo đảm số dư:** accepted phải gắn với quy tắc hold/ghi Nợ/chiếm hạn mức; không có khoảng trống cho lệnh khác sử dụng cùng tiền.
11. **Hai lệnh đồng thời:** kiểm tra số dư/hạn mức nhất quán, không chấp nhận vượt do đọc cùng số dư cũ.
12. **Hold:** tạo, tiêu thụ, điều chỉnh và giải phóng hold đúng một lần; số dư khả dụng không bị trừ hai lần.
13. **Ghi sổ nội bộ:** chỉ báo thành công khi hai chân ghi Nợ/Có hoàn tất nhất quán.
14. **Kênh ngoài:** phân biệt ngân hàng đã gửi, hệ thống ngoài đã nhận, ngân hàng nhận phản hồi và quyết toán.
15. **Pending/unknown:** timeout không tự động thành thất bại hoặc thành công; có mã gốc và cơ chế tra cứu.
16. **Retry an toàn:** cùng mã yêu cầu gốc không tạo thêm hold, ghi Nợ, phí, bút toán hoặc thanh toán.
17. **Hai lệnh độc lập:** hai chỉ thị riêng có mã riêng, có thể cùng tác động một tài khoản nếu đủ số dư/hạn mức.
18. **Từ chối trước chấp nhận:** không ghi Nợ; hold tạm được giải phóng theo quy tắc.
19. **Thất bại sau chấp nhận:** xử lý clearing, hoàn/đảo theo trạng thái tiền thực tế.
20. **Thông báo khách hàng:** nội dung có mã tham chiếu, trạng thái, thời điểm và hướng dẫn phù hợp.
21. **Batch một phần:** kết quả từng dòng và tổng tiền theo nhóm thành công/thất bại/pending được tách rõ.
22. **Tra soát quá SLA:** có case, owner, tuổi tồn, bằng chứng, trạng thái clearing và thời hạn cập nhật.
23. **Tải cao:** đo p95/p99, timeout, backlog và tỷ lệ pending; không làm sai số dư/hạn mức.
24. **Đối soát:** sổ chi tiết, GL, hold, clearing và sao kê có thể nối theo mã giao dịch.
25. **Lịch sử:** mọi thay đổi trạng thái, bút toán, hold, hạn mức và thông báo có thời điểm và nguồn sự kiện.

## 18. Bài tập tự kiểm tra

Các tình huống dưới đây độc lập; không cộng dồn dữ kiện giữa các câu:

1. Khách hàng gửi lệnh chuyển 20 triệu VND. Ngân hàng trả mã tiếp nhận sau 0,5 giây, sau đó chấp nhận và giữ tiền, nhưng clearing chưa phản hồi. Xác định trạng thái khách hàng được nhìn thấy ở từng giai đoạn và vì sao chưa thể thông báo thành công.
2. Tài khoản có số dư sổ cái 100 triệu, hold cũ 20 triệu. Khách hàng gửi lệnh 70 triệu, phí 10.000 đồng. Tính số dư khả dụng sau khi ngân hàng giữ đủ số tiền và phí.
3. Tài khoản có 100 triệu khả dụng. Hai lệnh độc lập, mỗi lệnh 70 triệu, đến gần như đồng thời. Xác định lệnh nào được chấp nhận nếu ngân hàng kiểm soát số dư nguyên tử; nêu số dư khả dụng sau quyết định.
4. Một lệnh đã ghi Nợ nhưng timeout khi chờ clearing. Khách hàng gửi lại cùng mã yêu cầu. Nêu các dữ liệu phải tra cứu và lý do không được ghi Nợ lần hai.
5. Một file thanh toán có 100 dòng, 95 dòng thành công, 3 dòng thất bại và 2 dòng chưa có kết quả. Xác định thông tin tổng hợp và trạng thái khách hàng cần nhận.
6. Chuyển tiền quốc tế đã được ngân hàng gửi chấp nhận nhưng còn qua ngân hàng trung gian. Nêu cách công bố thời gian dự kiến và trạng thái mà không cam kết sai thời điểm ghi Có.

Khi giải, cần nêu loại giao dịch, mốc tiếp nhận/chấp nhận/ghi sổ/quyết toán, số dư sổ cái/khả dụng, hold, hạn mức, mã yêu cầu gốc, trạng thái cuối, bằng chứng và SLA áp dụng. Không cộng dồn dữ kiện giữa các tình huống và không coi phản hồi tiếp nhận là xác nhận thành công.

## 19. Kết luận

Khách hàng cần phản hồi tiếp nhận nhanh để biết ngân hàng đã nhận yêu cầu, quyết định chấp nhận rõ ràng để biết lệnh đủ điều kiện xử lý và xác nhận cuối dựa trên bằng chứng ghi sổ/quyết toán. Ba mốc này phải được định nghĩa và đo riêng theo từng loại giao dịch.

Trong giờ cao điểm, ngân hàng phải duy trì SLA tiếp nhận, quyết định và cập nhật trạng thái, đồng thời bảo đảm số dư khả dụng, khoản giữ, hạn mức và bút toán không bị sai. p95/p99, tỷ lệ timeout, pending quá SLA và backlog clearing cần được theo dõi theo từng kênh.

Khi kết quả chưa rõ, ngân hàng phải giữ trạng thái pending/unknown, tra cứu mã gốc, sổ chi tiết, GL, hold và clearing trước khi retry. Một lệnh gửi lại chỉ tạo một tác động tài chính; hai chỉ thị hợp lệ riêng được xử lý riêng nếu đủ số dư và hạn mức. Tốc độ phản hồi chỉ có giá trị khi nội dung phản hồi đúng với trạng thái nghiệp vụ thực tế.
