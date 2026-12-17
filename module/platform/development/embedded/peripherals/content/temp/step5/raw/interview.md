Khi cấu hình một chân GPIO làm ngõ ra, bạn phân biệt chế độ push-pull và open-drain như thế nào, và trường hợp nào cần điện trở kéo ngoài?
Một nút nhấn nối đến GPIO thỉnh thoảng cho giá trị không ổn định khi chưa bấm; bạn sẽ chọn pull-up hay pull-down và kiểm tra sơ đồ điện ra sao?
Nếu các chân GPIO dùng chung chức năng khởi động của vi điều khiển, bạn sẽ thiết kế trạng thái mặc định thế nào để tránh thay đổi chế độ boot ngoài ý muốn?
Khi điều khiển trực tiếp LED và transistor bằng GPIO, bạn sẽ kiểm tra giới hạn dòng trên mỗi chân và tổng dòng của cả cổng như thế nào?
Một công tắc cơ tạo nhiều lần thay đổi mức trong vài mili giây khi bấm; bạn sẽ thiết kế và kiểm chứng giải pháp chống dội ở phần cứng hoặc firmware ra sao?
Một chân đầu vào nối cáp dài liên tục phát hiện mức cao giả khi motor khởi động; bạn sẽ lần lượt kiểm tra nhiễu, trở kháng, mức logic và cấu hình GPIO thế nào?
Khi hai tác vụ có thể cùng sửa các bit khác nhau trên một thanh ghi cổng, vì sao thao tác đọc–sửa–ghi có thể gây mất cập nhật và bạn sẽ tránh ra sao?
Một chân vi điều khiển có nhiều alternate function như timer và SPI; bạn sẽ kiểm tra ánh xạ chân, cấu hình mux và xung clock ngoại vi như thế nào?
Khi cảm biến phát tín hiệu mức 5 V nhưng GPIO chỉ chấp nhận 3,3 V, bạn sẽ xác minh tính tương thích điện áp và chọn giao tiếp an toàn ra sao?
Sau khi vi điều khiển thức dậy từ chế độ ngủ sâu, một số chân không giữ mức ngõ ra như trước; bạn sẽ kiểm tra miền nguồn và trình tự khôi phục cấu hình thế nào?
Một chân GPIO điều khiển relay làm hệ thống đôi lúc reset lúc bật tải; bạn sẽ phân tích đường dòng, diode bảo vệ và nhiễu nguồn ra sao?
Bạn sẽ xác định trạng thái an toàn của các chân điều khiển tải trong thời gian reset, bootloader và trước khi firmware cấu hình xong như thế nào?
Một đầu vào cần phát hiện cả cạnh lên và cạnh xuống nhưng tín hiệu chứa xung nhiễu ngắn; bạn sẽ chọn trigger, lọc và ngắt như thế nào?
Khi hai GPIO cùng ánh xạ vào một đường EXTI hoặc một bộ điều khiển ngắt có hạn chế, bạn sẽ kiểm tra khả năng cấu hình đồng thời ra sao?
Một chương trình bị ngắt GPIO liên tục khi nút nhấn giữ nguyên trạng thái; bạn sẽ phân biệt ngắt theo cạnh, theo mức và cờ pending thế nào?
Trong ISR của một cảm biến tốc độ, tại sao bạn cần hạn chế xử lý dài và nên chuyển công việc nặng sang luồng xử lý chính như thế nào?
Khi ngắt xảy ra nhanh hơn thời gian xử lý ISR, bạn sẽ đo và phát hiện hiện tượng mất sự kiện hoặc quá tải CPU như thế nào?
Một bộ đếm xung nhận giá trị sai khi ISR và vòng lặp chính cùng truy cập biến nhiều byte; bạn sẽ xem xét tính nguyên tử và đồng bộ dữ liệu ra sao?
Khi sử dụng volatile cho biến được ISR cập nhật, volatile giúp điều gì và còn những vấn đề cạnh tranh dữ liệu nào bạn phải giải quyết?
Một ngắt có độ ưu tiên thấp bị trì hoãn lâu vì tác vụ ngắt khác liên tục kích hoạt; bạn sẽ phân tích thứ tự ưu tiên và độ trễ đáp ứng thế nào?
Bạn sẽ so sánh polling và interrupt-driven I/O theo độ trễ, công suất tiêu thụ và tải CPU cho một nút nhấn ít hoạt động như thế nào?
Một bộ điều khiển treo sau khi bật ngắt của ngoại vi dù dữ liệu vẫn đến; bạn sẽ kiểm tra cờ ngắt, thao tác xóa cờ và nguồn kích hoạt lặp ra sao?
Nếu ngắt cạnh xảy ra trong lúc firmware vô hiệu hóa ngắt ngắn hạn, bạn sẽ xác định phần cứng có lưu sự kiện pending và nguy cơ mất xung như thế nào?
Một hệ thống cần đo độ trễ từ xung đầu vào đến thay đổi GPIO đầu ra; bạn sẽ bố trí điểm đo logic analyzer và đánh giá jitter của ISR ra sao?
Khi dùng timer với xung clock gốc, prescaler và auto-reload, bạn sẽ suy ra tần số cập nhật và kiểm tra sai số do giới hạn độ rộng bộ đếm như thế nào?
Một timer 16 bit cần tạo chu kỳ dài hơn giới hạn đếm khi dùng độ phân giải một micro giây; bạn sẽ lựa chọn prescaler hoặc cơ chế mở rộng đếm thế nào?
Một bộ đo chu kỳ xung nhận sai lệch khi timer tràn giữa hai cạnh; bạn sẽ xử lý overflow và tính chênh lệch timestamp như thế nào?
Khi cần đo độ rộng xung ở chân đầu vào, bạn sẽ cấu hình input capture khác với việc đọc GPIO theo polling ra sao?
Một encoder quay tạo hai kênh A/B lệch pha; bạn sẽ dùng timer encoder mode để xác định hướng và số bước như thế nào?
Bạn sẽ phân biệt thời điểm phát update event của timer với thời điểm giá trị thanh ghi preload được áp dụng trong một ứng dụng thời gian thực ra sao?
Một hệ thống lên lịch lấy mẫu cảm biến mỗi 1 ms bằng timer, nhưng thời điểm lấy mẫu đo được không đều; bạn sẽ kiểm tra jitter do ISR và ưu tiên ngắt thế nào?
Khi MCU chuyển sang clock source khác trong lúc hoạt động, bạn sẽ xác định những timer nào bị ảnh hưởng và cần tính lại thông số nào?
Một bộ đếm thời gian dựa trên clock có sai số vài chục ppm; bạn sẽ ước tính sai lệch tích lũy của timestamp sau nhiều giờ và cách hiệu chuẩn như thế nào?
Một ứng dụng cần đồng bộ khởi đầu ADC và PWM theo timer chung; bạn sẽ sử dụng trigger phần cứng để giảm lệch pha như thế nào?
Khi hai timer cần chạy đồng bộ theo tỷ lệ tần số cố định, bạn sẽ xem xét master–slave trigger và kiểm chứng pha bằng tín hiệu đo ra sao?
Một tín hiệu PWM có tần số 20 kHz và độ phân giải duty cycle theo timer; bạn sẽ tính ARR và compare value từ timer clock như thế nào?
Bạn sẽ so sánh PWM edge-aligned và center-aligned theo phổ hài, thời điểm chuyển mạch và tần số hiệu dụng như thế nào?
Một bộ điều khiển động cơ cần đảo duty cycle mượt mà nhưng xảy ra glitch khi ghi compare register; bạn sẽ dùng preload và thời điểm cập nhật như thế nào?
Khi điều khiển cầu H, bạn sẽ cấu hình hai ngõ PWM bổ sung và dead time để tránh dẫn chéo transistor ra sao?
Một LED được điều khiển bằng PWM và gây nhấp nháy thấy rõ khi camera quay; bạn sẽ đánh giá tần số PWM và hiệu ứng lấy mẫu hình ảnh như thế nào?
Một servo nhận xung điều khiển có độ rộng xác định trong khung chu kỳ; bạn sẽ thiết lập timer để điều chỉnh độ rộng xung độc lập với tần số khung ra sao?
Khi thay đổi tần số PWM của quạt, duty cycle không đổi nhưng tốc độ và tiếng ồn thay đổi; bạn sẽ phân tích đặc tính tải và miền hoạt động ra sao?
Một bộ chuyển đổi công suất dùng PWM muốn cập nhật duty cycle đúng biên chu kỳ; bạn sẽ tránh việc ghi thanh ghi gây xung bất thường giữa chu kỳ như thế nào?
Nếu chân PWM được cấu hình alternate function nhưng không xuất xung, bạn sẽ kiểm tra clock timer, cấu hình kênh và enable ngõ ra theo thứ tự nào?
Một motor yêu cầu giới hạn duty cycle và dừng an toàn khi có lỗi; bạn sẽ cấu hình break input hoặc logic fault để ngừng PWM nhanh như thế nào?
Bạn sẽ đánh giá sai số do lượng tử hóa duty cycle ở tần số PWM rất cao và quyết định đánh đổi với độ phân giải điều khiển như thế nào?
Khi đo duty cycle thực của PWM có điện dung tải lớn, bạn sẽ phân biệt giá trị thanh ghi so sánh với dạng sóng tại chân bằng oscilloscope ra sao?
Một ADC 12 bit dùng tham chiếu 3,3 V đo điện áp 1,65 V; bạn sẽ ước lượng mã số lý tưởng và giới hạn độ phân giải như thế nào?
Một ADC đọc điện áp từ cảm biến trở kháng nguồn cao, nhưng kết quả thấp bất thường khi thời gian sample ngắn; bạn sẽ đánh giá thời gian nạp tụ lấy mẫu ra sao?
Khi nhiều kênh ADC được quét tuần tự, bạn sẽ phân biệt tốc độ lấy mẫu mỗi kênh với tổng tốc độ chuyển đổi và thời gian chuyển kênh như thế nào?
Một cảm biến 0–5 V nối vào ADC đầu vào 0–3,3 V; bạn sẽ xây mạng chia áp, kiểm tra độ chính xác và bảo vệ quá áp như thế nào?
Một bản ghi ADC có nhiễu định kỳ cùng tần số chuyển mạch PWM; bạn sẽ chọn thời điểm trigger ADC, nối đất và lọc tương tự ra sao?
Khi dùng oversampling ADC để tăng độ phân giải hiệu dụng, điều kiện về nhiễu và giới hạn độ chính xác tuyệt đối nào cần được kiểm tra?
Bạn sẽ phân biệt độ phân giải danh định của ADC với ENOB, INL, DNL và sai số offset/gain khi đánh giá dữ liệu cảm biến như thế nào?
Một ADC đo cảm biến nhiệt độ ratiometric dùng cùng nguồn để kích thích cảm biến và làm Vref; bạn sẽ giải thích tác động khi nguồn biến thiên thế nào?
Trong chế độ ADC continuous conversion, dữ liệu đọc được bị ghi đè trước khi phần mềm xử lý; bạn sẽ dùng ngắt hoặc DMA để tránh mất mẫu ra sao?
Khi cần đo dòng điện vào một thời điểm xác định trong chu kỳ PWM, bạn sẽ đồng bộ thời điểm sample với dead time và xung nhiễu như thế nào?
Một hệ thống đo tín hiệu chậm chỉ cần 100 mẫu/s nhưng ADC chạy hàng trăm nghìn mẫu/s; bạn sẽ chọn lọc chống alias và chiến lược giảm tốc độ dữ liệu ra sao?
Khi ADC có bộ hiệu chuẩn nội và cảm biến có sai số riêng, bạn sẽ thiết kế quy trình hiệu chuẩn hai tầng và quản lý hệ số thế nào?
Một DAC 12 bit dùng Vref 3,3 V tạo ngõ ra analog; bạn sẽ suy ra điện áp theo code và kiểm tra sai số offset, gain như thế nào?
Một DAC cấp tín hiệu tham chiếu cho mạch ngoài có trở kháng đầu vào thấp, khiến điện áp ra tụt; bạn sẽ kiểm tra khả năng tải và dùng buffer ra sao?
Khi tạo sóng sin bằng DAC và DMA từ bảng mẫu, bạn sẽ xác định tốc độ cập nhật, tần số sóng và các thành phần ảnh phổ như thế nào?
Một DAC thay mã đột ngột tạo glitch tại đầu ra, ảnh hưởng mạch đo nhạy; bạn sẽ phân tích settling time, glitch impulse và lọc ra sao?
Bạn sẽ so sánh DAC tích hợp với PWM qua bộ lọc RC khi cần điện áp điều khiển ít gợn và thời gian đáp ứng nhanh như thế nào?
Một hệ thống audio đơn giản dùng DAC và timer trigger nhưng xuất hiện tiếng lách tách định kỳ; bạn sẽ truy dấu underrun và lệch nhịp cập nhật ra sao?
Khi hai kênh DAC cần phát dạng sóng đồng pha, bạn sẽ thiết kế nguồn trigger và đồng bộ buffer như thế nào?
Một DAC phát mẫu tại tần số thấp hơn yêu cầu tín hiệu và tạo méo phổ; bạn sẽ chọn tần số tái tạo và bộ lọc đầu ra dựa trên băng thông thế nào?
Một ADC dùng DMA ghi liên tục vào buffer vòng tròn, nhưng phần mềm đọc lúc DMA đang cập nhật; bạn sẽ thiết kế cơ chế sở hữu buffer và đồng bộ như thế nào?
Bạn sẽ so sánh DMA normal mode với circular mode khi đọc chuỗi dữ liệu cảm biến vô hạn và xử lý các mốc kết thúc truyền ra sao?
Một khối DMA truyền xong phát half-transfer và transfer-complete interrupts; bạn sẽ dùng hai mốc này để xử lý ping-pong buffer như thế nào?
Khi thiết lập DMA từ thanh ghi ngoại vi sang RAM, bạn sẽ kiểm tra hướng truyền, kích thước phần tử và tăng địa chỉ như thế nào?
Một DMA báo hoàn tất nhưng dữ liệu cuối buffer sai trên MCU có data cache; bạn sẽ kiểm tra tính nhất quán cache và vùng nhớ truy cập DMA ra sao?
Khi SPI và ADC cùng sử dụng DMA và xảy ra trễ phục vụ, bạn sẽ đánh giá arbitration bus, mức ưu tiên kênh và băng thông bộ nhớ như thế nào?
Một kênh DMA ghi quá giới hạn mảng do số phần tử cấu hình sai; bạn sẽ thiết kế kiểm tra kích thước và cơ chế phát hiện ghi tràn ra sao?
Một vi điều khiển có DMA chỉ truy cập một số vùng RAM nhất định; bạn sẽ đọc tài liệu bộ nhớ và chọn vùng đặt buffer phù hợp như thế nào?
Bạn sẽ phân biệt lỗi truyền DMA, lỗi ngoại vi nguồn và việc callback bị mất khi luồng dữ liệu dừng đột ngột như thế nào?
Khi dùng DMA kép để thu UART tốc độ cao, bạn sẽ thiết kế ranh giới gói dữ liệu và xử lý trường hợp gói cắt ngang cuối buffer thế nào?
Một cổng UART nhận sai ký tự sau khi thay tần số clock MCU; bạn sẽ kiểm tra bộ chia baud, sai số clock và cấu hình khung truyền như thế nào?
Bạn sẽ xác định cách cấu hình UART data bits, parity, stop bits và flow control giữa hai thiết bị để tránh framing error ra sao?
Một luồng UART nhận gói dữ liệu dài không cố định qua DMA circular buffer; bạn sẽ kết hợp idle-line detection và chỉ số buffer để dựng gói thế nào?
Khi thiết bị UART ngoài dùng mức điện RS-232 nhưng MCU dùng TTL/CMOS, bạn sẽ xác định yêu cầu chuyển mức và rủi ro đấu nối trực tiếp ra sao?
Một cổng UART half-duplex RS-485 thỉnh thoảng cắt mất byte cuối khi truyền; bạn sẽ điều khiển chân driver enable theo cờ transmit complete như thế nào?
Một thiết bị truyền UART trả dữ liệu thành nhiều đoạn và có checksum, bạn sẽ thiết kế state machine parser chịu lỗi mất byte và nhiễu như thế nào?
Khi bus SPI đọc giá trị cảm biến lệch một bit, bạn sẽ kiểm tra CPOL, CPHA, thứ tự bit và thời điểm chọn chip bằng logic analyzer ra sao?
Một bộ nhớ SPI yêu cầu giữ chip-select ở mức kích hoạt suốt lệnh và dữ liệu, nhưng driver nhả giữa hai lần gửi; bạn sẽ sửa cấu trúc transaction như thế nào?
Bạn sẽ so sánh SPI full-duplex với UART full-duplex về đường tín hiệu, nhịp clock và tổ chức bộ đệm truyền nhận ra sao?
Một bus SPI có ba thiết bị với tốc độ clock tối đa khác nhau, bạn sẽ chọn cấu hình mode và tốc độ cho từng lần transaction như thế nào?
Khi truyền SPI bằng DMA nhưng thiết bị chỉ nhận byte nếu đáp ứng khoảng nghỉ tối thiểu giữa các lệnh, bạn sẽ xử lý thời gian chip-select và chờ busy thế nào?
Một bộ cảm biến SPI cho ra giá trị sai khi tăng clock từ 1 MHz lên 20 MHz qua dây cáp dài; bạn sẽ kiểm tra timing, ringing và bố trí đường tín hiệu ra sao?
Một bus I²C có SDA liên tục bị kéo thấp sau sự cố mất điện giữa giao dịch; bạn sẽ chẩn đoán thiết bị giữ bus và thực hiện khôi phục an toàn như thế nào?
Bạn sẽ giải thích vai trò điện trở pull-up và đặc tính open-drain của SDA/SCL khi chọn giá trị điện trở cho một bus I²C nhiều thiết bị ra sao?
Một cảm biến I²C có địa chỉ 7 bit được tài liệu ghi kèm byte địa chỉ dịch trái; bạn sẽ tránh nhầm địa chỉ 7 bit và 8 bit trong driver như thế nào?
Khi đọc thanh ghi nhiều byte qua I²C, bạn sẽ dùng repeated START, ACK và NACK theo yêu cầu thiết bị như thế nào?
Một bus I²C bị tăng rise time khi gắn thêm cảm biến và dây dài; bạn sẽ đánh giá điện dung bus, pull-up và tốc độ truyền như thế nào?
Một hệ thống có hai master dùng chung I²C và đôi khi bị mất quyền bus; bạn sẽ phân biệt arbitration lost với NACK và quyết định thử lại ra sao?
Một hệ thống CAN có nhiều node và lỗi tăng khi một node mới tham gia; bạn sẽ kiểm tra bit timing, termination và chẩn đoán error counters như thế nào?
Khi thiết kế mạng CAN cho cảm biến công nghiệp, bạn sẽ giải thích cơ chế ưu tiên arbitration ID và rủi ro thông điệp ưu tiên thấp bị chờ dài như thế nào?
Một thiết bị đo nhiệt độ dùng I²C và có thời gian chuyển đổi dài, nhưng firmware đọc liên tục nên nhận mẫu cũ; bạn sẽ đồng bộ ready flag với chu kỳ đọc như thế nào?
Khi cảm biến gia tốc có thanh ghi cấu hình dải đo ±2g hoặc ±16g, bạn sẽ đổi giá trị raw sang đơn vị vật lý và kiểm tra clipping như thế nào?
Một cảm biến áp suất có offset phụ thuộc nhiệt độ, bạn sẽ thực hiện bù nhiệt và lưu hệ số hiệu chuẩn có truy vết như thế nào?
Một kênh đo dòng điện xuất hiện spike mỗi lần relay đóng, bạn sẽ xác định đây là tín hiệu thật hay nhiễu trước khi chọn bộ lọc như thế nào?
Khi một cảm biến xuất dữ liệu ở 1 kHz nhưng bộ xử lý chỉ cần 100 Hz, bạn sẽ xử lý lọc chống alias trước khi decimate như thế nào?
Một bộ thu thập dữ liệu đồng bộ nhiều cảm biến qua SPI, I²C và ADC, bạn sẽ gắn timestamp để tránh nhầm độ trễ truyền với thời điểm đo thực như thế nào?
Bạn sẽ thiết kế thí nghiệm đo latency từ cạnh GPIO, đến ISR, đến DMA và đến mẫu cảm biến lưu vào RAM bằng dụng cụ kiểm tra nào?
Khi driver cảm biến bị lỗi một phần trong quá trình khởi tạo, bạn sẽ xác định điều kiện timeout, trả mã lỗi và phục hồi ngoại vi như thế nào?
Một ngoại vi thỉnh thoảng không phản hồi sau wake-up từ low-power mode, bạn sẽ kiểm tra trình tự cấp clock, bật nguồn và chờ ổn định như thế nào?
Bạn sẽ thiết kế kiểm thử tầng driver ngoại vi trên board thật và mô phỏng để kiểm tra trường hợp timeout, dữ liệu sai và mất kết nối như thế nào?
Một hệ thống đo cần vừa giảm tiêu thụ điện vừa không bỏ lỡ xung quan trọng, bạn sẽ lựa chọn wake-up source, timer và chiến lược đánh thức như thế nào?
Một thiết bị ghi nhiều dữ liệu cảm biến vào buffer và gửi qua bus chậm hơn tốc độ thu, bạn sẽ tính công suất dữ liệu và phát hiện nguy cơ overflow như thế nào?
Khi hệ thống đo cảm biến có yêu cầu an toàn, bạn sẽ thiết kế kiểm tra plausibility, watchdog và trạng thái ngõ ra an toàn khi ngoại vi bị lỗi như thế nào?
