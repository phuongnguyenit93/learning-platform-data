Dự án C chạy trên vi điều khiển ARM nhưng máy lập trình dùng x86; công cụ nào phù hợp để tạo mã máy cho MCU?
A. Trình liên kết nhắm định dạng ứng dụng Windows
B. Trình biên dịch chéo nhắm đúng kiến trúc ARM
C. Trình biên dịch native nhắm CPU của máy chủ
D. Trình thông dịch thực thi mã trên máy chủ
Đáp án đúng: B

Linker báo đối tượng dùng tham số dấu phẩy động theo ABI khác thư viện đã liên kết; bước sửa nào thích hợp?
A. Thống nhất ABI dấu phẩy động của các đối tượng
B. Đổi tần số xung nhịp mặc định của vi điều khiển
C. Chuyển bảng vector ngắt sang địa chỉ mới
D. Tăng kích thước vùng stack trong linker script
Đáp án đúng: A

Firmware freestanding gọi printf nhưng linker thiếu hàm _write; cách xử lý phù hợp là gì?
A. Cung cấp lớp syscall đầu ra phù hợp hệ đích
B. Đổi mức tối ưu của compiler về không tối ưu
C. Bật ngắt UART trước khi chương trình khởi tạo
D. Đặt mọi chuỗi định dạng vào vùng dữ liệu RAM
Đáp án đúng: A

Khi đặt mã lệnh ứng dụng chỉ đọc trên MCU có flash và SRAM, section nào thường thuộc flash?
A. Section heap dành cho cấp phát động
B. Section stack dành cho biến cục bộ
C. Section .bss chứa biến chưa khởi tạo
D. Section .text chứa các lệnh thực thi
Đáp án đúng: D

Biến toàn cục khởi tạo có giá trị khác 0 phải đọc ghi trong RAM khi chạy; startup thường xử lý ra sao?
A. Xóa toàn bộ dữ liệu khởi tạo trong RAM
B. Chỉ cấp phát biến khi ngắt đầu tiên đến
C. Sao dữ liệu ban đầu từ flash sang RAM
D. Dùng giá trị ngẫu nhiên còn lại sau reset
Đáp án đúng: C

Biến toàn cục chưa khởi tạo thuộc .bss cần giá trị mặc định bằng 0; startup thường thực hiện thao tác gì?
A. Sao vùng .bss từ SRAM sang flash
B. Xóa vùng .bss trước khi gọi main
C. Giữ vùng .bss không đổi qua mọi lần reset
D. Nạp vùng .bss từ cổng giao tiếp UART
Đáp án đúng: B

Trên MCU Cortex-M, mục đầu tiên của bảng vector thường lưu nội dung nào cho lúc khởi động?
A. Địa chỉ thanh ghi trạng thái bộ định thời
B. Địa chỉ đầu tiên của chương trình main
C. Giá trị khởi tạo con trỏ stack chính
D. Giá trị mặc định của bộ đếm watchdog
Đáp án đúng: C

Sau reset, firmware cần khởi tạo môi trường C trước khi vào main; thành phần nào thường thực hiện chuỗi bước này?
A. Bộ thu gom bộ nhớ trong runtime
B. Hàm xử lý lỗi ở vòng lặp chính
C. Callback xử lý ngắt của bộ UART
D. Reset handler trong mã khởi động
Đáp án đúng: D

Bản build vượt dung lượng flash dù mã C không báo lỗi; hiện vật nào giúp xác định section chiếm bộ nhớ?
A. Log UART thể hiện lượt nhận byte từ thiết bị
B. Tệp cấu hình timer thể hiện chu kỳ ngắt
C. Bảng hiệu chuẩn ADC thể hiện điện áp vào
D. Linker map thể hiện phân bố các section
Đáp án đúng: D

Một bảng hệ số lớn phải nằm trong flash thay vì chiếm SRAM; cấu hình nào cần kiểm tra khi build?
A. Tốc độ truyền nối tiếp trong driver UART
B. Độ rộng bộ đếm của timer đo thời gian
C. Quy tắc đặt section chỉ đọc của linker
D. Ưu tiên ngắt của ngoại vi khi ứng dụng chạy
Đáp án đúng: C

Đã định nghĩa handler riêng nhưng ngắt vẫn vào default handler; với symbol weak cần kiểm tra điều gì?
A. Tên và chữ ký symbol handler có khớp vector
B. Độ rộng trường thời gian có đủ 32 bit
C. Dung lượng bộ đệm log có vừa với flash
D. Giá trị timeout của máy trạng thái đúng
Đáp án đúng: A

Bootloader chuyển quyền chạy sang ứng dụng tại vùng flash khác; trên Cortex-M cần xem xét bước nào với ngắt?
A. Đổi điện áp tham chiếu của bộ chuyển đổi ADC
B. Cập nhật cơ sở bảng vector cho ứng dụng
C. Ghi lại thời gian nạp cấu hình vào EEPROM
D. Giảm mức đệm nhận của bộ giao tiếp SPI
Đáp án đúng: B

Muốn phát hiện ảnh firmware bị lỗi bit trước khi khởi động, biện pháp nào phù hợp với yêu cầu kiểm tra toàn vẹn?
A. Chỉ kiểm tra tốc độ UART khi nhận bản cập nhật
B. Kiểm tra checksum hoặc CRC trên ảnh firmware
C. Chỉ kiểm tra số byte nhật ký trong bộ đệm
D. Chỉ kiểm tra tần số PWM sau khi khởi động
Đáp án đúng: B

Bộ nạp có hai vùng firmware A/B, bản mới tự khởi động nhưng liên tục lỗi; thiết kế nào hỗ trợ quay lại bản cũ?
A. Ghi đè cả hai vùng trước khi thử chạy ứng dụng mới
B. Bỏ ghi nhận trạng thái chạy thử của bản cập nhật
C. Xóa bảng vector cũ ngay khi tải xong một gói
D. Giữ vùng trước và dùng xác nhận khởi động thành công
Đáp án đúng: D

MCU mất điện đúng lúc đang ghi một phần ảnh mới; quy tắc chọn ảnh khởi động nào an toàn hơn?
A. Luôn chọn vùng flash có số byte ghi được nhiều nhất
B. Chỉ chọn ảnh đã kiểm tra đủ và được đánh dấu hợp lệ
C. Chọn ảnh đầu tiên tìm thấy chữ ký bắt đầu của file
D. Ưu tiên ảnh có timestamp tải về muộn nhất bất kể lỗi
Đáp án đúng: B

Hai máy build cùng commit nhưng tạo firmware khác byte do thời gian build chèn vào binary; việc nào giúp tái lập?
A. Đổi thứ tự ưu tiên ngắt trong firmware lúc chạy
B. Tăng thêm bộ đệm nhận UART ở cả hai máy build
C. Giảm chu kỳ reset watchdog cho bản phát hành
D. Kiểm soát metadata thời gian và phiên bản toolchain
Đáp án đúng: D

Vòng lặp chính đọc thanh ghi trạng thái ngoại vi có thể đổi ngoài luồng C; cần khai báo con trỏ thanh ghi thế nào?
A. Dùng inline để thay toàn bộ thanh ghi bằng hằng
B. Dùng restrict để gộp các lần đọc thanh ghi
C. Dùng volatile cho truy cập thanh ghi phần cứng
D. Dùng static để ép mọi lần đọc thành một
Đáp án đúng: C

Một biến volatile 32 bit được cập nhật bởi ISR trên MCU có bus 8 bit; phát biểu nào đúng về đọc biến?
A. Volatile tự đồng bộ hai lõi qua bộ nhớ đệm
B. Volatile không bảo đảm thao tác đọc là nguyên tử
C. Volatile tự khóa ngắt trong khi CPU đọc biến
D. Volatile bảo đảm mọi lần đọc 32 bit nguyên tử
Đáp án đúng: B

Một bộ đếm được ISR và vòng lặp chính cùng tăng bằng count++; rủi ro nào cần xử lý?
A. Bộ đếm luôn tự trở về 0 ở mọi lần xung đột
B. Compiler tự chuyển phép tăng thành thao tác DMA
C. Phép tăng luôn chặn ngắt cho tới lúc hoàn tất
D. Đọc sửa ghi có thể làm mất lần tăng đồng thời
Đáp án đúng: D

Thanh ghi cờ ngắt dùng cơ chế ghi 1 để xóa; thao tác nào giúp tránh xóa nhầm nhiều cờ?
A. Ghi bit 1 đúng vào cờ cần xóa theo tài liệu
B. Ghi giá trị 0 vào toàn bộ thanh ghi trạng thái
C. Đọc cờ rồi dùng phép OR với mọi bit đã đọc
D. Đảo tất cả bit bằng phép XOR trước khi thoát
Đáp án đúng: A

Firmware cập nhật thanh ghi điều khiển có nhiều bit dành riêng; nguyên tắc nào nên áp dụng?
A. Luôn ghi 1 vào mọi bit không được mô tả
B. Giữ giá trị dành riêng theo yêu cầu datasheet
C. Đọc một lần lúc boot rồi bỏ yêu cầu datasheet
D. Luôn đảo tất cả bit dành riêng mỗi chu kỳ
Đáp án đúng: B

Driver DMA dùng shared memory trên MCU có cache không nhất quán; volatile một mình còn thiếu điều gì?
A. Đồng bộ cache và thứ tự truy cập theo kiến trúc
B. Tăng ưu tiên ngắt DMA lên mức cao nhất hệ thống
C. Chuyển mọi phép tính số nguyên sang floating point
D. Ghi thêm dữ liệu vào UART sau mỗi chuyển DMA
Đáp án đúng: A

Mảng hằng dữ liệu hiệu chuẩn làm tăng SRAM ngoài dự kiến; bước nào giúp kiểm tra vị trí của mảng?
A. Xem section và địa chỉ mảng trong map file
B. Đọc lại chỉ số watchdog lúc vừa reset
C. Tăng chu kỳ của timer hệ thống định kỳ
D. Giảm độ ưu tiên ngắt của giao tiếp ngoại vi
Đáp án đúng: A

Một biến static cục bộ được gán giá trị khởi tạo và hàm gọi nhiều lần; thuộc tính lưu trữ nào đúng?
A. Biến chỉ tồn tại khi ngắt của hàm đang chạy
B. Biến giữ giá trị giữa các lần gọi hàm
C. Biến bị xóa khi kết thúc mỗi vòng lặp for
D. Biến được cấp mới trên stack mỗi lần gọi
Đáp án đúng: B

Firmware bị reset khi lồng nhiều hàm xử lý gói tin dài; phép đo nào phù hợp để nghi ngờ tràn stack?
A. Chỉ đếm số vùng cấu hình đã xóa trong flash
B. Chỉ đo chu kỳ PWM của động cơ cuối ca
C. Theo dõi high-water mark và giới hạn stack
D. Chỉ đo số byte được gửi trên UART mỗi giây
Đáp án đúng: C

Thiết bị chạy lâu dần không cấp được bộ nhớ dù tổng heap còn trống; nguyên nhân nào cần kiểm tra?
A. Định mức ưu tiên ngắt timer được đặt thấp
B. Phân mảnh heap do cấp phát và giải phóng
C. Điện áp tham chiếu ADC bị đổi sau vài giờ
D. Chu kỳ ghi watchdog dài hơn dự kiến ban đầu
Đáp án đúng: B

Một giao thức gửi số nguyên 16 bit ở thứ tự byte lớn trước, MCU lưu little-endian; driver cần làm gì?
A. Sao nguyên hai byte vào RAM rồi đọc trực tiếp
B. Bỏ qua byte thấp nếu bộ xử lý là 32 bit
C. Dùng độ rộng con trỏ mặc định để suy ra số
D. Ghép byte theo quy ước truyền của giao thức
Đáp án đúng: D

DMA chỉ nhận buffer bắt đầu ở địa chỉ căn chỉnh theo yêu cầu phần cứng; cách xử lý nào phù hợp?
A. Tăng số byte nhận để bù địa chỉ chưa căn
B. Ghi buffer vào flash thay vì dùng bộ nhớ RAM
C. Bật tối ưu trình biên dịch ở mức cao nhất
D. Cấp buffer có căn chỉnh đúng tài liệu DMA
Đáp án đúng: D

DMA vừa ghi dữ liệu vào SRAM có cache, CPU đọc ra dữ liệu cũ; bước nào cần thực hiện trước khi đọc?
A. Vô hiệu hóa dòng cache liên quan theo quy tắc
B. Đánh dấu mọi vùng SRAM là biến const toàn cục
C. Làm sạch cache để chỉ đẩy dữ liệu CPU ra RAM
D. Tăng tần số timer trước khi đọc vùng dữ liệu
Đáp án đúng: A

Hàm gửi DMA nhận con trỏ tới mảng local rồi trả về khi DMA chưa xong; rủi ro nào cần loại bỏ?
A. Kênh DMA sẽ dừng ngay lúc hàm gửi trở về
B. Buffer có thể hết vòng đời trước khi DMA đọc xong
C. DMA tự sao toàn bộ mảng local vào flash trước khi gửi
D. Con trỏ local luôn hợp lệ tới khi MCU tắt nguồn
Đáp án đúng: B

Driver UART dùng ring buffer có một người ghi ISR và một người đọc ở main; trạng thái nào cần bảo đảm?
A. Mọi byte nhận phải chờ thao tác ghi flash xong
B. Con trỏ đầu cuối được chia sẻ và cập nhật an toàn
C. Main phải chặn tất cả ngắt trong mọi thời điểm
D. Mọi lần ghi ISR đều cấp phát một buffer mới
Đáp án đúng: B

ISR nhận UART có tốc độ byte cao nhưng đang giải mã gói và ghi flash ngay trong ISR; cải tiến nào phù hợp?
A. Đưa hàm chờ flash hoàn tất vào ISR ưu tiên cao
B. Tăng độ dài xử lý trong ISR để không dùng main
C. Tắt toàn bộ ngắt khác mỗi khi ISR UART vào
D. Chỉ đẩy dữ liệu vào buffer và xử lý ngoài ISR
Đáp án đúng: D

Một callback do ISR gọi dùng vòng đợi đến khi timer interrupt đặt cờ; điều gì có thể xảy ra?
A. Vòng đợi tự thay thế ngắt timer bằng DMA
B. Bộ xử lý luôn bỏ qua cờ khi callback trả về
C. Deadlock nếu ISR timer không được phép chạy
D. Timer chắc chắn thực thi ngay trong callback hiện tại
Đáp án đúng: C

Trên MCU có ưu tiên ngắt, ngắt ưu tiên thấp chạy lâu che chắn ngắt quan trọng; điều gì cần xem xét?
A. Chỉ dung lượng flash còn trống sau liên kết
B. Chỉ số lần đóng mở UART của chương trình
C. Chỉ tốc độ đọc bảng dữ liệu hằng từ flash
D. Độ trễ ngắt tối đa và thời gian khóa ngắt
Đáp án đúng: D

UART ở hai đầu cấu hình baud lệch nhiều, xuất hiện byte sai và framing error; bước kiểm tra nào trực tiếp nhất?
A. Đối chiếu baud, bit dữ liệu, parity và stop
B. Thay hệ số chia của bộ định thời PWM động cơ
C. Đổi thuật toán CRC của cấu hình trong flash
D. Tăng dung lượng vùng .bss rồi phát lại dữ liệu
Đáp án đúng: A

UART RX nhận liên tục, vòng xử lý chính đôi lúc bận; cấu trúc nào giúp chống mất byte trong ISR?
A. Ring buffer với chỉ báo đầy và rỗng rõ ràng
B. Mảng local trên stack của hàm gửi dữ liệu
C. Biến duy nhất giữ byte cuối và ghi đè liên tục
D. Vòng delay cố định sau mỗi byte mới được nhận
Đáp án đúng: A

Thiết bị SPI đọc sai thanh ghi dù dây đúng và clock hợp lệ; tham số nào cần đối chiếu hai bên?
A. Địa chỉ thiết bị 7 bit như bus I2C
B. Bit parity và stop bit như đường UART
C. CPOL và CPHA theo mode truyền SPI
D. Chu kỳ watchdog trong chương trình ứng dụng
Đáp án đúng: C

Hai chip SPI chia sẻ đường SCK/MOSI/MISO, nhưng cả hai cùng trả lời gây xung đột; driver cần quản lý gì?
A. Địa chỉ truyền 7 bit chung của hai thiết bị
B. Hai bit parity độc lập cho từng thiết bị
C. Tín hiệu chọn chip riêng cho mỗi thiết bị
D. Số lần xóa cấu hình trên flash hệ thống
Đáp án đúng: C

Bus I2C có các chân SDA/SCL dạng open-drain, đường tín hiệu không lên cao; cần kiểm tra thành phần nào?
A. Bộ chọn chip riêng cho từng thiết bị I2C
B. Điện trở kéo lên và mức điện áp phù hợp
C. Bit chẵn lẻ của từng khung truyền I2C
D. Điện trở kéo xuống mạnh trên cả hai đường
Đáp án đúng: B

Thiết bị I2C không ACK ngay sau byte địa chỉ, dù mức điện áp đúng; chẩn đoán nào cần ưu tiên?
A. Tăng độ dài buffer DMA trước khi tìm lỗi bus
B. Tăng số bit stop như cấu hình đường UART
C. Đổi mức PWM điều khiển động cơ về 50 phần trăm
D. Kiểm tra địa chỉ, trạng thái và khả năng đáp ứng
Đáp án đúng: D

ADC 12 bit đo điện áp nhưng giá trị đổi theo nguồn tham chiếu dao động; phép đo nào cần ổn định?
A. Địa chỉ trang erase của dữ liệu cấu hình
B. Điện áp tham chiếu ADC trong lúc lấy mẫu
C. Tốc độ truyền baud của cổng nối tiếp UART
D. Trạng thái chọn chip của bộ nhớ flash SPI
Đáp án đúng: B

Nguồn tín hiệu ADC có trở kháng cao nên giá trị đọc thấp khi thời gian lấy mẫu ngắn; điều chỉnh nào phù hợp?
A. Tăng thời gian lấy mẫu theo trở kháng nguồn
B. Chuyển vector ngắt sang vùng flash dự phòng
C. Tăng tốc độ truyền UART trong driver cảm biến
D. Giảm độ rộng dữ liệu từ 12 bit xuống 8 bit
Đáp án đúng: A

Muốn tăng độ sáng LED bằng PWM nhưng giữ nguyên tần số, cần đổi tham số nào?
A. Tăng tần số xóa sector của bộ nhớ flash
B. Giảm độ phân giải biến lưu trạng thái LED
C. Tăng tỷ lệ thời gian mức cao trong chu kỳ
D. Thay đổi địa chỉ base của thanh ghi GPIO
Đáp án đúng: C

Timer có xung clock 1 MHz, muốn ngắt mỗi 1 ms theo bộ đếm tăng từ 0, cần điều chỉnh gì?
A. Dùng CRC của bộ nhớ flash để chọn chu kỳ
B. Cấu hình số bit parity và stop bit cho timer
C. Đặt địa chỉ I2C cho kênh ngắt của timer
D. Cấu hình prescaler và giá trị so khớp phù hợp
Đáp án đúng: D

Nút nhấn cơ học làm GPIO đổi 0/1 nhiều lần trong vài mili giây; cách xử lý nào phù hợp?
A. Ghi tất cả cạnh vào flash trước khi xác định nhấn
B. Đổi mức điện áp tham chiếu ADC cho nút nhấn
C. Lọc dội phím bằng trạng thái ổn định theo thời gian
D. Tăng ngắt ưu tiên đến mức cao nhất để đếm cạnh
Đáp án đúng: C

DMA báo hoàn tất chuyển byte tới bộ phát UART nhưng byte cuối có thể còn trên đường truyền; cần chờ cờ nào?
A. Cờ ADC đã hoàn thành lần lấy mẫu gần nhất
B. Cờ watchdog được nạp lại trong chu kỳ hiện tại
C. Cờ UART truyền hết khung trước khi tắt bộ phát
D. Cờ RX UART đã nhận đủ buffer mới của kênh thu
Đáp án đúng: C

Thiết bị bị kẹt trong vòng lặp nhưng timer vẫn nạp watchdog đều đặn; cách dùng watchdog nào phát hiện kẹt tốt hơn?
A. Vô hiệu watchdog khi chạy xử lý cần thời gian dài
B. Chỉ nạp watchdog sau khi tiến trình chính còn sống
C. Chuyển mọi lần nạp watchdog sang driver UART
D. Nạp watchdog độc lập trong ISR timer định kỳ
Đáp án đúng: B

Một thiết bị tự reset ngẫu nhiên sau nhiều giờ; log khởi động cần lưu thông tin nào đầu tiên?
A. Tên hàm main được viết trong mã nguồn
B. Địa chỉ của mọi biến local trong hệ thống
C. Nguyên nhân reset theo thanh ghi phần cứng
D. Tần số PWM điều khiển tải tại lúc build
Đáp án đúng: C

Firmware điều khiển van có các trạng thái IDLE, OPENING, OPEN và FAULT; cấu trúc nào giúp kiểm soát chuyển trạng thái?
A. Bảng sự kiện và chuyển trạng thái hợp lệ
B. Vòng chờ cố định cho mọi nhánh hoạt động
C. Đếm số lần gọi hàm để suy ra trạng thái
D. Các biến cờ tùy ý không có quy tắc chuyển
Đáp án đúng: A

Một máy trạng thái chờ phản hồi cảm biến tối đa 200 ms; cách kiểm tra timeout nào an toàn trước khi timer tràn?
A. So tick hiện tại phải lớn hơn tick kết thúc
B. Giảm chu kỳ đồng hồ hệ thống khi gần timeout
C. So hiệu số tick hiện tại và tick bắt đầu
D. Đặt tick bắt đầu bằng 0 sau mỗi lần kiểm tra
Đáp án đúng: C

Máy trạng thái nhận sự kiện START trong khi đang FAULT; xử lý nào phù hợp với thiết kế có điều kiện phục hồi?
A. Luôn chuyển ngay về OPEN không kiểm tra điều kiện
B. Khởi động lại toàn bộ ngoại vi ở mọi sự kiện
C. Từ chối hoặc hoãn theo bảng chuyển trạng thái
D. Bỏ qua cờ lỗi và ghi trạng thái trực tiếp
Đáp án đúng: C

Cảm biến an toàn báo lỗi khi motor đang chạy; chính sách chuyển trạng thái nào phù hợp nhất?
A. Vào trạng thái an toàn và ghi nhận nguyên nhân
B. Chỉ cập nhật đèn báo còn motor chạy như trước
C. Xóa trạng thái lỗi khi có lệnh START mới đến
D. Tiếp tục tăng tốc để hoàn tất chu kỳ đang chạy
Đáp án đúng: A

Firmware đọc cấu hình từ flash sau reset, nhưng một bit lỗi làm thông số vượt dải cho phép; cần kiểm tra gì?
A. CRC và giới hạn hợp lệ trước khi sử dụng
B. Chỉ thời gian đọc flash trong lần khởi động
C. Chỉ số byte của trường cấu hình lớn nhất
D. Chỉ phiên bản compiler dùng khi lưu dữ liệu
Đáp án đúng: A

Thiết bị lưu cấu hình vào flash, mất điện khi ghi dở khiến lần boot sau hỏng cấu hình; chiến lược nào an toàn hơn?
A. Bỏ qua kiểm tra hợp lệ khi khởi động hệ thống
B. Xóa cấu hình cũ trước mọi lần bắt đầu ghi mới
C. Ghi đè một bản duy nhất rồi xóa CRC đã lưu
D. Dùng hai bản ghi và dấu xác nhận ghi hoàn tất
Đáp án đúng: D

Một MCU chỉ cho phép xóa flash theo sector nhưng ứng dụng muốn đổi một trường nhỏ; thao tác nào cần tính đến?
A. Gọi memset trên địa chỉ flash của trường
B. Đọc sửa và ghi lại dữ liệu ở đơn vị sector
C. Đảo bit cấu hình bằng lệnh XOR trực tiếp
D. Chỉ sửa byte đó như ghi RAM bình thường
Đáp án đúng: B

Thông số được cập nhật hằng phút nhưng flash giới hạn chu kỳ xóa; cách giảm mòn nào thích hợp?
A. Xóa cùng sector sau từng byte cấu hình mới
B. Lưu chỉ bản sao trong stack khi mất nguồn
C. Ghi luân phiên nhiều slot thay vì cố định một
D. Tăng số lần ghi dự phòng trên cùng sector
Đáp án đúng: C

Firmware phiên bản mới đổi cấu trúc cấu hình đã lưu từ phiên bản cũ; khởi động cần làm gì?
A. Đọc trực tiếp byte cũ như định dạng mới mặc định
B. Chỉ đổi địa chỉ vector ngắt để hợp thức dữ liệu
C. Xóa mọi bản cũ mà không ghi sự kiện nâng cấp
D. Dùng mã phiên bản và chuyển đổi cấu trúc có kiểm tra
Đáp án đúng: D

Thiết bị boot với cả hai bản cấu hình sai CRC, nhưng vẫn cần hoạt động an toàn; cách xử lý nào phù hợp?
A. Nạp mặc định an toàn và báo lỗi cấu hình
B. Đọc ngẫu nhiên một bản sau mỗi lần reset
C. Dùng bản có CRC nhỏ nhất như bản tốt
D. Ghi thẳng bản lỗi vào vùng chương trình
Đáp án đúng: A

Thiết bị chạy pin phải ngủ sâu và thức bởi ngắt nút nhấn; điều kiện nào phải xác minh trước khi ngủ?
A. Mọi ngoại vi luôn có clock trong ngủ sâu
B. Bộ bootloader luôn thay thế trình điều khiển nút
C. Toàn bộ RAM luôn bị xóa khi mọi chế độ ngủ
D. Nguồn ngắt đánh thức được hỗ trợ ở chế độ ngủ
Đáp án đúng: D

Driver cảm biến không còn dùng ngoại vi sau khi đọc, nhưng clock ngoại vi vẫn bật; biện pháp nào tiết kiệm điện?
A. Bật DMA tuần hoàn dù không còn dữ liệu mới
B. Xóa bảng vector sau mỗi lần đọc cảm biến
C. Tắt clock ngoại vi khi không còn cần sử dụng
D. Tăng tần số clock ngoại vi trong thời gian nhàn
Đáp án đúng: C

Thuật toán tính tiền dùng float trên MCU không có FPU và tốn CPU; phương án nào nên đánh giá?
A. Biểu diễn fixed-point có kiểm soát dải giá trị
B. Dùng volatile cho toàn bộ biến số tiền đang tính
C. Chuyển công thức sang ISR có ưu tiên cao nhất
D. Đổi mọi phép cộng thành số float độ rộng kép
Đáp án đúng: A

Bản firmware gần chạm giới hạn flash và nhóm muốn giảm mã máy; phương án build nào cần thử rồi đo lại?
A. Tối ưu kích thước và loại section không dùng
B. Tăng kích thước stack khai báo trong linker
C. Tắt toàn bộ cảnh báo kiểu dữ liệu của compiler
D. Chuyển mọi mảng tĩnh vào heap lúc khởi động
Đáp án đúng: A

Firmware báo hết SRAM dù vùng .text vẫn vừa flash; dữ liệu nào trong linker map cần kiểm tra?
A. Tổng số lệnh machine code trong .text ở flash
B. Tổng số byte của ảnh bootloader trong flash
C. Tổng số vector ngắt đã đặt trong vùng flash
D. Tổng .data, .bss, heap và stack trên SRAM
Đáp án đúng: D

Sau cập nhật driver, thiết bị chỉ treo khi mất điện hoặc reset đúng lúc ghi cấu hình; phép thử nào có giá trị nhất?
A. Tăng baud UART rồi kiểm tra số byte truyền mỗi giây
B. Chèn ngắt nguồn ở nhiều điểm của thao tác ghi
C. Chạy thêm vòng lặp tính toán trong khi nguồn ổn
D. Đo chu kỳ PWM bằng máy hiện sóng khi không ghi
Đáp án đúng: B
