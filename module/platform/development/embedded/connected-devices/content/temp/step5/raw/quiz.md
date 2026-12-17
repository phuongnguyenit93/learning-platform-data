Một camera chạy điện lưới truyền ảnh dung lượng lớn liên tục trong nhà máy có mạng nội bộ; đường truyền nào phù hợp nhất?
A. Wi-Fi qua mạng nội bộ có băng thông đủ lớn
B. BLE truyền trực tiếp đến điện thoại gần nhất
C. LTE-M dùng mạng di động cho dữ liệu ngắn
D. LoRaWAN truyền bản tin nhỏ qua gateway
Đáp án đúng: A

Cảm biến độ ẩm ngoài đồng chỉ gửi vài chục byte mỗi giờ, chạy pin lâu và đã có gateway phủ sóng; chọn kết nối nào?
A. Wi-Fi đến điểm truy cập cục bộ gần ruộng
B. LoRaWAN cho uplink nhỏ qua gateway phủ vùng
C. BLE qua điện thoại tại từng vị trí cảm biến
D. LTE-M với phiên dữ liệu di động giữ kết nối liên tục
Đáp án đúng: B

Thiết bị chưa biết mật khẩu Wi-Fi và cần được cấu hình bằng điện thoại ở gần trong vài phút; giao tiếp nào hữu ích nhất?
A. Wi-Fi cần sẵn mạng để nhận thông số
B. BLE kết nối gần để nhận thông số mạng
C. LTE-M kết nối xa qua mạng của nhà cung cấp
D. LoRaWAN cần gateway để tải thông số
Đáp án đúng: B

Bộ định vị gắn xe tải cần gửi vị trí trên đường dài ngoài vùng Wi-Fi; đường truyền nào nên được xem xét trước?
A. LTE-M qua vùng phủ sóng mạng di động
B. Wi-Fi qua điểm truy cập tại kho cố định
C. BLE qua thiết bị cầm tay của người giao
D. LoRaWAN qua một gateway đặt trong kho
Đáp án đúng: A

Máy điều khiển công nghiệp cố định có sẵn cáp mạng và cần kết nối ổn định giữa thiết bị với gateway; nên ưu tiên gì?
A. Wi-Fi dùng chung vùng phủ của phân xưởng
B. BLE thông qua điện thoại trong nhà máy
C. Ethernet có dây trên hạ tầng nội bộ
D. LoRaWAN theo chu kỳ truyền ngắn qua gateway
Đáp án đúng: C

Hàng nghìn cảm biến gửi dữ liệu cho nhiều ứng dụng cùng quan tâm đến các chủ đề khác nhau; mô hình trao đổi nào phù hợp?
A. MQTT publish-subscribe qua broker và topic
B. HTTP polling lần lượt từ từng ứng dụng
C. CoAP request-response đến từng cảm biến
D. WebSocket riêng cho mỗi ứng dụng và thiết bị
Đáp án đúng: A

Cảm biến gửi mẫu nhiệt độ mỗi giây và chấp nhận mất vài mẫu khi mạng nhiễu; cấu hình MQTT nào giảm chi phí xác nhận?
A. QoS 1 vì mọi mẫu cần xác nhận từ broker
B. QoS 2 để xác nhận mỗi mẫu qua nhiều bước trao đổi
C. QoS 1 vì phải truyền lại mọi bản tin mất
D. QoS 0 khi mỗi mẫu không bắt buộc được nhận
Đáp án đúng: D

Ứng dụng nhận MQTT QoS 1 và phát hiện sự kiện được gửi lại sau reconnect; nên bảo vệ phép ghi xuống cơ sở dữ liệu bằng gì?
A. Mã sự kiện ổn định để khử xử lý lặp
B. Thời điểm nhận mới để coi là sự kiện mới
C. Mã kết nối mới để tạo bản ghi khác nhau
D. Số lần thử mới để cộng số sự kiện vào
Đáp án đúng: A

Nhóm tăng mức MQTT từ QoS 1 lên QoS 2 cho bản tin quan trọng; đổi lại, điều gì xảy ra trong luồng giao nhận?
A. Giảm bước trao đổi vì không cần trạng thái phiên
B. Tăng bước trao đổi để kiểm soát lặp ở tầng MQTT
C. Bỏ lưu trữ phiên vì bản tin tự có thời hạn
D. Giảm số gói vì một lần gửi thay nhiều lần nhận
Đáp án đúng: B

Thiết bị đăng ký topic cần nhận các bản tin QoS 1 được broker giữ trong lúc mất kết nối ngắn; cơ chế nào phù hợp?
A. Clean Start cho mỗi kết nối và bỏ trạng thái phiên cũ
B. Phiên bền vững và thời hạn session phù hợp
C. Chỉ lưu retained cho mọi bản tin quá khứ
D. Chỉ tăng keepalive để giữ kết nối đã đứt
Đáp án đúng: B

Dashboard đăng ký một topic và cần lấy ngay giá trị trạng thái hiện tại, không cần toàn bộ lịch sử; chức năng MQTT nào phù hợp?
A. Session expiry lưu mọi mẫu đo theo đúng thứ tự nguồn
B. QoS 2 tạo bộ đệm lịch sử cho thuê bao
C. Retained message lưu bản tin trạng thái cuối
D. Last Will phát lại mọi dữ liệu đã truyền
Đáp án đúng: C

Thiết bị mất mạng đột ngột mà không kịp gửi sự kiện ngắt kết nối; broker có thể báo cho thuê bao bằng gì?
A. Retained telemetry dùng để suy ra mọi lần mất kết nối
B. QoS 0 để broker tự tạo sự kiện ngắt mạng
C. Last Will kèm keepalive để phát hiện mất kết nối
D. Clean Start để đánh dấu thiết bị vừa tắt
Đáp án đúng: C

Thiết bị tài nguyên hạn chế cần đọc trạng thái theo kiểu yêu cầu-phản hồi trên mạng UDP; giao thức nào đáng cân nhắc?
A. MQTT dùng topic và broker trung gian
B. HTTP/2 dùng nhiều stream trên kết nối TCP
C. WebSocket dùng kênh hai chiều trên TCP
D. CoAP dùng request-response gọn trên UDP
Đáp án đúng: D

Một gateway kết nối MQTT qua Internet và cần chống máy chủ giả mạo; bước TLS nào thiết yếu trong cấu hình client?
A. Chỉ mã hóa kênh nhưng bỏ xác minh server
B. Chỉ kiểm tra cổng TCP trước khi gửi secret
C. Chỉ so địa chỉ IP với địa chỉ từng dùng
D. Kiểm tra chứng chỉ máy chủ và tên miền
Đáp án đúng: D

Đội triển khai muốn thiết bị dùng chứng chỉ client để xác thực với broker và thu hồi riêng từng thiết bị; thiết kế nào phù hợp?
A. Dùng một chứng chỉ client cho mọi thiết bị
B. Cấp chứng chỉ client riêng cho mỗi thiết bị
C. Chia sẻ cùng khóa bí mật giữa toàn bộ thiết bị
D. Dùng cùng tài khoản đăng nhập cho từng lô
Đáp án đúng: B

Một thiết bị bị lộ thông tin xác thực nhưng các thiết bị khác vẫn an toàn; quy trình quản lý danh tính cần làm gì trước?
A. Thu hồi khóa thiết bị đó và cấp lại riêng
B. Đổi mật khẩu của mọi thiết bị trong hệ thống
C. Đóng topic của mọi thiết bị trong cùng nhóm
D. Xóa dữ liệu cũ của toàn bộ đội thiết bị
Đáp án đúng: A

Các thiết bị gửi MQTT theo topic devices/ID/telemetry; làm sao ngăn thiết bị A tự ghi vào topic của B?
A. Áp ACL topic gắn với danh tính từng thiết bị
B. Cho phép publish mọi topic nhưng kiểm tra UI
C. Chỉ ẩn topic của thiết bị B khỏi dashboard
D. Đổi tên broker sau mỗi lần phát hiện ID khác nhau
Đáp án đúng: A

Thiết bị mới xuất xưởng cần gia nhập hệ thống và nhận quyền đúng khách hàng quản lý; bước quan trọng trong provisioning là gì?
A. Tạo quyền theo địa chỉ IP do DHCP cấp
B. Xác minh danh tính rồi gán quyền sở hữu
C. Nhận mọi dữ liệu trước rồi kiểm tra sau
D. Dùng tên thiết bị tự nhập để gán quyền sở hữu mặc định
Đáp án đúng: B

Thiết bị mất mạng một ngày rồi tải dữ liệu về; muốn phân biệt lúc đo và lúc nhận trên máy chủ, cần lưu những trường thời gian nào?
A. Thời điểm người dùng mở báo cáo và lúc xuất dữ liệu
B. Thời điểm cập nhật UI và thời điểm khởi động
C. Thời điểm đăng ký topic và thời điểm nhận IP
D. Thời điểm đo và thời điểm tiếp nhận ở server
Đáp án đúng: D

Thiết bị không có đồng hồ chính xác ngay sau khởi động nhưng vẫn phải lấy mẫu; dữ liệu nên biểu diễn thời gian như thế nào?
A. Ghi giờ hiện tại dù chưa đồng bộ thời gian
B. Dùng giờ kết nối Wi-Fi làm giờ mọi mẫu
C. Dùng giờ gửi lại làm giờ đo từng mẫu
D. Ghi cờ chưa đồng bộ và thứ tự mẫu đo
Đáp án đúng: D

Thiết bị ghi mẫu khi mất mạng nhiều giờ nhưng flash có dung lượng cố định; hàng đợi cục bộ cần có chính sách nào?
A. Mở rộng bộ nhớ tự động khi hàng đợi tăng
B. Giới hạn dung lượng và cách xử lý khi đầy
C. Giữ mọi bản tin vĩnh viễn dù không còn chỗ
D. Xóa ngẫu nhiên bản tin khi đạt mức đầy
Đáp án đúng: B

Một nút IoT mất điện giữa lúc ghi vào hàng đợi ngoại tuyến; khi khởi động lại, cần cơ chế nào để tránh hỏng con trỏ?
A. Chỉ giữ con trỏ ghi trong bộ nhớ RAM
B. Ghi bền có kiểm tra toàn vẹn khi khôi phục
C. Ghi đè vị trí đầu theo thời gian khởi động
D. Xóa mọi dữ liệu trước khi mở lại hàng đợi
Đáp án đúng: B

Thiết bị gửi dữ liệu tới dịch vụ cần xác nhận đã lưu bền tại ứng dụng, không chỉ broker nhận MQTT; khi nào được xóa bản ghi cục bộ?
A. Ngay khi gọi hàm publish trả về thành công
B. Ngay khi mạng di động báo đã kết nối
C. Sau ACK ứng dụng xác nhận đã lưu bền
D. Ngay khi broker gửi PUBACK mức QoS 1
Đáp án đúng: C

Bản ghi đo được thử gửi lại ba lần vì ACK ứng dụng bị mất; điều gì giúp dịch vụ không tạo ba bản ghi riêng?
A. Đặt message ID mới sau mỗi lượt kết nối
B. Thay ID theo thời điểm nhận ở dịch vụ
C. Giữ cùng message ID qua các lượt thử lại
D. Dùng số lần thử làm khóa của bản ghi
Đáp án đúng: C

Các gói đo cũ được gửi bù sau khi có mạng và đến máy chủ đảo thứ tự; cách nào hỗ trợ phát hiện lỗ hổng dữ liệu?
A. Chỉ lấy thứ tự gói đến trên mạng mới
B. Số thứ tự mẫu tăng theo từng thiết bị
C. Sắp xếp theo giờ máy chủ nhận gói
D. Chỉ lấy độ mạnh sóng tại lúc gửi lại
Đáp án đúng: B

Hàng đợi chứa lệnh điều khiển cũ và dữ liệu đo vẫn hữu ích; cách xử lý khi reconnect nên xét thuộc tính nào?
A. Hạn sử dụng của lệnh và độ ưu tiên dữ liệu
B. Thời gian mã hóa và thứ tự tạo chứng chỉ
C. Mã nhà sản xuất và phiên bản bo mạch
D. Tên Wi-Fi và số lần khởi động thiết bị
Đáp án đúng: A

Sau một ngày offline, thiết bị có 20.000 bản tin, mạng mới khôi phục có băng thông thấp; chiến lược xả hàng đợi nào hợp lý?
A. Gửi toàn bộ liên tục để giảm thời gian chờ
B. Bỏ theo dõi hàng đợi khi mạng vừa phục hồi
C. Điều tiết tốc độ và ưu tiên bản tin cần thiết
D. Tăng kích thước gói liên tục đến hết bộ nhớ
Đáp án đúng: C

Một lệnh mở van chỉ có hiệu lực trong 30 giây nhưng thiết bị mất mạng một giờ; khi nhận lại, nên dựa vào cơ chế gì?
A. Giữ lệnh mãi để chạy khi thiết bị trở lại
B. Chỉ dựa thứ tự trong hàng đợi dữ liệu đo
C. Thời hạn lệnh để loại lệnh đã quá hạn
D. Dùng retained message mà không xét hạn lệnh
Đáp án đúng: C

Bộ quản lý thiết bị lưu cấu hình mong muốn và cấu hình đang áp dụng; cách hiểu desired/reported state nào chính xác?
A. Desired là yêu cầu, reported là trạng thái thực
B. Desired là trạng thái thực, reported là lệnh
C. Desired là bản ghi cũ, reported là bản mới
D. Desired là trạng thái broker, reported là UI
Đáp án đúng: A

Thiết bị đổi địa chỉ IP nhiều lần nhưng cần giữ lịch sử và quyền quản lý trong đội thiết bị; nên định danh bằng gì?
A. Địa chỉ IP hiện tại được DHCP cấp phát
B. Mã phiên kết nối MQTT mới mỗi lần
C. Device ID ổn định liên kết thông tin xác thực
D. Tên mạng Wi-Fi đang được thiết bị dùng
Đáp án đúng: C

Thiết bị gửi heartbeat mỗi 10 phút và có lúc ngủ sâu theo lịch, dashboard báo offline sai; cách đánh giá sức khỏe nào đúng?
A. Coi vắng một heartbeat là hỏng vĩnh viễn
B. Coi bản tin retained là thiết bị đang online
C. Đếm kết nối mới mà bỏ thời gian ngủ
D. Xét heartbeat theo lịch ngủ và cửa sổ chờ
Đáp án đúng: D

Nhà sản xuất có firmware cho hai phiên bản bo mạch khác nhau; trước OTA cần kiểm tra điều kiện tương thích nào?
A. Mã phần cứng cùng phiên bản bootloader
B. Tên người sở hữu cùng địa chỉ kết nối
C. Thời điểm sản xuất cùng số lượng sensor
D. Kích thước đội thiết bị cùng thời lượng pin
Đáp án đúng: A

Thiết bị tải firmware qua mạng công cộng; làm sao xác minh gói cập nhật thực sự do nhà phát hành tin cậy ký?
A. Chỉ kiểm checksum không gắn khóa nhà phát hành
B. Chỉ kiểm kích thước tệp giống bản dự kiến
C. Chỉ kiểm URL tải xuống thuộc tên miền cũ
D. Kiểm chữ ký số trên manifest hoặc firmware
Đáp án đúng: D

Thiết bị tải firmware theo nhiều khối nhưng một khối bị lỗi khi truyền; bước nào cần làm trước khi kích hoạt bản mới?
A. Chỉ kiểm số khối đã nhận đủ theo bộ đếm
B. Chỉ kiểm tên firmware trong metadata gửi kèm
C. Chỉ kiểm trạng thái kết nối sau khi tải
D. Xác minh hash của ảnh firmware hoàn chỉnh
Đáp án đúng: D

Hệ thống cần cập nhật OTA nhưng vẫn khởi động được firmware đang chạy khi tải thất bại; cách bố trí bộ nhớ nào phù hợp?
A. Ghi đè trực tiếp phân vùng đang chạy
B. Chỉ lưu firmware mới trên bộ nhớ RAM
C. Phân vùng A/B và ghi vào slot chưa chạy
D. Thay toàn bộ bootloader trước khi tải
Đáp án đúng: C

Thiết bị có thể mất điện trong lúc cài OTA; thao tác nào giúp vẫn chọn được bản firmware lành khi khởi động lại?
A. Chuyển slot trước khi bắt đầu nhận tệp
B. Chỉ chuyển slot sau khi kiểm tra ảnh mới
C. Xóa slot cũ khi nhận được khối đầu tiên
D. Đánh dấu bản mới hợp lệ trước khi tải
Đáp án đúng: B

Firmware mới khởi động nhưng treo trước khi gửi tín hiệu khỏe mạnh; bootloader cần làm gì nếu quá hạn kiểm tra?
A. Quay lại bản firmware cũ đã chạy ổn
B. Lặp khởi động bản mới không giới hạn
C. Xóa bản cũ để tránh xung đột cấu hình
D. Chỉ báo lỗi lên server và tiếp tục boot
Đáp án đúng: A

Lỗi bảo mật đã được vá trong bản firmware mới, nhưng thiết bị nhận gói OTA cũ có chữ ký hợp lệ; cần kiểm soát gì thêm?
A. Chấp nhận mọi bản có chữ ký còn hiệu lực
B. Chọn bản có ngày tải gần nhất về thiết bị
C. Chặn hạ cấp bằng phiên bản tin cậy tối thiểu
D. Chọn bản có dung lượng nhỏ hơn bộ nhớ
Đáp án đúng: C

Đội thiết bị có nhiều đời phần cứng và đang định phát hành OTA cho toàn bộ cùng lúc; cách rollout nào giảm rủi ro lan rộng?
A. Triển khai đồng loạt rồi kiểm tra sau đó
B. Chỉ cập nhật thiết bị mất kết nối lâu nhất
C. Chỉ cập nhật thiết bị có bộ nhớ lớn nhất
D. Triển khai canary theo nhóm phần cứng trước
Đáp án đúng: D

Trong đợt cập nhật, tỷ lệ thiết bị không boot thành công tăng vượt ngưỡng cho phép; hệ quản lý đội thiết bị nên xử lý thế nào?
A. Tăng số thiết bị cập nhật để thu thêm thống kê
B. Bỏ kiểm tra sức khỏe để giảm thời gian boot
C. Đổi tên phiên bản rồi tiếp tục phát hành
D. Tạm dừng rollout và kích hoạt phương án quay lui
Đáp án đúng: D
