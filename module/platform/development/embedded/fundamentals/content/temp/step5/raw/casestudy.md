Nhóm học viên nối LED trực tiếp vào chân GPIO 3,3 V của vi điều khiển và thấy LED sáng mạnh nhưng bo mạch nóng lên; họ cần đánh giá điện trở hạn dòng, chiều mắc LED và dòng tối đa của chân trước khi thử tiếp.
Một bo mạch có LED nối lên nguồn qua điện trở nên LED sáng khi GPIO xuất mức thấp, nhưng chương trình mô phỏng lại giả định mức cao là bật; nhóm cần đối chiếu sơ đồ mạch với trạng thái logic đang dùng.
Nút nhấn nối vào một chân đầu vào nhưng không có điện trở kéo lên hoặc kéo xuống, khiến giá trị đọc nhảy liên tục khi chưa bấm; học viên cần xác định nguyên nhân chân trôi và cách kiểm tra trên mạch thử.
Thiết bị đếm một lần nhấn nút thành bốn đến sáu lần, dù người dùng chỉ tác động một lần; nhóm cần phân biệt dội tiếp điểm cơ học với lỗi vòng lặp đọc GPIO và lựa chọn cách đo phù hợp.
Cảm biến mức nước xuất tín hiệu số 5 V trong khi vi điều khiển chỉ chịu được ngõ vào 3,3 V; trước khi nối trực tiếp, nhóm phải kiểm tra mức điện áp tương thích và giới hạn phần cứng.
Một cảm biến được cấp nguồn từ bộ chuyển đổi riêng và trả tín hiệu về GPIO của bo mạch, nhưng số đo thay đổi bất thường khi hai mạch không nối chung mass; nhóm cần kiểm tra đường tham chiếu tín hiệu.
Bo mạch điều khiển sáu LED và một còi qua các chân GPIO; mỗi chân nằm trong giới hạn dòng riêng nhưng tổng dòng cả cổng vượt thông số, khiến nhóm phải đánh giá ngân sách dòng theo cổng và toàn chip.
Một động cơ nhỏ được cấp trực tiếp từ GPIO, làm chân điều khiển nóng và vi điều khiển khởi động lại khi động cơ ngắt; nhóm cần xem cách tách tải công suất và bảo vệ khỏi xung cảm ứng.
Bo mạch đang đọc cảm biến ổn định thì bộ truyền động bật làm các giá trị ADC nhảy và UART lỗi khung ngẫu nhiên; nhóm cần kiểm tra đường nguồn, tụ lọc và đường hồi dòng thay vì chỉ sửa phần mềm.
Thiết bị chạy bằng pin thường đặt lại lúc phát tín hiệu vô tuyến, dù pin vẫn đo điện áp danh định khi không tải; nhóm cần đo sụt áp khi tải đỉnh và xác minh ngưỡng brown-out của vi điều khiển.
Chương trình hoạt động khi bo được cấp nguồn từ USB máy tính nhưng mất ổn định với pin dự phòng và cảm biến bên ngoài; học viên cần so sánh điện áp, khả năng cấp dòng và cách nối nguồn trên hai cấu hình.
Mạch dùng nhiệt điện trở NTC trong bộ chia áp để đo nhiệt độ, nhưng giá trị ADC tăng khi nhiệt độ giảm trái với đồ thị kỳ vọng; nhóm cần xác minh vị trí NTC trong mạch và quan hệ giữa điện áp với nhiệt độ.
Cảm biến analog có trở kháng ngõ ra cao được lấy mẫu liên tiếp qua ADC; kết quả phụ thuộc kênh đo ngay trước đó, khiến nhóm cần kiểm tra thời gian lấy mẫu và ảnh hưởng tụ lấy mẫu bên trong.
ADC dùng nguồn tham chiếu từ đường cấp 3,3 V, nhưng nguồn thay đổi khi quạt chạy và các phép đo điện áp có độ trôi tương ứng; nhóm cần kiểm tra vai trò điện áp tham chiếu trước khi kết luận cảm biến hỏng.
Vi điều khiển có ADC 10 bit và dải đo 0–3,3 V, nhưng báo cáo nhiệt độ yêu cầu phân biệt rất nhỏ hơn bước lượng tử; học viên cần đánh giá độ phân giải hữu ích so với sai số cảm biến và nhiễu mạch.
Phần mềm quét bốn kênh ADC rất nhanh, và giá trị ở kênh cảm biến áp suất đổi theo thứ tự quét; nhóm cần kiểm tra chuyển mạch kênh, thời gian ổn định và cách thử riêng từng đầu vào.
Cảm biến áp suất đôi khi đưa điện áp cao hơn dải ADC, khiến số đọc cứ nằm ở mức cực đại dù áp suất tiếp tục tăng; nhóm cần phát hiện bão hòa đầu vào và đánh giá bảo vệ điện áp của chân đo.
Hai cảm biến ánh sáng cùng loại cho số ADC khác nhau ở cùng môi trường, nhưng nhóm đang dùng một điểm hiệu chuẩn chung; cần đánh giá sai lệch offset, độ dốc và mức cần hiệu chuẩn từng thiết bị.
Nhóm làm mượt cảm biến gia tốc bằng cửa sổ trung bình rất dài, khiến cảnh báo rung xuất hiện muộn dù đồ thị ít nhiễu; họ cần xem đánh đổi giữa độ ổn định số đo và độ trễ phản ứng.
Cảm biến rung có thành phần thay đổi nhanh, nhưng vi điều khiển chỉ lấy một mẫu mỗi giây nên đồ thị cho thấy dao động chậm giả tạo; nhóm cần đánh giá tần số lấy mẫu so với tín hiệu cần quan sát.
Hai cảm biến I2C cùng chạy ở điện áp 3,3 V nhưng đường SDA và SCL không có điện trở kéo lên, gây mức logic không xác định; học viên cần kiểm tra chế độ chân và yêu cầu điện của bus.
Hai mô-đun cảm biến I2C có cùng địa chỉ mặc định và cùng nối vào một bus, khiến kết quả đọc trộn lẫn; nhóm cần xác nhận địa chỉ thực tế và khả năng đổi địa chỉ hoặc tách bus trên bo.
Sau khi rút nóng một mô-đun I2C, SDA bị giữ ở mức thấp và mọi giao dịch kế tiếp đều treo; nhóm cần kiểm tra tín hiệu bus, điều kiện phục hồi và trạng thái ngoại vi trước khi kết luận mã đọc sai.
Màn hình SPI chỉ hiển thị ký tự rác khi dùng cấu hình clock mặc định, dù dây nối và nguồn đã kiểm tra; nhóm cần đối chiếu chế độ cực tính và pha clock với cách dữ liệu được chốt trên thiết bị.
Bo mạch nối chung MOSI, MISO và SCK cho hai thiết bị SPI nhưng cả hai cùng phản hồi khi giao tiếp, khiến dữ liệu sai; nhóm cần rà tín hiệu chọn chip và trạng thái chân đầu ra của thiết bị không được chọn.
Bảng điều khiển gửi dữ liệu UART tới máy tính ở tốc độ được khai báo là 115200 bps nhưng cửa sổ serial hiển thị ký tự lạ; học viên cần kiểm tra clock thực tế, baud rate và định dạng khung truyền.
Cảm biến đo liên tục gửi bản tin UART dài hơn khả năng xử lý của chương trình, làm mất vài gói khi tần suất tăng; nhóm cần kiểm tra bộ đệm nhận, tốc độ đọc và cách nhận biết khung chưa đủ.
Chân GPIO dự định đọc nút bấm nhưng thực tế đang được cấu hình chức năng UART nên giá trị luôn sai; học viên phải đối chiếu chức năng ghép chân, cấu hình phần mềm và sơ đồ của đúng phiên bản bo.
Đầu ra báo động được đấu theo kiểu open-drain, nhưng đường tín hiệu không lên mức cao sau khi ngừng kéo xuống; nhóm cần kiểm tra điện trở kéo lên và mức điện áp phía thiết bị nhận.
LED điều chỉnh độ sáng bằng PWM trông nhấp nháy ở mức sáng thấp, trong khi giá trị duty cycle thay đổi chính xác; nhóm cần đánh giá tần số PWM, độ phân giải timer và đặc tính quan sát của tải.
Quạt DC được điều khiển PWM qua tầng công suất nhưng khi tăng tần số PWM thì quạt không khởi động ở duty cycle thấp; nhóm cần so sánh đặc tính khởi động tải với điện áp nguồn và cấu hình driver.
Thiết bị dùng vòng lặp kiểm tra trạng thái nút mỗi 100 ms, trong khi xung cảm biến chỉ kéo dài 5 ms, làm bỏ sót nhiều lần kích hoạt; nhóm cần cân nhắc cách thu sự kiện so với polling định kỳ.
Chương trình xử lý tính toán dài trong ngắt timer và sau đó mất dữ liệu UART khi lưu lượng tăng; nhóm cần kiểm tra thời gian thực thi ngắt, mức ưu tiên và độ trễ xử lý sự kiện ngoại vi.
Biến đếm xung được cập nhật trong hàm ngắt nhưng màn hình chính thỉnh thoảng hiển thị giá trị cũ; nhóm cần phân tích chia sẻ biến giữa ngắt và vòng chính thay vì chỉ tăng tần suất làm mới.
Vi điều khiển 8 bit cập nhật bộ đếm 16 bit trong ngắt, còn chương trình chính đọc bộ đếm thành hai byte và đôi khi nhận giá trị nhảy bất thường; học viên cần tìm nguy cơ đọc không nguyên tử.
Timer được dùng tạo nhịp 1 ms nhưng đồng hồ thực nghiệm chạy chậm gấp hai lần, dù bộ đếm timer vẫn tăng; nhóm cần xác minh nguồn clock, prescaler và chu kỳ cập nhật của timer.
Thiết bị ghi thời gian chạy trong bộ đếm không dấu kích thước nhỏ và hoạt động sai sau một số giờ liên tục; nhóm cần kiểm tra hiện tượng tràn bộ đếm và cách so chênh lệch thời gian qua điểm tràn.
Chương trình giả định bo dùng thạch anh ngoài 16 MHz, nhưng bo phiên bản mới chỉ có dao động nội và UART truyền sai tốc độ; nhóm cần đối chiếu cấu hình oscillator với linh kiện thực tế.
Sau khi bật PLL để nâng xung CPU, giao tiếp UART và tốc độ PWM cùng thay đổi dù các hệ số chia không sửa; nhóm cần lập lại cây xung và nguồn clock riêng của từng ngoại vi.
Thiết bị ngủ tiết kiệm điện giữa hai lần đo, nhưng timer dùng để thức dậy cũng bị dừng trong chế độ ngủ đã chọn; học viên cần đối chiếu trạng thái clock ngoại vi và nguồn ngắt đánh thức.
Thiết bị thức dậy, bật nguồn cảm biến rồi lấy ADC ngay lập tức, làm mẫu đầu sai còn những mẫu sau bình thường; nhóm cần xác định thời gian khởi động cảm biến và ổn định nguồn tham chiếu.
Watchdog đặt lại bộ điều khiển khi chương trình thực hiện ghi bộ nhớ lâu, nhưng không đặt lại khi chạy mô phỏng đơn giản; nhóm cần khảo sát luồng phục vụ watchdog và điểm chặn trong vận hành thực.
Bo mạch thi thoảng khởi động lại nhưng nhật ký chỉ ghi dòng chào mừng sau reset; nhóm cần thu thập cờ nguyên nhân reset và tương quan thời điểm với tải nguồn, watchdog hoặc chân reset.
Học viên nạp firmware mới nhưng khi bật nguồn bo vẫn chạy ứng dụng cũ do vùng bootloader và ứng dụng được cấu hình khác địa chỉ; cần xác định vùng khởi động và trình tự chuyển quyền điều khiển.
Tập tin ánh xạ bộ nhớ cho thấy chương trình dùng Flash gần đầy trong khi RAM còn nhiều, nhưng nhóm tưởng hai tài nguyên là một; cần xác định nơi lưu mã lệnh, hằng số và biến thay đổi khi chạy.
Nhóm đọc một thanh ghi ngoại vi bằng địa chỉ trong sơ đồ bộ nhớ, nhưng giá trị không đổi khi tín hiệu GPIO thay đổi; cần kiểm tra đúng vùng thanh ghi, clock ngoại vi và chế độ chân.
Chương trình dùng biến bình thường để đọc trạng thái từ thanh ghi phần cứng, và bản biên dịch tối ưu không còn đọc lại khi chờ sự kiện; nhóm cần xem cách khai báo dữ liệu có thể thay đổi ngoài luồng thực thi.
Ngắt ngoài được cấu hình đúng chân nhưng chương trình không nhảy vào hàm phục vụ sau khi nạp; học viên cần kiểm tra bảng vector ngắt, tên nguồn ngắt và điều kiện cho phép ngắt.
Sau khi bổ sung thư viện hiển thị, báo cáo liên kết cho biết vùng RAM không đủ dù kích thước Flash vẫn còn; nhóm cần xác định vùng dữ liệu tĩnh, stack và yêu cầu bộ nhớ của chương trình.
Chương trình đặt một mảng lớn làm biến cục bộ trong hàm xử lý mẫu, khiến bo reset chỉ khi cảm biến gửi gói dài; nhóm cần kiểm tra dung lượng stack và sự chồng lấn với vùng dữ liệu khác.
Thiết bị tạo và hủy nhiều khối dữ liệu động trong vài ngày, sau đó đôi khi không cấp phát được dù tổng RAM còn; nhóm cần phân tích phân mảnh heap và lựa chọn cách quản lý bộ nhớ đơn giản hơn.
Thiết bị lưu cấu hình ngưỡng báo động vào Flash mỗi giây sau khi đọc cảm biến, dẫn tới rủi ro hết chu kỳ ghi; học viên cần đánh giá tần suất thay đổi thực và độ bền bộ nhớ không mất dữ liệu.
Trong lúc cập nhật chương trình qua giao tiếp nối tiếp, nguồn pin bị ngắt giữa chừng khiến bo không vào ứng dụng; nhóm cần phân tích vùng chương trình, tính toàn vẹn bản nạp và khả năng khôi phục an toàn.
Sơ đồ chân của bo bản B đổi chân LED và cảm biến so với bản A, nhưng tài liệu thực hành vẫn dùng chân cũ khiến mô phỏng đúng mà bo thật không hoạt động; nhóm cần đối chiếu phiên bản phần cứng.
Một cảm biến hoạt động tốt khi dùng pin trên bo mở rộng nhưng sai số tăng khi dùng dây tín hiệu dài trên breadboard; nhóm cần xem trở kháng đường dây, nhiễu và chất lượng nối mass.
Mô phỏng cho nút nhấn chuyển trạng thái tức thời còn bo thật xuất hiện nhiều cạnh tín hiệu gần nhau; nhóm cần tạo phép đo so sánh để phân biệt sai lệch mô hình mô phỏng với dội tiếp điểm thực.
Trong mô phỏng cảm biến điện áp luôn sạch và đều, nhưng bo thật ghi nhận nhiễu xung khi bật relay; nhóm cần đánh giá tác động chuyển mạch tải và giới hạn của giả định mô phỏng.
Học viên tạm dừng chương trình ở breakpoint và sau khi tiếp tục thì watchdog reset bo, trong khi chạy liên tục không lỗi; nhóm cần xác định tương tác giữa thời gian debug và bộ đếm watchdog.
Một chân được chọn làm GPIO điều khiển còi lại là chân giao tiếp debug của bo, khiến quá trình nạp firmware mất kết nối; nhóm cần kiểm tra chức năng ưu tiên chân và khả năng bảo toàn giao tiếp nạp.
Đầu đo nhiệt độ gắn sát bộ ổn áp nên báo cao hơn môi trường khi thiết bị chạy lâu, dù thuật toán chuyển đổi ADC ổn định; nhóm cần phân biệt ảnh hưởng vị trí lắp với sai số cảm biến.
Hai cảm biến độ ẩm cùng loại lệch nhau khoảng 8% ở phòng kiểm tra, nhưng chỉ được chỉnh theo một điểm chuẩn; nhóm cần xây tình huống đo kiểm nhiều điểm để đánh giá sai lệch và độ lặp.
Thiết bị đọc cảm biến theo lịch 10 ms nhưng giao tiếp gửi dữ liệu mất 30 ms và làm chu kỳ lấy mẫu không đều; nhóm cần đo độ trễ, lập lịch đơn giản và ảnh hưởng đến dấu thời gian của mẫu.
Hệ thống cảnh báo bật khi nhiệt độ vừa vượt ngưỡng rồi tắt ngay khi giảm rất ít, gây đóng cắt liên tục gần ngưỡng; nhóm cần đánh giá nhiễu đo và cách tổ chức trạng thái cảnh báo ổn định.
Vi điều khiển cần đọc hai cảm biến analog và kích hoạt còi khi quá ngưỡng, nhưng dòng cấp từ cổng USB không đủ trong lúc tất cả thiết bị bật; nhóm cần tính ngân sách công suất cho cả mạch.
Một mẫu thử có cảm biến, nút nhấn và LED đều chạy riêng lẻ, nhưng khi ghép thì xung nhịp điều khiển LED làm thời điểm đọc cảm biến bị dao động; nhóm cần theo dõi tương tác timer và lịch lấy mẫu.