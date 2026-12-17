Một chân GPIO đầu vào không nối tín hiệu thường đọc mức thay đổi khi tay lại gần. Cấu hình nào giúp duy trì trạng thái xác định khi công tắc hở?
A. Bật chế độ đầu ra push-pull và giữ mức logic cao
B. Chuyển chân sang chức năng PWM của timer
C. Bật điện trở kéo lên hoặc kéo xuống thích hợp
D. Tăng tần số thăm dò GPIO bằng vòng lặp
Đáp án đúng: C

Chân GPIO kiểu open-drain đang nối đến đường tín hiệu chung. Điều kiện nào giúp đường này lên mức logic cao khi các thiết bị nhả chân?
A. Có điện trở kéo lên phù hợp trên đường tín hiệu
B. Có điện trở nối tiếp lớn trên mọi chân xuất
C. Mỗi thiết bị giữ transistor kéo xuống luôn bật
D. Mỗi thiết bị cấu hình đầu ra push-pull và giữ mức cao
Đáp án đúng: A

Nút nhấn cơ khí tạo nhiều cạnh ngắt trong 15 ms cho một lần nhấn. Cách nào ngăn đếm nhiều lần mà vẫn giữ độ nhạy?
A. Tăng tốc độ CPU để xử lý mọi cạnh rõ hơn
B. Tắt mọi ngắt của vi điều khiển trong một giây
C. Chuyển chân nút nhấn sang ngõ ra push-pull
D. Lọc dội phím theo thời gian hoặc phần cứng
Đáp án đúng: D

Biến đếm 32-bit được cập nhật trong ISR và đọc ở luồng chính trên MCU 8-bit. Cách nào tránh đọc giá trị bị xé giữa các byte?
A. Chỉ khai báo volatile và đọc biến một lần
B. Bảo vệ thao tác đọc bằng vùng tới hạn phù hợp
C. Đọc biến từ hai hàm khác nhau rồi lấy trung bình
D. Đổi biến thành unsigned mà không thêm đồng bộ
Đáp án đúng: B

Trong ISR nhận dữ liệu UART, việc ghi log ra bộ nhớ chậm làm mất byte tiếp theo. Thiết kế nào giảm thời gian ở ngắt?
A. Chờ ghi log xong rồi mới bật lại UART
B. Đưa byte vào buffer và xử lý ngoài ISR
C. Tăng số vòng kiểm tra cờ trong ISR
D. Chuyển mọi xử lý sang ngắt ưu tiên cao nhất
Đáp án đúng: B

Hai ngắt cùng được bật; ngắt báo lỗi cần phản hồi sớm hơn ngắt cập nhật giao diện. Cách cấu hình nào cho phép phản hồi khi giao diện đang được phục vụ?
A. Đặt hai ngắt cùng mức ưu tiên và cùng thời lượng
B. Cho ngắt giao diện tắt toàn bộ ngắt sau khi vào
C. Dùng polling để xử lý ngắt lỗi vào cuối chu kỳ
D. Đặt ngắt báo lỗi có mức ưu tiên cao hơn
Đáp án đúng: D

Timer chạy từ clock 48 MHz qua prescaler chia 48. Một tick timer tương ứng khoảng bao lâu?
A. Khoảng 48 microgiây cho một nhịp đếm
B. Khoảng 1 microgiây cho một nhịp đếm
C. Khoảng 1 mili giây cho một nhịp đếm
D. Khoảng 48 nano giây cho một nhịp đếm
Đáp án đúng: B

Bộ đếm timer 16-bit tự tăng ở 1 MHz và tràn khi đi hết 65.536 trạng thái. Chu kỳ tràn gần nhất là bao nhiêu?
A. Khoảng 6,554 mili giây cho mỗi lần tràn
B. Khoảng 655,36 mili giây cho mỗi lần tràn
C. Khoảng 65,536 mili giây cho mỗi lần tràn
D. Khoảng 0,65536 mili giây cho mỗi lần tràn
Đáp án đúng: C

PWM có chu kỳ 1.000 tick, đầu ra ở mức kích hoạt trong 250 tick. Duty cycle của PWM là bao nhiêu?
A. 75% thời gian đầu ra ở mức kích hoạt mỗi chu kỳ PWM
B. 50% thời gian ở mức kích hoạt mỗi chu kỳ
C. 40% thời gian ở mức kích hoạt mỗi chu kỳ
D. 25% thời gian ở mức kích hoạt mỗi chu kỳ
Đáp án đúng: D

Khi thay đổi duty cycle PWM điều khiển động cơ DC qua cầu công suất, đại lượng nào thay đổi trực tiếp nếu tần số giữ nguyên?
A. Số cực nam châm của động cơ đang được điều khiển
B. Tần số đóng cắt của transistor công suất trên cầu
C. Tỷ phần thời gian cấp điện trong mỗi chu kỳ PWM
D. Độ phân giải của encoder đo vị trí trên động cơ
Đáp án đúng: C

Mạch cầu H dùng hai nhánh PWM bổ sung để điều khiển tải. Dead time được chèn với mục tiêu chính nào?
A. Tránh hai transistor cùng nhánh dẫn chồng nhau
B. Giảm số bit của bộ đếm timer đang tạo PWM
C. Tăng biên độ logic tại chân xuất xung điều khiển
D. Giữ chu kỳ đóng cắt cố định khi duty thay đổi
Đáp án đúng: A

Cần đo độ rộng xung echo từ cảm biến siêu âm với sai số nhỏ khi CPU còn xử lý tác vụ khác. Ngoại vi timer nào phù hợp?
A. Compare match để thay đổi duty PWM theo xung
B. Timer overflow để đọc số lần tràn định kỳ
C. Base timer tạo trễ bằng polling trên CPU liên tục
D. Input capture để chốt giá trị đếm tại cạnh xung
Đáp án đúng: D

ADC lý tưởng 12-bit dùng Vref = 3,3 V. Nếu mã đo xấp xỉ giữa toàn thang, điện áp đầu vào gần giá trị nào?
A. Gần 0,825 V so với cực âm của điện áp tham chiếu ADC
B. Gần 2,475 V so với điểm tham chiếu âm
C. Gần 3,300 V so với điểm tham chiếu âm
D. Gần 1,650 V so với điểm tham chiếu âm
Đáp án đúng: D

Cảm biến có trở kháng đầu ra cao, ADC lấy mẫu liên tục nhưng kết quả thấp hơn thực tế. Thay đổi nào thường cần kiểm tra trước?
A. Giảm thời gian lấy mẫu để chuyển đổi nhanh hơn
B. Tăng thời gian lấy mẫu để tụ đầu vào kịp nạp
C. Bỏ tham chiếu ADC và dùng điện áp chân GPIO
D. Đọc ADC ngay khi đổi kênh mà không chờ ổn định
Đáp án đúng: B

Tín hiệu cảm biến chứa thành phần sin 5 kHz nhưng ADC chỉ lấy mẫu ở 8 kHz. Nguy cơ chính của cấu hình này là gì?
A. Điện áp tham chiếu bị giảm đúng 5 kHz
B. Độ phân giải ADC tăng theo tần số lấy mẫu cấu hình
C. Thành phần tín hiệu bị alias xuống tần số khác
D. Đường DMA tự động lấy gấp đôi số mẫu được đo
Đáp án đúng: C

Khi tăng số lần lấy mẫu ADC rồi lấy trung bình, điều kiện nào giúp cải thiện nhiễu ngẫu nhiên thay vì chỉ lặp lại sai số?
A. Nhiễu giữa các mẫu đủ độc lập và không có lệch hệ thống
B. Các mẫu được lấy khi bộ ADC vẫn luôn ở trạng thái bão hòa
C. Điện áp tham chiếu được thay đổi tùy ý giữa từng lần đo
D. Tín hiệu bị chặn ở một giá trị cố định trong cả thời gian đo
Đáp án đúng: A

ADC quét luân phiên kênh nhiệt độ và kênh điện áp pin có trở kháng nguồn khác nhau. Hiện tượng nào cần kiểm tra nếu kết quả phụ thuộc thứ tự kênh?
A. Lỗi bộ đếm PWM làm sai thứ tự các chân GPIO
B. Dữ liệu UART bị ghi xen giữa hai lệnh đọc ADC
C. Điện áp tụ lấy mẫu chưa kịp ổn định khi đổi kênh
D. Chu kỳ timer tăng khi thay độ phân giải ADC đang quét
Đáp án đúng: C

DAC trên MCU phát điện áp điều khiển một tải có trở kháng thấp, biên độ đo được bị tụt. Phương án nào phù hợp?
A. Giảm độ phân giải DAC để tăng điện áp đầu ra
B. Đổi DAC sang GPIO đầu vào kèm kéo lên nội
C. Thêm tầng đệm đủ khả năng cấp dòng cho tải
D. Nối tải trực tiếp với chân DAC và tăng tốc ghi
Đáp án đúng: C

MCU không có DAC và dùng PWM qua bộ lọc RC để tạo mức điện áp gần liên tục. Cơ chế nào quyết định mức ra trung bình?
A. Duty cycle PWM cùng điện áp mức cao của xung
B. Số lần ngắt ngoài được phát trong một chu kỳ
C. Tần số bit UART đang truyền trên cổng nối tiếp
D. Giá trị cuối cùng ghi vào thanh ghi nhập GPIO
Đáp án đúng: A

ADC phải thu 4.096 mẫu liên tục trong khi CPU còn điều khiển giao diện. Kiến trúc nào giảm việc CPU chép từng mẫu?
A. Dùng DMA đưa kết quả ADC đến vùng nhớ đệm
B. Dùng polling trong vòng lặp chờ từng lần chuyển đổi
C. Cho ISR định kỳ đọc một thanh ghi GPIO thay ADC
D. Đưa ADC sang chế độ một lần đo rồi tạm dừng
Đáp án đúng: A

ADC chạy DMA vòng với buffer 1.024 mẫu; CPU xử lý 512 mẫu đầu trong lúc DMA ghi nửa sau. Cơ chế nào phù hợp để tránh xử lý phần đang ghi?
A. Chỉ xử lý buffer khi có ngắt UART nhận dữ liệu
B. Khóa DMA ở mỗi lần CPU đọc bất kỳ phần tử
C. Dùng ngắt timer ngẫu nhiên để lấy mẫu đang ghi
D. Dùng sự kiện half-transfer và transfer-complete
Đáp án đúng: D

MCU có data cache, DMA ghi mẫu mới vào RAM nhưng CPU đôi khi đọc dữ liệu cũ từ cache. Cần kiểm tra điều gì?
A. Đồng bộ cache hoặc dùng vùng nhớ phù hợp DMA
B. Tăng tần số PWM để cache tự cập nhật kịp thời
C. Đổi địa chỉ ADC sang UART trước khi bật DMA
D. Giảm tốc CPU và bỏ mọi rào chắn bộ nhớ
Đáp án đúng: A

MCU truyền UART ở 115200 baud, 8N1 nhưng thiết bị nhận đặt 7E1. Nguyên nhân nào dễ gây lỗi giải mã khung?
A. Hai thiết bị dùng cùng tần số thạch anh chính
B. Hai phía chọn cùng tốc độ truyền trung bình
C. Hai phía dùng cùng chân nối mass tham chiếu
D. Hai phía cấu hình khác độ dài dữ liệu và parity
Đáp án đúng: D

Cần truyền và nhận UART đồng thời giữa MCU và module không dùng chế độ một dây. Cách nối tín hiệu nào phù hợp?
A. Nối TX của hai thiết bị với nhau, giữ RX độc lập
B. Nối TX mỗi bên sang RX của bên kia và nối GND
C. Nối hai chân RX với nhau, bỏ hai chân TX
D. Chỉ nối GND vì UART tự phát hiện thiết bị gần
Đáp án đúng: B

Hai thiết bị I2C cùng dùng SDA/SCL nhưng đường bus không có điện trở kéo lên. Vấn đề chính là gì?
A. Thiết bị chỉ có thể phát tín hiệu ở mức cao liên tục
B. Dữ liệu trên SDA tự chuyển sang chế độ push-pull
C. Đường open-drain không tự trở về mức cao ổn định
D. Bus tự chuyển sang truyền đồng thời như SPI
Đáp án đúng: C

Trên I2C, MCU ghi địa chỉ thanh ghi cảm biến rồi cần đọc dữ liệu liên tục mà không nhả quyền bus. Chuỗi nào thường dùng?
A. Gửi STOP và bỏ địa chỉ đọc rồi đợi thiết bị tự truyền dữ liệu
B. Tắt bus I2C để ADC tự ghi vào thanh ghi đích
C. Gửi repeated START rồi địa chỉ thiết bị ở chế độ đọc
D. Đổi chân SDA thành GPIO đầu ra trong khi đọc dữ liệu
Đáp án đúng: C

Hai cảm biến I2C có cùng địa chỉ cố định và nối cùng một bus, cả hai phản hồi lệnh đọc. Cách xử lý nào phù hợp?
A. Tăng tốc I2C để cảm biến phản hồi nhanh hơn cảm biến kia
B. Tách bằng bus khác hoặc bộ chọn kênh I2C thích hợp
C. Tắt điện trở kéo lên để chỉ một cảm biến trả lời
D. Đọc hai cảm biến theo thứ tự mà không đổi kết nối
Đáp án đúng: B

MCU giao tiếp SPI nhưng dữ liệu nhận luôn lệch một bit so với thiết bị ngoại vi. Tham số nào nên đối chiếu trước?
A. Cấu hình baud và stop bit cho đường MOSI
B. Điện áp tham chiếu đang cấp cho bộ ADC
C. Chu kỳ timer dùng để tạo tín hiệu PWM
D. Cực tính và pha xung đồng hồ SPI (CPOL/CPHA)
Đáp án đúng: D

Một master SPI giao tiếp với ba slave dùng chung SCK, MOSI, MISO. Cách nào chọn đúng slave đang giao dịch?
A. Gửi địa chỉ 7-bit lên MOSI trước mỗi byte
B. Kích hoạt tín hiệu chip-select của slave tương ứng
C. Tăng mức pull-up trên MISO cho slave cần chọn
D. Đổi tần số hệ thống cho mỗi slave được gọi
Đáp án đúng: B

Trong SPI full-duplex, MCU muốn đọc hai byte từ slave nhưng không có dữ liệu ứng dụng để gửi. Điều gì thường cần thực hiện?
A. Phát các byte giả để tạo xung clock khi nhận
B. Giữ MOSI im lặng và đọc dữ liệu không cần clock
C. Chuyển MISO sang GPIO đầu ra trong suốt lượt đọc
D. Khởi động lại ngoại vi SPI sau mỗi bit nhận được
Đáp án đúng: A

UART dùng DMA để nhận gói có độ dài thay đổi mà không biết trước số byte. Tín hiệu nào thường giúp xác định khoảng ngắt luồng dữ liệu?
A. Sự kiện ADC end-of-conversion trên một kênh
B. Ngắt timer overflow không liên quan tốc độ UART
C. Phát hiện đường RX idle cùng vị trí DMA hiện tại
D. Cờ PWM compare match tại thời điểm gửi gói
Đáp án đúng: C

Bộ chuyển đổi RS-485 bán song công dùng chung cặp dây cho truyền và nhận. Khi gửi xong khung, cách điều khiển nào phù hợp?
A. Hạ DE sau khi shift register đã truyền xong khung
B. Đổi polarity UART rồi bỏ qua trạng thái driver
C. Giữ DE bật cho đến lần khởi động MCU kế tiếp
D. Đưa RO sang ngõ ra để tiếp tục truyền dữ liệu
Đáp án đúng: A

Cảm biến áp suất có sai lệch cố định 0,2 bar trên nhiều mốc kiểm chứng. Cách phân tích hiệu chuẩn nào phù hợp?
A. Cộng thêm hệ số khuếch đại không cần dữ liệu
B. Tăng tần số lấy mẫu và bỏ đường tham chiếu
C. Ước lượng độ lệch offset từ các điểm chuẩn đo
D. Đổi ADC sang DMA để tín hiệu tự hết sai lệch
Đáp án đúng: C

Cảm biến nhiệt độ có hệ số thay đổi theo nhiệt độ môi trường của mạch đo, và kết quả sai chủ yếu khi phòng nóng. Cách nào phù hợp?
A. Chỉ tăng kích thước buffer DMA nhận mẫu
B. Đo nhiệt độ môi trường để bù đặc tính cảm biến
C. Chuyển toàn bộ mẫu sang số nguyên 8-bit
D. Giảm xung clock UART khi nhận dữ liệu cảm biến
Đáp án đúng: B

Dữ liệu rung được lấy mẫu bằng timer-triggered ADC và truyền bằng DMA, nhưng timestamp gắn lúc CPU đọc xong buffer. Cách nào giữ mốc thời gian đo chính xác hơn?
A. Suy timestamp từ trigger timer và chỉ số mẫu
B. Gán mọi mẫu theo thời điểm CPU xử lý hoàn tất
C. Dùng thời gian mở cửa sổ hiển thị của ứng dụng
D. Đổi timestamp thành số lần ngắt GPIO bất kỳ
Đáp án đúng: A

Muốn DAC phát dạng sóng với khoảng cách mẫu đều dù CPU bận xử lý giao tiếp. Phối hợp ngoại vi nào thích hợp?
A. Vòng lặp delay tùy thời gian rảnh rồi ghi DAC
B. Dùng ngắt GPIO từ nút bấm để cập nhật từng mẫu
C. Ghi toàn bộ waveform một lần vào chân GPIO
D. Timer trigger kết hợp DMA chuyển mẫu đến DAC
Đáp án đúng: D

ADC đo cảm biến dòng điện có nhiễu đồng bộ với PWM điều khiển tải. Thử nghiệm nào giúp kiểm tra ảnh hưởng thời điểm lấy mẫu?
A. Thay pha trigger ADC tương đối với chu kỳ PWM
B. Tăng số ký tự trong gói UART gửi về máy tính
C. Đổi pull-up ở chân nút nhấn không liên quan
D. Giảm số địa chỉ thiết bị đang dùng trên I2C
Đáp án đúng: A

Encoder hai kênh A/B phát xung lệch pha khi động cơ quay. Cách nào giúp timer giải mã chiều quay và đếm vị trí?
A. Dùng ADC lấy trung bình điện áp hai kênh A/B
B. Dùng chế độ quadrature encoder của timer
C. Đo riêng độ dài mức cao của kênh A bằng polling
D. Dùng PWM duty cycle để suy chiều quay trực tiếp
Đáp án đúng: B

Hai node CAN đồng thời truyền khung có ID khác nhau trên bus. Quy tắc tranh chấp nào phù hợp với CAN cổ điển?
A. Khung có thời gian gửi sớm hơn chiếm quyền bus
B. Khung có tốc độ clock cao hơn chiếm quyền bus
C. Khung có payload dài hơn tiếp tục chiếm quyền bus
D. Khung có giá trị ID nhỏ hơn tiếp tục chiếm quyền bus
Đáp án đúng: D

Thiết bị ở chế độ sleep muốn được đánh thức khi nút nhấn đổi trạng thái. Cấu hình nào phù hợp?
A. Chỉ dùng timer PWM chạy ở vòng lặp chính
B. Dùng ngắt ngoài có khả năng đánh thức chế độ sleep
C. Chỉ bật DMA ADC mà không cấp nguồn cho cảm biến
D. Dùng lệnh polling GPIO khi lõi đang ngủ hoàn toàn
Đáp án đúng: B
