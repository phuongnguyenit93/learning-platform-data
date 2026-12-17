Một nhóm dùng trình biên dịch C trên máy phát triển để tạo file thực thi cho vi điều khiển ARM và gặp lỗi định dạng khi nạp; cần xác định đúng target triple, toolchain và định dạng đầu ra trong quy trình cross-compile như thế nào?
Firmware chạy đúng trên máy một kỹ sư nhưng lỗi trên máy CI sau khi cập nhật trình biên dịch chéo; cần khóa phiên bản toolchain, flags, linker và dữ liệu build để tái lập lỗi ra sao?
Chương trình sử dụng thư viện C tiêu chuẩn nhưng khi liên kết cho vi điều khiển không có hệ điều hành xuất hiện tham chiếu chưa giải quyết đến lời gọi hệ thống; cần xác định giới hạn của runtime và lựa chọn hỗ trợ thư viện như thế nào?
Một module C được biên dịch với tùy chọn dành cho đơn vị dấu phẩy động khác với thư viện nhà cung cấp, gây lỗi liên kết hoặc hành vi gọi hàm sai; cần kiểm tra ABI và cấu hình FPU như thế nào?
Nhóm bật tối ưu ở mức cao và bản firmware bắt đầu lỗi dù bản debug hoạt động tốt; cần thiết kế cách khoanh vùng undefined behavior, điều kiện thời gian và flags tối ưu ra sao?
Build trong CI đổi thứ tự liên kết các thư viện tĩnh và xuất hiện biểu tượng không được giải quyết; bạn kiểm tra thứ tự thư viện, phụ thuộc vòng và báo cáo linker thế nào?
Dự án có hai biến thể vi điều khiển chỉ khác dung lượng SRAM và Flash, nhưng dùng chung linker script; cần tách cấu hình vùng nhớ và kiểm tra image có vượt giới hạn mỗi biến thể hay không ra sao?
Nhóm muốn so kích thước firmware trước và sau một tính năng mới, nhưng file ELF có thông tin debug và vùng không nạp; cần phân biệt các section thực sự nằm trong Flash và SRAM như thế nào?
Firmware dùng một bảng dữ liệu const lớn nhưng map file cho thấy bảng nằm trong RAM, làm mất chỗ cho stack; cần kiểm tra ánh xạ section, vị trí lưu và cách sử dụng từ Flash như thế nào?
Một hàm khởi động riêng của board bị loại khỏi binary khi bật garbage collection của linker dù được gọi từ vector khởi động đặc biệt; cần xem xét quy tắc giữ section và kiểm thử boot ra sao?
Một dự án dùng LTO để giảm Flash nhưng hàm phục vụ ngắt không còn được giữ đúng khi chỉ tham chiếu từ bảng vector; cần kiểm tra cách khai báo và linker script như thế nào?
Trong bản build mới, cùng một biến toàn cục được định nghĩa ở hai file C và bộ liên kết báo multiple definition; bạn xác định ranh giới khai báo và định nghĩa giữa header và source ra sao?
Build thành công nhưng file HEX có địa chỉ nạp vượt vùng Flash ứng dụng do cấu hình linker sai; trước khi phát hành cần kiểm tra vùng nạp thực tế bằng dữ liệu nào?
Nhóm tạo checksum của firmware nhưng checksum thay đổi mỗi lần build vì chèn timestamp vào image; cần thiết kế build tái lập và vùng metadata biến đổi như thế nào?
Một bản nâng cấp firmware yêu cầu giữ tương thích với bootloader cũ có header cố định, nhưng linker vừa thay offset vector table; cần thiết kế kiểm tra layout binary và hợp đồng image ra sao?
Vi điều khiển có dữ liệu khởi tạo trong Flash và vùng .data chạy trong RAM, nhưng sau reset biến toàn cục nhận giá trị rác; cần kiểm tra trình tự startup và bản sao .data như thế nào?
Biến chưa khởi tạo được kỳ vọng bằng không nhưng sau lần reset mềm vẫn giữ giá trị cũ; cần phân biệt .bss, vùng nhớ noinit và trách nhiệm của mã startup ra sao?
Firmware bị HardFault ngay khi bật ngắt đầu tiên, trong khi main loop vẫn chạy; cần kiểm tra bảng vector, địa chỉ stack ban đầu và entry của ISR như thế nào?
Bootloader chuyển quyền điều khiển đến ứng dụng ở offset khác, nhưng ngắt lại nhảy tới handler của bootloader; cần kiểm tra vị trí vector table và cơ chế bàn giao ngắt như thế nào?
Khi khởi động từ bootloader, ứng dụng chạy được một phần rồi crash vì stack pointer còn thuộc môi trường bootloader; cần xây điều kiện bàn giao tài nguyên và trạng thái CPU như thế nào?
Chương trình có stack mặc định 1 KB và thêm bộ đệm cục bộ 2 KB trong một hàm xử lý bản tin, sau đó reset không rõ nguyên nhân; cần đánh giá stack usage và vùng heap, SRAM như thế nào?
Trên MCU có hai bank RAM với đặc tính truy cập khác nhau, linker đặt buffer DMA vào bank DMA không truy cập được; cần xác minh memory map và quy tắc đặt section ra sao?
Sau khi bật chế độ tiết kiệm năng lượng, dữ liệu trong một vùng RAM bị mất qua deep sleep nhưng firmware vẫn kỳ vọng giữ lại; cần xác định phân vùng giữ trạng thái và logic khôi phục như thế nào?
Ở một thiết bị dùng external QSPI Flash để thực thi mã, thời gian chạy một hàm quan trọng thay đổi lớn theo cache miss; cần đánh giá lựa chọn đặt hàm trong RAM hoặc Flash như thế nào?
Ứng dụng cần khởi động trong 100 ms nhưng mã startup sao chép một vùng dữ liệu lớn không cần thiết ngay lúc bật nguồn; cần xem xét khởi tạo từng phần và điều kiện sử dụng dữ liệu như thế nào?
Khi một ngoại lệ xảy ra, thiết bị chỉ reset mà không lưu thông tin; cần xác định những thanh ghi lỗi, stack frame và dấu hiệu reset nào nên thu thập để truy nguyên lần crash sau ra sao?
Vi điều khiển có nhiều nguồn reset như watchdog, brownout và reset ngoài; firmware đang coi mọi lần khởi động là power-on sạch, cần phân biệt nguyên nhân reset và nhánh phục hồi như thế nào?
Firmware mới xuất hiện lỗi truy cập không căn hàng khi đọc cấu trúc nhận từ bus; cần kiểm tra alignment, packing, quy tắc ABI và cách tách dữ liệu byte như thế nào?
Một cấu trúc C được ghi thẳng xuống Flash và đọc bằng phiên bản firmware khác có cấu trúc thêm trường; cần thiết kế định dạng lưu độc lập layout C và khả năng tương thích phiên bản ra sao?
Mã C đọc một thanh ghi ngoại vi qua con trỏ thường, bản tối ưu bỏ nhiều lần đọc khiến không phát hiện cờ trạng thái mới; cần xác định vai trò volatile và các giới hạn bảo đảm của nó như thế nào?
Một cờ chia sẻ giữa ISR và vòng lặp chính được khai báo volatile nhưng cập nhật gồm nhiều thao tác không nguyên tử; cần kiểm tra race condition và chọn cơ chế đồng bộ phù hợp ra sao?
Một bộ đếm 64 bit được ISR tăng trên MCU 32 bit, main đọc thỉnh thoảng thấy giá trị bị xé; cần xác định cách lấy snapshot nhất quán của biến nhiều từ như thế nào?
Mã driver đặt bit enable bằng phép đọc-sửa-ghi trên thanh ghi điều khiển, đồng thời ISR sửa bit khác cùng thanh ghi; cần kiểm tra hazard và khả năng dùng thanh ghi set/clear nguyên tử ra sao?
Trình điều khiển thao tác bitfield C ánh xạ trực tiếp lên thanh ghi phần cứng, nhưng vị trí bit và truy cập bất ngờ thay đổi theo compiler; cần đánh giá cách định nghĩa mặt nạ và thao tác thanh ghi an toàn ra sao?
Một thanh ghi status có bit write-one-to-clear, nhưng hàm xóa một cờ dùng phép đọc-sửa-ghi và vô tình xóa cờ khác; cần xác định giao thức ghi thanh ghi đúng như thế nào?
Firmware đọc thanh ghi peripheral đang ở chế độ clock-gated và nhận dữ liệu lỗi; cần kiểm tra trình tự cấp xung, reset ngoại vi và thời gian sẵn sàng trước khi truy cập ra sao?
Một thiết bị truyền chuỗi byte từ cảm biến big-endian sang MCU little-endian, các mẫu 16 bit đều đảo giá trị; cần thiết kế giải mã byte và kiểm thử endianness như thế nào?
Firmware tính CRC của một bản tin nhưng phía thiết bị khác có cùng đa thức mà CRC vẫn lệch; cần đối chiếu giá trị khởi tạo, thứ tự bit, phản xạ, xor cuối và phạm vi dữ liệu ra sao?
Một trình biên dịch tối ưu việc đọc bộ đệm DMA do CPU không nhận biết phần cứng đang sửa RAM; cần kiểm tra bộ nhớ chia sẻ, cache và barrier thích hợp trên kiến trúc đích như thế nào?
Hàm xử lý khung dữ liệu nhận chuỗi không có ký tự kết thúc rồi dùng thao tác chuỗi C khiến đọc ra ngoài bộ đệm; cần thay đổi hợp đồng kích thước dữ liệu và cách kiểm thử biên ra sao?
Ứng dụng phân bổ bộ nhớ động cho các bản tin có kích thước khác nhau trong nhiều tháng, dần gặp lỗi thiếu heap dù tổng bộ nhớ trống; cần phân tích fragmentation và phương án pool cố định như thế nào?
Một bản firmware dùng recursion để duyệt cây menu, nhưng thiết bị cấp phát stack rất nhỏ; cần đo độ sâu tối đa và đánh giá cấu trúc lặp thay thế ra sao?
Driver GPIO bật relay bằng cách đổi cả thanh ghi output, vô tình làm đổi trạng thái những chân do module khác điều khiển; cần thiết kế quyền sở hữu chân và thao tác bit như thế nào?
Một nút nhấn cơ tạo hàng chục cạnh trong 20 ms khiến một lần bấm được đếm thành nhiều lần; cần xác định phương án debounce bằng thời gian và bài test với chuỗi cạnh giả lập ra sao?
Thiết bị có hai nút dùng cùng đường ngắt và cần phân biệt nhấn, giữ và nhấn đôi; cần thiết kế trạng thái và timestamp để xử lý mà không làm ISR kéo dài như thế nào?
Một GPIO đánh thức MCU từ sleep nhưng sau khi thức dậy cờ ngắt còn giữ khiến MCU liên tục vào ISR; cần kiểm tra thứ tự xóa cờ, khôi phục chân và mở lại ngắt ra sao?
Một sản phẩm có ba bản board với sơ đồ nối chân khác nhau, code driver đang hard-code số chân trong nhiều module; cần định nghĩa cấu hình board và kiểm tra xung đột chân như thế nào?
Hệ thống bật LED PWM nhưng cường độ có bước nhảy khi thay tần số timer; cần xác định quan hệ clock, prescaler, period và duty cycle để giữ độ phân giải như thế nào?
Đồng hồ hệ thống sau khi chuyển sang PLL hoạt động nhanh gấp đôi, UART bắt đầu nhận ký tự sai; cần tính lại baud rate và xác nhận clock tree thực tế như thế nào?
MCU có bộ dao động nội sai số theo nhiệt độ, giao tiếp UART tốc độ cao thỉnh thoảng lỗi frame khi chạy ngoài trời; cần lập kế hoạch đo sai số clock và giới hạn timing như thế nào?
DMA nhận UART vào ring buffer, hai vùng dữ liệu có thể đến giữa lúc CPU đang xử lý con trỏ ghi; cần thiết kế cơ chế xác nhận vị trí DMA và tránh đọc dữ liệu chưa hoàn tất ra sao?
Một thiết bị nhận bản tin UART có độ dài thay đổi, nhưng firmware chỉ dựa vào timeout im lặng để kết thúc khung dẫn đến cắt khung khi đường truyền chậm; cần thiết kế framing và kiểm tra timeout như thế nào?
Trong giao tiếp UART, bộ đệm vòng đầy đúng lúc ISR nhận thêm một byte, firmware ghi đè dữ liệu chưa xử lý mà không báo lỗi; cần định nghĩa chính sách overflow và chỉ số giám sát như thế nào?
Một thiết bị dùng RS-485 half-duplex gửi xong byte cuối rồi tắt tín hiệu truyền ngay, làm thiết bị nhận mất byte cuối; cần phân biệt thanh ghi dữ liệu rỗng với bộ dịch truyền đã hết như thế nào?
Một cảm biến SPI trả giá trị lệch một bit chỉ khi dùng mode khác với thiết bị trước trên cùng bus; cần kiểm tra CPOL, CPHA, tốc độ và trình tự CS như thế nào?
Bus SPI dùng chung cho Flash và cảm biến với tốc độ tối đa khác nhau, nhưng driver đổi prescaler giữa khi một giao dịch chưa hoàn thành; cần thiết kế cơ chế khóa bus và cấu hình theo transaction như thế nào?
Một giao dịch SPI qua DMA được báo hoàn tất trước khi chân chip-select được nhả đúng thời điểm, khiến cảm biến bỏ lệnh cuối; cần phân tích thứ tự hoàn thành DMA, bộ dịch và CS ra sao?
MCU đọc I2C gặp thiết bị giữ SDA thấp sau reset giữa transaction; cần thiết kế phát hiện bus stuck, phục hồi bus và giới hạn số lần retry như thế nào?
Hai cảm biến I2C có cùng địa chỉ mặc định trên một bus và chỉ một cảm biến phản hồi; cần xác định giải pháp địa chỉ, mux hoặc tách bus theo phần cứng như thế nào?
Thiết bị I2C clock stretching rất lâu khi đo cảm biến, trong khi driver chờ vô hạn và treo main loop; cần xác định timeout, hủy giao dịch và đường phục hồi như thế nào?
Trên bus I2C chạy nhanh, tín hiệu tăng chậm và lỗi NACK chỉ xuất hiện khi cáp dài; cần kiểm tra giá trị điện trở kéo lên, điện dung và dạng sóng trước khi sửa phần mềm như thế nào?
Một cảm biến nhiệt độ có thanh ghi dữ liệu hai byte và yêu cầu đọc liên tiếp, driver đọc từng byte qua hai transaction nên kết quả không nhất quán; cần chọn trình tự đọc nguyên tử như thế nào?
ADC đo pin dao động mạnh khi động cơ PWM chạy dù điện áp trung bình ổn định; cần kiểm tra thời điểm lấy mẫu, lọc và bố trí nguồn tham chiếu như thế nào?
MCU ADC có nguồn tín hiệu trở kháng cao, thời gian sample-and-hold quá ngắn khiến kết quả thấp hơn thực tế; cần xác định acquisition time và hiệu chuẩn phép đo ra sao?
Đo dòng điện bằng ADC sau khi chuyển kênh cho kết quả mẫu đầu sai vì tụ lấy mẫu còn điện tích kênh trước; cần thiết kế thứ tự đo và xử lý mẫu đầu như thế nào?
DMA ADC thu mẫu liên tục vào double buffer nhưng xử lý chậm làm dữ liệu nửa sau bị ghi đè; cần lập thời hạn xử lý từng nửa buffer và quy tắc bỏ mẫu ra sao?
Firmware điều khiển motor bằng PWM cần cập nhật nhiều thanh ghi duty đồng bộ tại ranh chu kỳ, nhưng cập nhật giữa chu kỳ gây xung bất thường; cần đánh giá shadow register và update event ra sao?
Timer 16 bit tăng ở tần số 1 MHz, phần mềm so thời gian bằng phép trừ trực tiếp có dấu và lỗi gần lúc tràn; cần xây logic xử lý counter wraparound thế nào?
Hệ thống cần đo xung 100 micro giây nhưng dùng polling trong main loop có thao tác Flash chặn 5 ms; cần chọn timer capture hoặc interrupt và kiểm tra độ phân giải ra sao?
Một bộ đo tần số dùng input capture sai khi timer overflow giữa hai cạnh, tạo độ dài xung âm; cần xác định cách mở rộng bộ đếm và xử lý thứ tự sự kiện ra sao?
Thiết bị định thời thực bằng RTC nhưng sau khi đổi từ nguồn điện chính sang pin dự phòng, đồng hồ bị đặt lại; cần kiểm tra clock source, retention domain và quy trình phục hồi thời gian ra sao?
Firmware bật nguồn ngoại vi qua MOSFET và giao tiếp ngay sau 1 ms cố định, nhưng một số mẫu board cần 20 ms mới ổn định; cần thiết kế tín hiệu ready, timeout và kiểm thử khởi tạo ra sao?
Driver cảm biến có hai hàm được gọi liên tục từ main và ISR, làm hỏng trạng thái giao tiếp trong khi bus đang bận; cần xác định lớp sở hữu ngoại vi và cách tuần tự hóa yêu cầu ra sao?
ISR UART mất ký tự khi một ISR timer ưu tiên cao chạy quá lâu; cần đo latency, thời gian xử lý ngắt và độ sâu FIFO để xác định giải pháp như thế nào?
Nhóm đặt toàn bộ giải mã gói tin vào ISR gây ngắt bị khóa lâu và jitter tăng; cần phân chia công việc ISR ngắn với xử lý deferred trong main loop ra sao?
Một ISR mức ưu tiên cao gọi hàm driver dựa trên cơ chế khóa được giải phóng ở ngắt ưu tiên thấp, khiến hệ thống treo; cần phân tích priority inversion và quy tắc API trong ISR như thế nào?
Một thiết bị dùng ngắt có thể lồng nhau, bộ đệm stack bị tràn chỉ khi nhiều sự kiện đến đồng thời; cần tính worst-case stack theo độ sâu lồng ngắt như thế nào?
Biến cờ mới có thể bị ISR đặt ngay sau khi main đọc nhưng trước khi main xóa cờ, làm mất một sự kiện; cần thiết kế nhận sự kiện bằng bộ đếm hoặc hàng đợi ra sao?
Timer ISR tăng biến đếm mỗi mili giây nhưng các phần firmware sửa biến này mà không đồng bộ; cần xác định nguồn sở hữu dữ liệu và phép đọc/ghi nguyên tử ra sao?
Chương trình tắt toàn bộ ngắt trong thao tác ghi buffer kéo dài 2 ms, làm bỏ lỡ cạnh xung thời gian thực; cần thu hẹp critical section và lượng hóa thời gian chặn ra sao?
Phần mềm dùng watchdog và cố tình pet watchdog trong ISR timer dù main loop đã bị khóa; cần thiết kế vị trí làm mới watchdog để thật sự giám sát tiến độ hệ thống như thế nào?
Hệ thống bị watchdog reset mỗi khi Flash erase kéo dài hơn timeout, nhưng tăng timeout vô hạn không được chấp nhận; cần thiết kế quy trình ghi và nhịp phục vụ watchdog như thế nào?
Một chuỗi reset watchdog xảy ra ngay sau boot khi firmware nhận dữ liệu cấu hình lỗi; cần tổ chức đếm lần boot lỗi và đường vào chế độ phục hồi an toàn ra sao?
Trong vòng lặp chính, ba tác vụ cảm biến, truyền thông và điều khiển đều chờ blocking delay; khi truyền thông chậm, điều khiển trễ; cần lập lịch không chặn dựa trên thời gian như thế nào?
Một hệ thống bare-metal chạy vòng lặp kiểm tra nhiều cờ, có lúc một cờ lưu trạng thái cũ khiến hành động được thực hiện hai lần; cần thiết kế sự kiện tiêu thụ một lần và kiểm thử trạng thái ra sao?
Máy trạng thái điều khiển bơm có các chế độ OFF, STARTING, RUNNING và FAULT, cảm biến báo lỗi trong STARTING nhưng code vẫn bật relay; cần thiết kế thứ tự ưu tiên của transition như thế nào?
Một động cơ cần dừng an toàn khi mất kết nối, nhưng máy trạng thái đang chờ ACK truyền thông vô hạn; cần xác định timeout và fail-safe transition ra sao?
Thiết bị điều khiển van chỉ cho phép chuyển giữa hai trạng thái qua giai đoạn cân bằng áp suất, nhưng sự kiện người dùng liên tiếp bỏ qua trạng thái trung gian; cần thiết kế guard và xử lý event queue như thế nào?
Máy trạng thái giao tiếp Modbus thử lại cùng yêu cầu nhiều lần khi timeout, đôi lúc lặp lệnh ghi không idempotent; cần phân biệt retry an toàn với thao tác có tác dụng phụ như thế nào?
Firmware lưu trạng thái đo hiệu chuẩn ở RAM và reset bất ngờ giữa quá trình hiệu chuẩn; cần xác định các trạng thái có thể phục hồi và cách đánh dấu phiên thao tác dang dở ra sao?
Một ứng dụng có chu kỳ điều khiển 10 ms nhưng vừa thêm chức năng logging, chu kỳ chạy không đều; cần lập ngân sách worst-case execution time cho từng tác vụ như thế nào?
Trong hệ thống có nhiều sự kiện từ ngắt, một hàng đợi cố định quá nhỏ khiến sự kiện FAULT bị rơi vào giờ cao điểm; cần thiết kế chính sách ưu tiên và overflow theo mức độ an toàn ra sao?
Thiết bị cần báo trạng thái qua giao thức nhị phân, nhưng parser chấp nhận length nằm ngoài buffer và đôi khi ghi tràn; cần xác định ranh giới kiểm tra header, length và CRC theo từng trạng thái ra sao?
Máy trạng thái của cảm biến hỗ trợ warm-up, calibrate, ready và error, nhưng sau lỗi giao tiếp có thể vào ready khi chưa hiệu chuẩn lại; cần thiết kế invariant cho mỗi trạng thái như thế nào?
Một lệnh từ xa có thể đến khi thiết bị đang thực hiện thao tác lâu, người dùng gửi hủy nhưng firmware bỏ qua; cần thiết kế điểm kiểm tra cancel và rollback trạng thái phần cứng như thế nào?
Ba module cùng muốn ghi nhật ký UART trong thời gian thực, buffer bị lấp bởi debug và làm mất bản tin điều khiển; cần thiết kế ưu tiên, giới hạn tốc độ và lựa chọn kênh log ra sao?
Thiết bị lưu hệ số hiệu chuẩn và ID cấu hình trong Flash nội, mỗi lần bật nguồn đều ghi lại dù không đổi, gây nguy cơ mòn Flash; cần thiết kế chính sách chỉ ghi khi thay đổi và theo dõi chu kỳ ghi ra sao?
Thao tác cập nhật cấu hình gồm xóa sector rồi ghi bản mới, mất điện giữa chừng khiến thiết bị không khởi động; cần thiết kế journal hoặc hai bản sao có chỉ số phiên bản như thế nào?
Firmware sử dụng hai slot cấu hình A/B với CRC và counter nhưng counter có thể bị ghi dở sau reset; cần xác định tiêu chí chọn bản hợp lệ mới nhất và khôi phục như thế nào?
Thêm trường mới vào cấu hình lưu từ firmware cũ khiến struct đọc sai offset, trong khi người dùng không muốn mất cài đặt; cần thiết kế schema version, migration dữ liệu và giá trị mặc định ra sao?
Một sản phẩm có EEPROM ngoài giới hạn số lần ghi và cần lưu số lần bật thiết bị nhiều lần mỗi ngày; cần phân bố vị trí ghi và chọn chiến lược wear leveling như thế nào?
Một bản ghi cấu hình có CRC hợp lệ nhưng chứa giá trị tần số PWM vượt khả năng phần cứng; cần xác định phạm vi validation ngữ nghĩa ngoài kiểm tra toàn vẹn byte như thế nào?
Dữ liệu hiệu chuẩn nhà máy và tùy chọn người dùng đang nằm chung một sector, cập nhật tùy chọn có thể xóa cả hiệu chuẩn; cần thiết kế phân vùng Flash và chính sách ghi bảo vệ ra sao?
Thiết bị cần giữ một bộ đếm qua reset mất điện nhưng chỉ có RAM retention khi nguồn còn; cần lựa chọn thời điểm checkpoint và ước lượng sai lệch chấp nhận được như thế nào?
Một firmware update lớn được truyền qua UART có thể ngắt kết nối giữa chừng, nhưng bootloader dùng cùng vùng Flash ứng dụng để ghi đè trực tiếp; cần thiết kế vùng staging và khả năng quay lại bản cũ như thế nào?
Bootloader nhận firmware có CRC đúng nhưng không chứng minh được nguồn phát hành; cần phân biệt kiểm lỗi truyền với xác thực chữ ký và chính sách chống firmware giả ra sao?
Thiết bị cần cập nhật từ phiên bản 1 lên 3 nhưng schema cấu hình thay đổi ở phiên bản 2, có nguy cơ downgrade sau khi cập nhật lỗi; cần định nghĩa tương thích image và dữ liệu qua các phiên bản như thế nào?
Một sản phẩm có secure boot nhưng khóa công khai chỉ lưu ở vùng Flash có thể bị ghi từ firmware ứng dụng; cần đánh giá vùng bảo vệ khóa và chuỗi tin cậy khởi động ra sao?
Trong quá trình update, metadata đánh dấu image mới là hợp lệ trước khi kiểm tra toàn vẹn toàn bộ image, làm reset giữa chừng chọn file hỏng; cần thiết kế giao thức commit image nhiều bước như thế nào?
Thiết bị nhận gói update qua mạng, một gói bị lặp và một gói đến sai thứ tự; cần thiết kế offset, số thứ tự và xác minh từng phần để ghi Flash đúng như thế nào?
Nhóm triển khai OTA theo lô nhưng nhiều thiết bị boot thất bại sau cập nhật; cần thiết kế cơ chế health check sau boot và rollback có giới hạn thử ra sao?
Firmware cho phép khôi phục cấu hình gốc khi nhấn nút lâu, nhưng thao tác có thể xảy ra cùng lúc với việc ghi Flash; cần thiết kế ranh giới transaction dữ liệu và ưu tiên factory reset như thế nào?
Một thiết bị chạy pin phải ngủ 99% thời gian nhưng sau thêm ngoại vi mới dòng tiêu thụ trung bình tăng gấp ba; cần phân rã dòng theo trạng thái và kiểm tra chân, clock và nguồn ngoại vi ra sao?
Thiết bị chạy tốt ở chế độ active nhưng không thức dậy từ deep sleep sau timeout; cần kiểm tra nguồn clock luôn chạy, khả năng wake của timer và thứ tự vào sleep như thế nào?
Một cờ ngắt vừa được đặt trước khi CPU thực thi lệnh sleep làm MCU ngủ dù có công việc cần xử lý; cần xây trình tự kiểm tra sự kiện và sleep nguyên tử như thế nào?
MCU chuyển clock từ PLL sang dao động chậm khi idle, nhưng timer dùng làm timebase thay đổi tốc độ và timeout sai; cần lựa chọn nguồn clock ổn định hoặc tái cấu hình timebase ra sao?
Firmware tắt nguồn cảm biến mỗi lần idle nhưng sau khi bật lại giá trị đo đầu thường sai; cần xác định warm-up time và đánh đổi năng lượng với chất lượng đo như thế nào?
Thiết bị pin lithium đọc điện áp ADC để quyết định brownout, nhưng điện áp sụt ngắn khi radio phát làm reset liên tục; cần thiết kế lọc, hysteresis và giám sát nguồn như thế nào?
Bản board dùng MCU có brownout detector tùy chọn, nhưng chương trình đôi lúc ghi Flash ở điện áp dưới ngưỡng an toàn; cần xác định ngưỡng nguồn và trình tự ngừng ghi như thế nào?
Sau khi bật optimization, CPU usage giảm nhưng mức tiêu thụ pin không cải thiện do liên tục polling với clock cao; cần đánh giá tỷ lệ ngủ thực tế thay vì chỉ chu kỳ thực thi như thế nào?
Một cảm biến có yêu cầu lấy mẫu mỗi 100 ms với jitter tối đa 2 ms, nhưng xử lý truyền thông chiếm CPU ngẫu nhiên; cần thiết kế lịch timer và đo jitter trên phần cứng ra sao?
Thiết bị có SRAM 32 KB và buffer UART, DMA, màn hình cùng tăng kích thước trong bản firmware mới; cần lập bảng ngân sách bộ nhớ tĩnh, heap và worst-case stack ra sao?
Một thư viện định dạng chuỗi kéo theo hỗ trợ float làm firmware tăng 15 KB vượt Flash, dù chỉ cần hiển thị nhiệt độ một chữ số; cần phân tích map file và giải pháp định dạng gọn hơn như thế nào?
Firmware lưu 1.000 mẫu đo 16 bit, nhưng mỗi mẫu được bọc vào struct có padding và timestamp 32 bit, làm đầy RAM; cần đánh giá layout, nén dữ liệu và yêu cầu truy cập như thế nào?
Mã xử lý tín hiệu dùng phép chia 64 bit trong ISR ở MCU không có bộ chia phần cứng, khiến mất deadline; cần xác định vị trí tối ưu số học và đo WCET ra sao?
Đoạn xử lý ADC chạy thường xuyên và sử dụng phép toán float nhưng MCU không có FPU, thời gian chạy cao; cần cân nhắc fixed-point với độ chính xác và nguy cơ tràn như thế nào?
Nhóm tối ưu bằng cách inline nhiều hàm khiến thời gian chạy giảm ít nhưng kích thước Flash tăng lớn; cần phân tích đánh đổi code size, locality và timing theo build như thế nào?
Một vòng lặp tính toán quá chậm trên phần cứng, profiler PC sampling chỉ ra hotspot nhưng không đo thời gian ngắt; cần tổ chức benchmark chu kỳ và xác nhận trên board thật ra sao?
Phiên bản mới thêm checksum bảo vệ cấu hình nhưng boot time vượt yêu cầu vì đọc Flash từng byte; cần đo nút cổ chai và chọn cách kiểm tra có kiểm soát như thế nào?
Thiết bị chạy đúng trên prototype nhưng lỗi khi nhiệt độ xuống âm 20°C và nguồn yếu; cần lập ma trận kiểm thử môi trường, clock, nguồn và giao tiếp để tái hiện như thế nào?
Nhóm test unit dùng giả lập các thanh ghi ngoại vi bằng biến C, nhưng thao tác write-one-to-clear hoạt động khác silicon thật; cần phân định test logic thuần, mock hành vi thanh ghi và kiểm thử trên board như thế nào?
Một driver SPI chỉ được test với một thiết bị phản hồi đúng, production có timeout, NACK và reset giữa giao dịch; cần xây test fault injection cho trạng thái lỗi và phục hồi ra sao?
Bộ firmware có ba board revision khác nhau, cùng một bài test GPIO chạy tốt ở board A nhưng bật sai chân ở board C; cần thiết kế manifest phần cứng và test matrix như thế nào?
Một bản firmware build đạt unit test nhưng bị treo trên board thật khi ngắt I2C đồng thời ngắt timer; cần thiết kế HIL test với điều khiển timing cạnh tranh ra sao?
Nhóm muốn kiểm thử parser gói tin nhị phân bằng fuzzing trên máy chủ, nhưng mã dùng phụ thuộc HAL toàn cục; cần tách phần logic thuần C khỏi driver để chạy fuzzing độc lập như thế nào?
Vi điều khiển có watchdog nhưng hệ thống tích hợp không phát hiện khi driver bị deadlock do phụ thuộc ISR; cần thiết kế fault injection và tiêu chí phục hồi sau timeout ra sao?
Sau một lỗi HardFault ngoài hiện trường, thiết bị chỉ lưu một mã reset nhưng không có firmware build ID, stack trace hay sự kiện trước lỗi; cần xác định nội dung crash log tối thiểu và bảo vệ dữ liệu ra sao?
Nhóm phát hành firmware qua nhà máy nhiều lô board, khách hàng báo lỗi nhưng không phân biệt được toolchain và cấu hình build; cần thiết kế metadata phiên bản có thể truy vết mà vẫn đảm bảo binary tái lập như thế nào?
Thiết bị ghi log Flash quá thường xuyên để điều tra lỗi ngẫu nhiên, khiến tuổi thọ bộ nhớ giảm; cần thiết kế ring log, mức log, giới hạn ghi và quy tắc tải về như thế nào?
Trong cuộc kiểm thử EMC, các cạnh GPIO bất thường khiến thiết bị đi vào trạng thái motor RUNNING không an toàn; cần kiểm tra debounce, xác nhận đa nguồn và trạng thái fail-safe như thế nào?
Một firmware điều khiển van có giới hạn an toàn, nhưng sau lỗi cảm biến luồng xử lý vẫn dùng giá trị đo cũ không có timestamp; cần thiết kế freshness check và hành vi an toàn khi thiếu mẫu ra sao?
Thử nghiệm khởi động lại 10.000 lần phát hiện một số ít lần bị kẹt trong bootloader, trong khi kiểm thử bình thường không có lỗi; cần xây log mốc khởi động và cơ chế tái hiện timing không xác định như thế nào?
Trong một thiết bị cập nhật từ xa, bản mới không thể đọc cấu hình cũ nhưng thử nghiệm đầu chỉ nạp firmware trên bộ nhớ sạch; cần xây test nâng cấp với các trạng thái Flash lịch sử như thế nào?
Firmware được dùng trong thiết bị chạy 24/7, bộ đếm mili giây 32 bit tràn sau khoảng 49,7 ngày và hẹn giờ chạy sai; cần xây kiểm thử rollover và cách so deadline không phụ thuộc wrap như thế nào?
Khi sử dụng timebase từ timer và RTC đồng thời, firmware thấy đồng hồ đo khoảng thời gian đi lùi sau đổi clock, dẫn tới timeout tức thì; cần phân biệt monotonic time với wall-clock và đồng bộ ra sao?
Một sự cố nguồn lúc đang ghi cấu hình làm thiết bị reset lặp vô hạn, nhưng bản đã phát hành không có chế độ cứu hộ; cần thiết kế chuỗi boot, kiểm tra cấu hình và fallback trước khi đưa tới khách hàng như thế nào?
Nhóm muốn đánh giá firmware sẵn sàng triển khai hàng loạt, gồm bản build đúng MCU, sơ đồ nhớ, ngoại vi, timeout, cấu hình lưu bền và khả năng phục hồi; cần xác định checklist kiểm thử độc lập và tiêu chí phát hành như thế nào?
