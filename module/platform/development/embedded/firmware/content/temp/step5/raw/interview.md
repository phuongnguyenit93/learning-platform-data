Bạn mô tả các bước từ mã nguồn C đến tệp firmware có thể nạp lên vi điều khiển, bao gồm biên dịch chéo, liên kết và chuyển định dạng, như thế nào?
Khi firmware biên dịch thành công trên máy phát triển nhưng không chạy trên bo mạch, bạn kiểm tra kiến trúc đích và tùy chọn biên dịch nào trước tiên?
Bạn phân biệt vai trò của trình biên dịch, assembler, linker và công cụ tạo ảnh nhị phân trong một dự án firmware ra sao?
Khi một thư viện C được biên dịch cho dòng vi điều khiển khác, bạn xác định rủi ro về tập lệnh, ABI và cấu hình FPU như thế nào?
Bạn thiết lập cấu hình build cho hai phiên bản bo mạch có dung lượng flash và RAM khác nhau mà không sao chép toàn bộ mã nguồn ra sao?
Bạn sử dụng sơ đồ bộ nhớ của vi điều khiển để quyết định vị trí lưu mã, hằng số, dữ liệu khởi tạo và dữ liệu chưa khởi tạo như thế nào?
Bạn giải thích chức năng của linker script và cách kiểm tra liệu các section đã nằm trong phạm vi flash, RAM hợp lệ ra sao?
Khi firmware vượt giới hạn flash sau khi thêm driver mới, bạn tìm phần mã hoặc bảng dữ liệu nào làm tăng kích thước ảnh liên kết như thế nào?
Bạn phân biệt kích thước ảnh firmware trên flash với nhu cầu RAM lúc chạy khi đọc kết quả map file như thế nào?
Nếu linker báo trùng định nghĩa một biến toàn cục được khai báo trong nhiều tệp C, bạn truy nguyên vấn đề về khai báo và định nghĩa như thế nào?
Bạn kiểm soát sự khác biệt giữa build debug và release để tránh đưa tùy chọn đo đạc hoặc mã thử nghiệm vào bản phát hành ra sao?
Khi bật tối ưu hóa của compiler làm thiết bị có hành vi khác so với build debug, bạn kiểm tra các giả định về bộ nhớ và hành vi chưa được định nghĩa trong C như thế nào?
Bạn xác định các tùy chọn cảnh báo của compiler và quy tắc phân tích tĩnh nào cần thiết cho mã firmware tương tác trực tiếp với phần cứng ra sao?
Bạn tổ chức thư mục và giao diện giữa mã ứng dụng, HAL, BSP và driver để một thay đổi sơ đồ chân chỉ ảnh hưởng phạm vi phù hợp như thế nào?
Bạn tạo quy trình build tái lập được để hai kỹ sư dùng cùng mã nguồn, toolchain và cấu hình tạo ra firmware tương đương ra sao?
Khi cập nhật phiên bản compiler, bạn lập kế hoạch kiểm tra lại kích thước firmware, thời gian chạy và tương thích nhị phân như thế nào?
Bạn xác định điểm khởi động sau reset của vi điều khiển dựa trên vector table và startup code như thế nào?
Bạn mô tả những việc thường diễn ra trước khi hàm main bắt đầu chạy, bao gồm thiết lập stack và khởi tạo bộ nhớ, ra sao?
Khi biến toàn cục có giá trị khởi tạo sai sau reset, bạn kiểm tra quá trình sao chép section dữ liệu từ flash vào RAM như thế nào?
Bạn phân biệt vai trò của vùng .bss với vùng .data và hậu quả nếu startup code bỏ qua một trong hai bước khởi tạo ra sao?
Nếu thiết bị reset liên tục trước khi đến main, bạn tìm nguyên nhân từ reset vector, clock, stack và bộ nhớ khởi động như thế nào?
Bạn xử lý tình huống bảng vector ngắt được đặt sai địa chỉ sau khi thêm bootloader vào firmware ứng dụng như thế nào?
Khi vi điều khiển có nhiều nguồn reset, bạn sử dụng thanh ghi nguyên nhân reset để phân biệt khởi động nguồn, watchdog và lỗi điện áp ra sao?
Bạn lựa chọn trình tự bật clock, cấu hình nguồn xung và kiểm tra độ ổn định trước khi khởi tạo ngoại vi như thế nào?
Nếu firmware dùng clock ngoại không khởi động trên một lô bo mạch, bạn thiết kế đường khởi động dự phòng và cách báo lỗi ra sao?
Bạn xác định vùng stack ban đầu và phát hiện nguy cơ tràn stack khi chương trình xử lý ngắt sâu hoặc gọi hàm lồng nhau như thế nào?
Khi firmware dùng vùng RAM giữ lại qua chế độ ngủ sâu, bạn phân biệt dữ liệu có thể tin cậy sau wake-up với dữ liệu cần khởi tạo lại ra sao?
Bạn kiểm soát thứ tự khởi tạo các driver phụ thuộc nhau để tránh truy cập ngoại vi trước khi clock hoặc GPIO sẵn sàng như thế nào?
Nếu ứng dụng nhảy từ bootloader sang firmware mới mà hệ thống treo, bạn kiểm tra trạng thái ngắt, con trỏ stack và vector table trước khi nhảy như thế nào?
Bạn kiểm tra địa chỉ flash bắt đầu của firmware và các vùng dự trữ cho bootloader, cấu hình và ảnh cập nhật để tránh chồng lấn ra sao?
Bạn thiết kế giao diện driver GPIO để che chi tiết thanh ghi nhưng vẫn cho phép cấu hình chế độ vào, ra và ngắt theo từng bo mạch như thế nào?
Khi một chân vi điều khiển có nhiều chức năng thay thế, bạn kiểm tra xung đột pin mux giữa UART, SPI và tín hiệu điều khiển khác ra sao?
Bạn xác định trình tự cấu hình thanh ghi ngoại vi để tránh phát sinh xung điều khiển ngoài ý muốn lúc khởi động như thế nào?
Nếu driver đọc trạng thái GPIO không ổn định do nút nhấn dội tiếp điểm, bạn chọn phương án debounce theo thời gian và cách kiểm thử như thế nào?
Bạn thiết kế driver UART để xử lý luồng dữ liệu từng byte, khung thông điệp và trường hợp mất hoặc dư byte như thế nào?
Khi UART mất dữ liệu ở tốc độ cao, bạn phân biệt lỗi cấu hình baud rate, tràn buffer và xử lý ngắt không kịp bằng cách nào?
Bạn lựa chọn dùng polling, interrupt hay DMA cho việc nhận một luồng UART liên tục dưới giới hạn CPU và RAM như thế nào?
Bạn thiết kế giao thức khung gói trên UART với dấu bắt đầu, độ dài và cơ chế kiểm tra lỗi để khôi phục đồng bộ sau byte hỏng ra sao?
Khi hai thiết bị trên bus I2C có cùng địa chỉ, bạn xác định ràng buộc phần cứng và khả năng giải quyết xung đột mà driver có thể hỗ trợ như thế nào?
Nếu giao tiếp I2C bị giữ đường SDA ở mức thấp sau một lần mất nguồn ngoại vi, bạn thiết kế cơ chế timeout và khôi phục bus như thế nào?
Bạn kiểm tra cấu hình chế độ SPI về cực tính clock, pha clock và thứ tự bit khi dữ liệu đọc từ cảm biến sai ra sao?
Khi một bus SPI phục vụ nhiều thiết bị có cấu hình tốc độ khác nhau, bạn quản lý chip select và tham số giao dịch để tránh truyền lẫn dữ liệu như thế nào?
Bạn xác định cách lấy mẫu ADC, thời gian ổn định đầu vào và điện áp tham chiếu trước khi quy đổi số đọc sang đại lượng kỹ thuật ra sao?
Nếu kết quả ADC dao động theo hoạt động PWM của động cơ, bạn điều tra nguồn nhiễu, thời điểm lấy mẫu và cấu hình lọc như thế nào?
Bạn lựa chọn timer phần cứng cho việc tạo chu kỳ đo định kỳ chính xác hơn delay bận CPU như thế nào?
Khi phát PWM điều khiển tải, bạn đánh giá độ phân giải, tần số và giới hạn phần cứng trước khi xác định duty cycle như thế nào?
Bạn thiết kế driver ngắt ngoài để xử lý cạnh tín hiệu đến nhanh mà không thực hiện công việc nặng trong ISR như thế nào?
Nếu ISR ngắt liên tục khiến vòng lặp chính gần như không chạy, bạn kiểm tra nguồn ngắt, cờ pending và cơ chế chống bão ngắt ra sao?
Bạn phân biệt vai trò của từ khóa volatile với các thao tác nguyên tử khi chia sẻ biến giữa ISR và vòng lặp chính như thế nào?
Khi một bộ đếm 32 bit được ISR cập nhật trên vi điều khiển 8 bit, bạn bảo đảm chương trình chính đọc được giá trị nhất quán như thế nào?
Bạn thiết kế vùng tới hạn cho dữ liệu chia sẻ mà không vô hiệu hóa ngắt quá lâu làm trễ những sự kiện quan trọng ra sao?
Nếu hai ngắt có mức ưu tiên khác nhau cùng truy cập một buffer, bạn kiểm tra nguy cơ race condition và dữ liệu bị ghi đè như thế nào?
Bạn thiết kế ring buffer giữa ngắt nhận UART và luồng xử lý chính để tránh tràn bộ đệm, mất gói và đọc dữ liệu chưa hoàn tất như thế nào?
Khi DMA truyền dữ liệu vào RAM trong lúc CPU đọc buffer, bạn quyết định điểm đồng bộ, quyền sở hữu buffer và trạng thái hoàn tất như thế nào?
Bạn kiểm tra ảnh hưởng của cache và căn chỉnh bộ nhớ lên tính nhất quán dữ liệu DMA ở vi điều khiển có data cache ra sao?
Bạn phân biệt thao tác đọc-sửa-ghi thanh ghi ngoại vi với thao tác set/clear bit chuyên dụng khi nhiều ngữ cảnh cùng thay đổi thanh ghi như thế nào?
Khi ISR phải báo sự kiện cho một tác vụ RTOS, bạn lựa chọn cơ chế giao tiếp nào để hạn chế chặn và sao chép dữ liệu trong ngắt ra sao?
Bạn phát hiện trường hợp tác vụ ưu tiên cao bị tác vụ ưu tiên thấp giữ mutex và phân tích nguy cơ priority inversion như thế nào?
Khi firmware chạy bare-metal thay vì RTOS, bạn tổ chức vòng lặp chính, timer và các công việc định kỳ để vẫn đáp ứng độ trễ yêu cầu như thế nào?
Bạn đánh giá khi nào nên tách việc đọc cảm biến, điều khiển cơ cấu chấp hành và ghi nhật ký thành các tác vụ thay vì một vòng lặp tuần tự ra sao?
Bạn xác định thời hạn xử lý tối đa của một tác vụ thời gian thực từ yêu cầu thiết bị và kiểm chứng worst-case execution time như thế nào?
Bạn mô hình hóa máy trạng thái cho thiết bị có các trạng thái khởi động, chờ, đang hoạt động, lỗi và phục hồi như thế nào?
Khi có sự kiện nút nhấn và sự kiện timeout gần như đồng thời, bạn quy định thứ tự ưu tiên chuyển trạng thái để tránh hành vi không xác định ra sao?
Bạn phân biệt trạng thái của thiết bị với cờ sự kiện tạm thời để không tạo ra quá nhiều biến tổ hợp khó bảo trì như thế nào?
Bạn thiết kế bảng chuyển trạng thái để phát hiện sự kiện không hợp lệ và ghi lại nguyên nhân chuyển sang trạng thái lỗi như thế nào?
Nếu cảm biến báo giá trị vượt ngưỡng trong lúc thiết bị đang khởi tạo, bạn xác định sự kiện nào được phép kích hoạt cảnh báo và sự kiện nào cần hoãn như thế nào?
Bạn xử lý timeout của một giao dịch ngoại vi bằng cơ chế thử lại có giới hạn thay vì treo vô thời hạn trong driver như thế nào?
Khi một thiết bị cần khởi động lại kết nối sau ba lần lỗi, bạn thiết kế máy trạng thái phục hồi để tránh vòng lặp reset hoặc thử lại liên tục ra sao?
Bạn phân biệt lỗi có thể phục hồi tại driver với lỗi yêu cầu chuyển toàn hệ thống sang chế độ an toàn như thế nào?
Bạn kiểm tra tính bao phủ của máy trạng thái trước các chuỗi sự kiện mất nguồn, phục hồi nguồn và ngắt truyền thông liên tiếp như thế nào?
Nếu hai nguồn sự kiện cùng yêu cầu điều khiển một cơ cấu chấp hành, bạn thiết kế quy tắc sở hữu và ưu tiên lệnh để tránh xung đột ra sao?
Bạn tổ chức mã C để hành vi chuyển trạng thái có thể kiểm thử trên máy phát triển mà không cần phụ thuộc thanh ghi MCU như thế nào?
Bạn thiết kế định dạng dữ liệu cấu hình trong flash cho các tham số hiệu chuẩn, ngưỡng cảnh báo và phiên bản cấu trúc như thế nào?
Khi thiết bị mất điện giữa quá trình ghi cấu hình, bạn bảo đảm lần khởi động sau vẫn có một bản cấu hình hợp lệ như thế nào?
Bạn lựa chọn dùng hai bản ghi dự phòng, dấu xác nhận và checksum khi cập nhật cấu hình để giảm rủi ro dữ liệu ghi dở ra sao?
Bạn phân biệt kiểm tra toàn vẹn cấu hình bằng CRC với xác thực nguồn gốc bản cập nhật để tránh xem CRC là cơ chế bảo mật như thế nào?
Khi một ô flash có giới hạn chu kỳ xóa ghi, bạn thiết kế cách hạn chế số lần ghi và phân bố hao mòn trong tuổi thọ sản phẩm như thế nào?
Nếu phiên bản firmware mới thay đổi cấu trúc cấu hình, bạn xác định chiến lược migration và giá trị mặc định để nâng cấp không mất dữ liệu ra sao?
Bạn kiểm tra sự khác biệt giữa EEPROM thật, EEPROM giả lập trên flash và RAM giữ nguồn khi chọn nơi lưu dữ liệu cấu hình như thế nào?
Khi cần lưu bộ đếm hoạt động mỗi phút nhưng flash chỉ chịu số lần ghi hữu hạn, bạn cân đối độ bền dữ liệu với tuổi thọ bộ nhớ ra sao?
Bạn quyết định thuộc tính cấu hình nào có thể đổi lúc chạy và thuộc tính nào chỉ áp dụng sau reset để tránh trạng thái phần cứng không đồng bộ như thế nào?
Khi cấu hình lưu trong flash bị sai phiên bản hoặc vượt miền giá trị hợp lệ, bạn thiết kế trình tự fallback và ghi nhận nguyên nhân ra sao?
Bạn tách khu vực chứa dữ liệu hiệu chuẩn sản xuất khỏi khu vực cấu hình người dùng để cập nhật firmware không ghi đè giá trị gốc như thế nào?
Nếu thiết bị nhận cấu hình qua UART rồi lưu flash, bạn kiểm tra tính nguyên vẹn thông điệp và xác nhận ghi trước khi thông báo thành công như thế nào?
Bạn lựa chọn cấu trúc vùng flash và quy trình nạp để hỗ trợ cập nhật firmware nhưng không làm mất bootloader khi mất điện ra sao?
Khi bo mạch chỉ có đủ flash cho một ảnh ứng dụng, bạn phân tích rủi ro của cập nhật tại chỗ và phương án khôi phục thiết bị như thế nào?
Bạn thiết kế quy trình kiểm tra tính toàn vẹn, phiên bản và tương thích phần cứng của ảnh firmware trước khi bootloader bàn giao quyền điều khiển ra sao?
Nếu firmware mới lỗi sau vài lần khởi động, bạn xác định điều kiện chấp nhận bản cập nhật và cơ chế quay lại phiên bản trước như thế nào?
Bạn thiết kế thông tin nhận dạng phiên bản firmware, biến thể bo mạch và cấu hình build để hỗ trợ truy vết lỗi từ thiết bị thực tế ra sao?
Khi watchdog reset thiết bị giữa một giao dịch ghi flash, bạn phân biệt lỗi ứng dụng và hậu quả của ghi dở trong quá trình khởi động lại như thế nào?
Bạn phân biệt secure boot dựa trên xác minh chữ ký với kiểm tra CRC ảnh nạp và chỉ ra loại rủi ro mỗi cơ chế xử lý như thế nào?
Bạn xác định các vùng dữ liệu nhạy cảm và quyền truy cập vào cổng debug trước khi đưa firmware lên thiết bị triển khai như thế nào?
Khi nhận lệnh từ giao tiếp bên ngoài, bạn thiết kế kiểm tra độ dài, kiểu dữ liệu và miền giá trị để tránh lỗi tràn buffer hoặc điều khiển sai như thế nào?
Bạn xử lý dữ liệu cảm biến hoặc khung truyền vào chưa được tin cậy mà không phụ thuộc vào giả định tất cả thiết bị ngoại vi luôn gửi đúng định dạng ra sao?
Bạn xác định mức dùng stack, heap và bộ nhớ tĩnh bằng cách kết hợp map file, đo đạc chạy thực và phân tích đường gọi hàm như thế nào?
Khi thêm thư viện định dạng chuỗi khiến dung lượng flash tăng đáng kể, bạn tìm nguyên nhân và đánh giá cách giảm phụ thuộc thư viện như thế nào?
Bạn cân nhắc dùng cấp phát động trong firmware chạy lâu ngày với nguy cơ phân mảnh heap và thất bại cấp phát như thế nào?
Bạn xác định kích thước buffer truyền thông theo tốc độ dữ liệu đến, độ trễ xử lý cao nhất và ngân sách RAM như thế nào?
Nếu firmware định kỳ trễ deadline dù mức CPU trung bình thấp, bạn đo độ trễ ngắt và những đoạn chặn dài để tìm nguyên nhân ra sao?
Bạn kiểm tra chi phí của phép tính số thực trên MCU không có FPU và đánh giá lựa chọn số nguyên cố định khi cần độ chính xác xác định như thế nào?
Khi chuyển giá trị ADC từ số nguyên sang đơn vị vật lý, bạn phòng tránh tràn số, sai dấu và mất độ chính xác do thứ tự phép toán trong C ra sao?
Bạn lựa chọn kiểu số nguyên có độ rộng xác định và kiểm tra vấn đề endianness khi truyền dữ liệu cấu trúc nhị phân giữa hai thiết bị như thế nào?
Nếu firmware hoạt động đúng ở bản 32 bit nhưng sai khi chạy trên MCU 16 bit, bạn kiểm tra giả định kích thước kiểu dữ liệu và căn chỉnh cấu trúc như thế nào?
Bạn kiểm soát các phép ép kiểu con trỏ và truy cập vùng nhớ ánh xạ thanh ghi để tránh vi phạm căn chỉnh hoặc hành vi chưa xác định trong C ra sao?
Bạn đánh giá ảnh hưởng của tối ưu hóa compiler đến code size, thời gian chạy và khả năng debug trước khi chọn cấu hình release như thế nào?
Bạn tổ chức cơ chế ngủ nông, ngủ sâu và đánh thức theo timer hoặc GPIO để giảm dòng tiêu thụ mà vẫn đáp ứng sự kiện đúng hạn ra sao?
Khi cảm biến được cấp nguồn theo chu kỳ để tiết kiệm pin, bạn tính đến thời gian khởi động cảm biến và dữ liệu chưa ổn định sau bật nguồn như thế nào?
Bạn đo năng lượng tiêu thụ của một chu kỳ thức-xử lý-ngủ và dùng kết quả để ước lượng tuổi thọ pin theo các kịch bản hoạt động ra sao?
Nếu thiết bị tiêu thụ dòng ngủ cao hơn dự kiến, bạn kiểm tra chân GPIO, clock ngoại vi, pull-up và thiết bị phụ đang còn hoạt động như thế nào?
Bạn phân biệt điều khiển watchdog để phát hiện vòng lặp bị treo với việc nạp watchdog vô điều kiện từ timer làm che giấu lỗi như thế nào?
Khi hệ thống reset ngẫu nhiên dưới tải cao, bạn kết hợp nhật ký reset cause, đo nguồn và đo stack để phân biệt brownout với lỗi firmware ra sao?
Bạn thiết kế cơ chế ghi log tối thiểu qua UART hoặc buffer vòng để không làm sai lệch thời gian thực của tác vụ đang điều tra như thế nào?
Nếu lỗi chỉ xuất hiện sau nhiều giờ chạy, bạn thiết lập chỉ số theo dõi bộ nhớ, mức trễ và bộ đếm lỗi để tái hiện có kiểm soát ra sao?
Bạn xác định những ranh giới nào có thể kiểm thử unit test trên máy tính bằng driver giả và những ranh giới nào cần thử trên bo mạch thật như thế nào?
Bạn kiểm thử máy trạng thái với chuỗi sự kiện lỗi, timeout và phục hồi để phát hiện chuyển trạng thái thiếu trước khi nạp firmware ra sao?
Bạn thiết kế bài kiểm tra driver UART, SPI và I2C bằng thiết bị mô phỏng hoặc phần cứng trong vòng lặp để đánh giá timeout, hỏng khung và thiết bị không phản hồi như thế nào?
Khi kiểm thử cấu hình bền vững, bạn tạo các tình huống ngắt nguồn tại nhiều thời điểm ghi flash để xác nhận thiết bị phục hồi dữ liệu như thế nào?
Bạn xác định tập bài kiểm thử hồi quy sau khi đổi linker script hoặc startup code nhằm phát hiện lỗi boot, ngắt và giới hạn vùng nhớ ra sao?
Bạn thu thập bằng chứng sử dụng RAM/flash, thời gian ISR, thời gian đáp ứng và dòng ngủ để quyết định một bản firmware đã đạt giới hạn tài nguyên như thế nào?
Khi phần cứng có hai revision với khác biệt chân và clock, bạn tổ chức kiểm thử xác nhận firmware chạy đúng trên cả hai bản mà không dựa vào hành vi ngẫu nhiên ra sao?
Bạn thiết kế thông tin lỗi và mã chẩn đoán để hỗ trợ điều tra thiết bị đã triển khai mà không làm lộ dữ liệu nhạy cảm hay tăng hao mòn flash như thế nào?
Nếu firmware gặp hard fault chỉ trên thiết bị ngoài hiện trường, bạn xác định các thông tin về thanh ghi, địa chỉ lỗi và stack cần thu để truy nguyên ra sao?
Bạn kiểm tra các cảnh báo về truy cập ngoài mảng, biến chưa khởi tạo, dữ liệu chia sẻ và đường đi lỗi bằng phân tích tĩnh kết hợp đánh giá mã như thế nào?
Bạn cân nhắc quy tắc mã C an toàn, ví dụ nhóm hướng dẫn MISRA C, với các ngoại lệ cần thiết cho truy cập thanh ghi phần cứng như thế nào?
Khi nhóm phát triển dùng CI để tạo ảnh firmware, bạn thiết kế cổng kiểm tra build, kiểm thử trên bo mạch và lưu dấu phiên bản toolchain trước khi phát hành như thế nào?
Bạn lập kế hoạch rollback và quy trình điều tra khi bản firmware mới làm tăng số lần reset watchdog trong một nhóm thiết bị sau triển khai như thế nào?
Bạn lựa chọn chỉ số độ tin cậy và hiệu năng nào để so sánh hai phiên bản firmware trên cùng biến thể phần cứng, nguồn cấp và kịch bản tải như thế nào?
