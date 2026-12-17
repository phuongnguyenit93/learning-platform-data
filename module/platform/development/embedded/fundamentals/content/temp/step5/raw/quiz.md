Đặc điểm nào mô tả đúng nhất hệ thống nhúng trong một sản phẩm điện tử?
A. Chỉ chạy ứng dụng văn phòng độc lập với phần cứng nhúng.
B. Được thiết kế cho chức năng chuyên biệt của thiết bị.
C. Luôn dùng hệ điều hành đa nhiệm như máy tính.
D. Chỉ xử lý dữ liệu đã thu thập từ máy chủ ngoài.
Đáp án đúng: B

Điểm khác biệt thường gặp của vi điều khiển so với bộ vi xử lý ứng dụng là gì?
A. Phải có hệ điều hành ngoài mới đọc được các chân I/O.
B. Tích hợp CPU, bộ nhớ và nhiều ngoại vi trên chip.
C. Luôn cần bộ nhớ ngoài để lưu toàn bộ lệnh chương trình.
D. Thường không tích hợp bộ nhớ chương trình trên chip.
Đáp án đúng: B

Vùng nhớ nào thường lưu chương trình để vi điều khiển giữ được sau khi mất nguồn?
A. Flash không mất dữ liệu khi ngắt nguồn cấp.
B. SRAM giữ nguyên nội dung chương trình khi mất nguồn.
C. ROM chỉ giữ lệnh cho tới lần khởi động lại CPU.
D. EEPROM luôn là vùng bắt buộc chứa mã thực thi.
Đáp án đúng: A

Trong cơ chế memory-mapped I/O, chương trình điều khiển ngoại vi theo cách nào?
A. Đọc tệp hệ thống để giao tiếp với từng chân GPIO ngoại vi.
B. Truy cập các cổng I/O qua số cổng tách khỏi bộ nhớ.
C. Đọc ghi các địa chỉ được ánh xạ thành thanh ghi.
D. Truyền lệnh nối tiếp tới chip ngoại vi bằng giao thức.
Đáp án đúng: C

Trên nhiều vi điều khiển, stack được sử dụng chủ yếu cho thông tin nào?
A. Dữ liệu cục bộ và ngữ cảnh phục vụ lời gọi hàm.
B. Nội dung firmware bất biến được nạp vào Flash lúc khởi động.
C. Mẫu cảm biến luôn tồn tại sau khi mất điện.
D. Mọi thanh ghi cấu hình ngoại vi trong chip.
Đáp án đúng: A

Từ khóa volatile trong C giúp ích gì khi truy cập thanh ghi phần cứng?
A. Biến mọi thao tác đọc và ghi thanh ghi thành nguyên tử.
B. Bảo đảm ngoại vi trả về giá trị hợp lệ.
C. Giữ các lần truy cập cần thiết khỏi bị tối ưu bỏ.
D. Ngăn mọi luồng và ngắt tranh chấp cùng dữ liệu.
Đáp án đúng: C

Trên CPU 8 bit, bộ đếm 32 bit cập nhật trong ISR có thể bị đọc dở dang; cách nào phù hợp?
A. Đọc từng byte hai lần rồi luôn lấy lần đầu.
B. Bảo vệ đoạn đọc đa byte bằng vùng tới hạn.
C. Dùng kiểu uint32_t rồi đọc toàn bộ bộ đếm một lần.
D. Chỉ đặt volatile rồi coi lần đọc là nguyên tử.
Đáp án đúng: B

Khi muốn đặt riêng bit thứ ba của thanh ghi điều khiển mà giữ các bit khác, nên dùng thao tác nào?
A. AND với mặt nạ chứa riêng bit thứ ba.
B. XOR với mặt nạ chứa riêng bit thứ ba.
C. Ghi trực tiếp mặt nạ vào toàn bộ thanh ghi.
D. OR với mặt nạ chứa riêng bit thứ ba.
Đáp án đúng: D

Nút nhấn nối GPIO xuống GND và bật điện trở kéo lên nội; trạng thái thường đọc được là gì?
A. Không nhấn là 0, nhấn là 1 do điện trở kéo xuống.
B. Không nhấn bị trôi nổi, nhấn là 0 theo GND.
C. Không nhấn là 1, nhấn là 0 theo mức logic.
D. Không nhấn là 1, nhấn chỉ đổi khi bật ngắt.
Đáp án đúng: C

Khi dùng chân GPIO để điều khiển LED, vì sao cần điện trở hạn dòng nối tiếp?
A. Để giới hạn dòng qua LED và chân xuất tín hiệu.
B. Để tạo xung PWM khi chân GPIO phát mức cao.
C. Để giữ chân GPIO ở mức cao dù cấu hình là ngõ vào.
D. Để tạo pull-up cho ngõ vào thay vì hạn dòng.
Đáp án đúng: A

Nút cơ tạo nhiều cạnh điện trong vài mili giây sau một lần nhấn; giải pháp đo nhấn nào phù hợp?
A. Đếm mọi cạnh thành một lần nhấn riêng.
B. Tăng tốc clock CPU để loại bỏ hoàn toàn độ dội cơ học.
C. Dùng ADC để phân biệt các cạnh dội cơ học.
D. Chỉ xác nhận trạng thái sau khoảng ổn định.
Đáp án đúng: D

Khác biệt cơ bản giữa ngắt theo cạnh và ngắt theo mức tín hiệu là gì?
A. Ngắt cạnh chỉ hoạt động khi CPU ở chế độ ngủ sâu và dừng timer.
B. Ngắt cạnh dựa chuyển mức, ngắt mức dựa mức đang giữ.
C. Ngắt mức chỉ được kích hoạt khi có cạnh lên.
D. Ngắt mức luôn phát một lần dù tín hiệu còn giữ.
Đáp án đúng: B

Vì sao ISR thường cần thực hiện nhanh và chuyển phần việc dài về vòng lặp chính?
A. Để tránh phải dùng bộ đệm nhận dữ liệu ngoại vi.
B. Để giảm độ trễ ngắt và tránh chặn tác vụ khác.
C. Để buộc CPU chuyển về xung nhịp thấp nhất khi xử lý ngắt.
D. Để ISR chờ bận tới khi ngoại vi sẵn sàng.
Đáp án đúng: B

Điều gì phân biệt polling với xử lý bằng ngắt khi theo dõi sự kiện nút nhấn?
A. Polling luôn có thời gian phản hồi bằng 0.
B. Polling không cần CPU đọc trạng thái thiết bị.
C. Polling kiểm tra định kỳ, ngắt gọi xử lý khi có tín hiệu.
D. Ngắt xảy ra chỉ khi CPU chủ động đọc thanh ghi GPIO.
Đáp án đúng: C

Watchdog timer thường được dùng cho mục đích nào trong firmware nhúng?
A. Phát hiện chương trình kẹt và kích hoạt phục hồi.
B. Để tạo tín hiệu PWM định kỳ từ xung timer.
C. Để kiểm tra bit parity của khung UART mới nhận.
D. Để lưu một bản sao firmware trước khi CPU ngủ.
Đáp án đúng: A

Brown-out reset giúp bảo vệ hoạt động vi điều khiển trong trường hợp nào?
A. Khi nhiệt độ cảm biến vượt ngưỡng giới hạn trong mạch đo.
B. Khi CPU chạy vượt tần số clock tối đa cho phép.
C. Khi chương trình kẹt do vòng lặp chờ vô hạn.
D. Khi điện áp nguồn thấp hơn ngưỡng vận hành an toàn.
Đáp án đúng: D

Ưu điểm thường thấy của timer ngoại vi so với vòng trễ rỗng trong phần mềm là gì?
A. Timer phần cứng luôn đồng bộ theo giờ UTC.
B. Timer phần cứng không chịu ảnh hưởng từ clock.
C. Đếm chu kỳ xung ổn định hơn trước tải CPU thay đổi.
D. Vòng trễ luôn chính xác dù CPU thay đổi xung nhịp.
Đáp án đúng: C

Duty cycle của xung PWM được định nghĩa như thế nào?
A. Tỷ lệ tần số PWM so với tần số clock CPU.
B. Phần thời gian mức cao trong mỗi chu kỳ PWM.
C. Tổng số cạnh lên của tín hiệu trong một giây.
D. Giá trị điện áp tối đa trên chân phát xung.
Đáp án đúng: B

ADC trên vi điều khiển thực hiện thao tác cơ bản nào?
A. Tạo điện áp analog từ mã số ở đầu vào.
B. Đếm số xung từ cảm biến tốc độ đầu vào.
C. Đọc tuần tự bit trên một giao thức nối tiếp.
D. Lượng tử hóa điện áp đầu vào thành mã số.
Đáp án đúng: D

Vì sao điện áp tham chiếu của ADC cần được biết khi đổi mã đo thành điện áp?
A. Nó xác định thang điện áp tương ứng với mã ADC.
B. Nó thiết lập tần số lấy mẫu cho ngoại vi ADC.
C. Nó quyết định độ rộng thanh ghi kết quả ADC.
D. Nó đặt số kênh đầu vào vật lý của bộ ADC.
Đáp án đúng: A

Hai cảm biến I2C có cùng địa chỉ cố định trên một bus; cách xử lý thường phù hợp là gì?
A. Tăng baud UART của cả hai cảm biến lên.
B. Đổi chiều dây SDA và SCL của một cảm biến.
C. Gộp dữ liệu hai cảm biến thành một thanh ghi.
D. Dùng bộ chọn kênh I2C hoặc bus tách biệt.
Đáp án đúng: D

Trong giao tiếp SPI phổ biến, vai trò nào thường thuộc về thiết bị master?
A. Chỉ nhận dữ liệu mà không tạo xung đồng hồ.
B. Tạo clock và chọn thiết bị qua tín hiệu CS.
C. Luôn có địa chỉ 7 bit như thiết bị I2C.
D. Bắt tay ACK sau từng byte như thiết bị trên bus I2C.
Đáp án đúng: B

Hai UART có cùng dây nối nhưng khung dữ liệu đọc sai; cấu hình nào nên đối chiếu trước?
A. Tần số xung SPI và chế độ phân cực clock.
B. Địa chỉ thiết bị và tốc độ truyền trên bus I2C.
C. Baud rate, số bit dữ liệu, parity và stop bit.
D. Số bit của khung CAN và mã định danh dữ liệu.
Đáp án đúng: C

Một cảm biến xuất tín hiệu logic 5 V còn MCU chỉ chịu tối đa 3,3 V trên chân vào; biện pháp nào đúng?
A. Nối thẳng vì logic cao luôn tương thích.
B. Đổi chương trình để bỏ qua mức điện áp.
C. Chỉ tăng điện trở kéo lên ngay tại chân MCU.
D. Dùng mạch chuyển mức tương thích giữa hai phía.
Đáp án đúng: D

Cảm biến nhiệt độ có sai lệch offset và hệ số khuếch đại; phương án hiệu chuẩn nào phù hợp?
A. Đo các mốc chuẩn để ước lượng offset và gain.
B. Chỉ làm tròn giá trị sau mỗi lần đọc cảm biến.
C. Thay mọi mẫu đo bằng giá trị cuối của lần trước.
D. Tăng số mẫu đọc để xóa hết sai lệch gain hệ thống.
Đáp án đúng: A

Bộ lọc thông thấp làm mượt nhiễu nhanh trong tín hiệu cảm biến; đánh đổi thường gặp là gì?
A. Tăng số bit ADC mà không đổi tốc độ lấy mẫu.
B. Làm mọi xung nhiễu trở thành mức logic cao.
C. Tạo thời gian đáp ứng chậm hơn với biến động thật.
D. Bỏ hoàn toàn sự cần thiết phải hiệu chuẩn.
Đáp án đúng: C

Lấy mẫu tín hiệu cảm biến biến thiên nhanh ở tần số quá thấp dễ gây hiện tượng nào?
A. Tần số tín hiệu thu được luôn tăng khi lấy mẫu chậm.
B. Aliasing làm tần số quan sát khác thực tế.
C. Bộ lọc số khôi phục mọi thành phần tần số bị mất.
D. Biên độ tín hiệu không phụ thuộc tần số lấy mẫu.
Đáp án đúng: B

Khi hiệu chuẩn một cảm biến đo áp suất, cách kiểm chứng nào có cơ sở nhất?
A. Dùng áp suất danh định ghi trên nhãn cảm biến làm chuẩn.
B. So các mẫu cảm biến với giá trị nó tự ước lượng.
C. Tăng số mẫu đọc mà không có giá trị tham chiếu.
D. So kết quả với thiết bị chuẩn ở nhiều điểm đo.
Đáp án đúng: D

Dao động clock sai lệch nhiều so với cấu hình có thể gây hệ quả gì ở giao tiếp UART?
A. Bộ đệm UART tự khắc phục được mọi lỗi lệch baud.
B. Bit parity tự động sửa lệch clock của UART.
C. UART tự đồng bộ clock hai bên qua cùng dây RX.
D. Sai tốc độ baud thực và phát sinh lỗi khung.
Đáp án đúng: D

Prescaler trong bộ định thời phần cứng có vai trò gì?
A. Chọn mức tràn của bộ đếm bằng thanh ghi.
B. Chia xung đầu vào trước khi tăng bộ đếm.
C. Lựa chọn nguồn clock ngoài cho timer ngoại vi.
D. Phát ngắt ngay tại mọi cạnh clock đầu vào.
Đáp án đúng: B

Vì sao phải bật clock cho ngoại vi GPIO trên những vi điều khiển có cơ chế clock gating?
A. Để khối ngoại vi nhận xung hoạt động trước cấu hình.
B. Để tăng điện áp đầu ra GPIO khi bật ngoại vi.
C. Để cấu hình chân mà không cần chọn chế độ I/O.
D. Để ghi cấu hình trước khi ngoại vi nhận clock.
Đáp án đúng: A

Để giảm tiêu thụ năng lượng khi MCU chờ cảm biến, phương án nào phù hợp nhất?
A. Đọc GPIO liên tục bằng vòng lặp không chờ.
B. Luôn bật mọi khối ngoại vi ở xung tối đa.
C. Vào chế độ ngủ và cấu hình nguồn đánh thức.
D. Dùng vòng lặp trễ để CPU hoạt động thưa hơn.
Đáp án đúng: C

Tác dụng chính của tụ decoupling gần chân nguồn vi điều khiển là gì?
A. Cấp dòng tức thời và giảm nhiễu trên đường nguồn.
B. Thay bộ ổn áp để tạo đúng mọi mức điện áp.
C. Lọc nhiễu bằng cách mắc tụ nối tiếp vào đường TX.
D. Tăng công suất phát của tất cả chân GPIO.
Đáp án đúng: A

Vì sao hai bo mạch truyền tín hiệu mức logic thường cần nối chung mass tham chiếu?
A. Để thay dây xung clock bằng mốc điện áp chung.
B. Để hai phía dùng điện áp cao thấp bất kỳ an toàn.
C. Để loại bỏ hoàn toàn nhiễu trên mọi đường tín hiệu.
D. Vì cần mốc điện áp chung để đọc mức tín hiệu.
Đáp án đúng: D

Khi cấp nguồn cho một bo mạch, biện pháp nào hạn chế hư hỏng do đấu ngược cực?
A. Dùng mạch chống đảo cực phù hợp tại nguồn vào.
B. Chỉ dùng tụ lọc lớn để hấp thụ dòng đảo cực.
C. Lắp cầu chì thường mà không có phần tử chặn cực đảo.
D. Đặt điện trở nối tiếp để chặn mọi áp ngược.
Đáp án đúng: A

Quá trình nạp firmware vào bo mạch thường thực hiện việc gì?
A. Sao chép dữ liệu cảm biến vào vùng RAM đang chạy.
B. Khởi động lại MCU và giữ nguyên mã Flash cũ.
C. Ghi ảnh chương trình hợp lệ vào bộ nhớ thực thi.
D. Sao chép tệp nguồn C trực tiếp vào SRAM để chạy.
Đáp án đúng: C

Khi gỡ lỗi trên bo qua SWD hoặc JTAG, khả năng nào hữu ích hơn việc chỉ nhấp nháy LED?
A. Tự phát hiện và thay thế chân GPIO hỏng phần cứng.
B. Đặt breakpoint và xem thanh ghi lúc tạm dừng.
C. Tự sửa mã nguồn C khi gặp mọi lỗi thực thi.
D. Tự hiệu chuẩn mọi cảm biến analog qua lệnh debug.
Đáp án đúng: B

Giới hạn nào quan trọng khi dùng trình mô phỏng ngoại vi thay cho bo mạch thật?
A. Mô phỏng bảo đảm mọi nhiễu điện giống bo thật.
B. Mô phỏng thay thế hoàn toàn việc đo điện nguồn.
C. Mô phỏng chỉ bắt lỗi cú pháp, không thể chạy firmware.
D. Mô hình có thể thiếu sai số điện và thời gian thực.
Đáp án đúng: D

Muốn kiểm chứng bộ lọc dội nút nhấn cả trên bo và trong mô phỏng, nên thu thập gì?
A. Số mẫu nút ghi được trong thời gian thử nghiệm.
B. Số lần ngắt sau một lần nhấn nút cơ học.
C. Dấu thời gian cạnh nút và sự kiện nhấn hợp lệ.
D. Chu kỳ lấy mẫu nút và thời gian giữ phím.
Đáp án đúng: C

Để người khác lặp lại phép đo ADC trên bo mạch, cần ghi lại bộ thông tin nào?
A. Phiên bản firmware, sơ đồ nối, nguồn và mẫu đo.
B. Sơ đồ nối cảm biến nhưng thiếu thông số nguồn đo.
C. Bản firmware nhưng thiếu thông số tham chiếu ADC.
D. Giá trị trung bình đo được mà không lưu mẫu gốc.
Đáp án đúng: A
