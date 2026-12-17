Khi lựa chọn giữa vi điều khiển và máy tính một bo mạch cho thiết bị đọc cảm biến chạy bằng pin, bạn sẽ so sánh những ràng buộc nào về thời gian khởi động, năng lượng, ngoại vi và khả năng điều khiển trực tiếp?
Một vi điều khiển có CPU, Flash, SRAM và bộ định thời tích hợp; bạn sẽ giải thích vai trò của từng khối trong chu trình đọc cảm biến rồi bật một chân xuất như thế nào?
Bạn sẽ phân biệt hệ thống nhúng có nhiệm vụ cố định với máy tính đa dụng như thế nào dựa trên thời hạn đáp ứng, tài nguyên và cách triển khai phần mềm?
Một dự án điều khiển quạt chỉ cần lấy mẫu nhiệt độ mỗi giây, bạn sẽ xác định yêu cầu nào trước khi chọn loại vi điều khiển, số chân, bộ nhớ và xung nhịp?
Khi đọc sơ đồ khối của một vi điều khiển mới, bạn sẽ nhận diện đường kết nối giữa CPU, bus nội bộ, bộ nhớ và các ngoại vi để giải thích độ trễ truy cập ra sao?
Sự khác nhau giữa kiến trúc Harvard và von Neumann ảnh hưởng như thế nào đến cách CPU truy cập lệnh và dữ liệu trong một hệ thống nhúng?
Nếu CPU chạy nhanh hơn bus ngoại vi, vì sao một lệnh đọc thanh ghi ngoại vi có thể chậm hơn thao tác trên thanh ghi CPU và bạn sẽ kiểm tra giới hạn đó thế nào?
Trong một hệ thống chỉ có vài kilobyte RAM, bạn sẽ chia ngân sách bộ nhớ cho stack, biến toàn cục, vùng đệm truyền thông và dữ liệu cảm biến như thế nào?
Bạn sẽ giải thích sự khác nhau giữa chương trình được lưu trong Flash và biến thay đổi ở SRAM khi thiết bị mất nguồn hoặc khởi động lại như thế nào?
Một thiết bị cần lưu hệ số hiệu chuẩn sau mỗi lần bảo trì, bạn sẽ lựa chọn vùng nhớ không mất dữ liệu và xem xét tuổi thọ ghi như thế nào?
Khi một chương trình C đọc địa chỉ ngoại vi qua con trỏ, bạn sẽ phân biệt truy cập bộ nhớ thông thường với truy cập thanh ghi ánh xạ bộ nhớ ra sao?
Nếu một vi điều khiển công bố bản đồ địa chỉ cho Flash, SRAM và thanh ghi ngoại vi, bạn sẽ sử dụng bản đồ đó để chẩn đoán truy cập nhầm vùng nhớ như thế nào?
Một thanh ghi điều khiển dùng từng bit để bật clock, cấu hình chân và xóa cờ; bạn sẽ cập nhật một bit mà không vô ý thay đổi các bit khác như thế nào?
Bạn sẽ giải thích ý nghĩa và giới hạn của từ khóa volatile khi một biến hoặc thanh ghi có thể thay đổi ngoài luồng thực thi tuần tự của trình biên dịch như thế nào?
Một biến đếm 32 bit được cập nhật trong ngắt nhưng CPU 8 bit đọc ở vòng lặp chính; bạn sẽ đánh giá nguy cơ đọc không nhất quán và chọn cơ chế bảo vệ như thế nào?
Khi biên dịch firmware, linker script hoặc tệp mô tả vùng nhớ có vai trò gì đối với vị trí mã máy, hằng số, dữ liệu khởi tạo và stack?
Một firmware chạy đúng đến khi bổ sung mảng cục bộ lớn vào hàm xử lý cảm biến rồi reset bất ngờ; bạn sẽ kiểm tra stack và sơ đồ sử dụng RAM ra sao?
Bạn sẽ phân biệt các vùng .text, .rodata, .data và .bss trong ảnh firmware và quá trình khởi tạo chúng trước khi vào main như thế nào?
Nếu giá trị biến toàn cục có khởi tạo không đúng sau reset, bạn sẽ lần theo mã khởi động và quá trình sao chép dữ liệu từ Flash sang RAM như thế nào?
Một firmware dùng cấp phát động liên tục trên MCU RAM nhỏ, bạn sẽ đánh giá nguy cơ phân mảnh heap và các phương án bộ nhớ tĩnh như thế nào?
Bạn sẽ kiểm tra thứ tự byte và độ rộng kiểu dữ liệu ra sao khi đọc giá trị 16 bit từ cảm biến rồi ghép hai byte vào một biến C?
Một bit trạng thái có quy tắc ghi 1 để xóa, nhưng lập trình viên dùng thao tác đọc–sửa–ghi thông thường; bạn sẽ phân tích nguy cơ mất sự kiện như thế nào?
Một MCU chỉ có một nguồn clock nội không chính xác cao và một thạch anh ngoài, bạn sẽ chọn nguồn xung cho thiết bị cần UART ổn định như thế nào?
Bạn sẽ mô tả đường đi từ bộ dao động qua PLL, bộ chia clock và bus ngoại vi đến timer khi tính tần số thực tế của bộ định thời như thế nào?
Nếu đổi tần số CPU từ 16 MHz lên 48 MHz nhưng giữ nguyên giá trị chia timer, những đại lượng thời gian nào có thể thay đổi và bạn sẽ đo lại ra sao?
Một bo mạch chạy bình thường bằng nguồn USB nhưng thỉnh thoảng reset khi bật động cơ; bạn sẽ kiểm tra sụt áp, dòng khởi động và cơ chế brown-out như thế nào?
Bạn sẽ phân biệt power-on reset, reset do watchdog, reset nút bấm và reset do sụt áp bằng cờ nguyên nhân reset và dấu vết khởi động như thế nào?
Khi hệ thống cần vào chế độ ngủ để tiết kiệm pin, bạn sẽ kiểm tra những clock, ngoại vi và nguồn đánh thức nào còn hoạt động?
Một cảm biến gửi dữ liệu theo chu kỳ 100 ms nhưng MCU thức dậy chậm sau deep sleep, bạn sẽ lập ngân sách thời gian đánh thức và đọc mẫu như thế nào?
Bạn sẽ kiểm tra ảnh hưởng của dung sai bộ dao động và biến thiên nhiệt độ tới phép đo khoảng thời gian dài trên thiết bị chạy nhiều ngày như thế nào?
Nếu một UART báo baud sai sau khi chuyển chế độ tiết kiệm điện, bạn sẽ xác minh clock nguồn và cấu hình bộ chia truyền thông trước và sau chuyển chế độ ra sao?
Một chân GPIO được dùng để đọc công tắc nối xuống mass, bạn sẽ chọn pull-up hay pull-down và lý giải trạng thái khi công tắc mở như thế nào?
Một nút nhấn vật lý tạo nhiều cạnh điện trong vài mili giây, bạn sẽ thiết kế khử dội bằng phần cứng hoặc phần mềm mà không làm mất thao tác nhấn hợp lệ như thế nào?
Khi LED nối từ nguồn dương qua điện trở xuống chân MCU, bạn sẽ giải thích vì sao xuất mức thấp có thể bật LED và cách xác định mức logic hoạt động ra sao?
Một chân MCU hỗ trợ GPIO và UART TX nhưng không thể dùng cả hai đồng thời, bạn sẽ đọc bảng chức năng chân và xác minh cấu hình multiplexing như thế nào?
Bạn sẽ tính giới hạn dòng qua LED và chọn điện trở hạn dòng phù hợp khi điện áp xuất GPIO và thông số LED đã được biết như thế nào?
Nếu chân vào CMOS bị để trôi và làm phát sinh ngắt ngẫu nhiên, bạn sẽ kiểm tra sơ đồ kéo mức, nhiễu và chế độ đầu vào như thế nào?
Một thiết bị phải nhận xung ngắn hơn chu kỳ quét của vòng lặp chính, bạn sẽ chọn ngắt cạnh hoặc bộ đếm phần cứng để tránh bỏ xung như thế nào?
Bạn sẽ phân biệt ngắt mức và ngắt cạnh khi đầu vào giữ mức kích hoạt lâu, đặc biệt với nguy cơ ngắt lặp vô hạn, như thế nào?
Một ISR xử lý truyền thông mất vài mili giây, khiến timer quan trọng bị trễ; bạn sẽ chia công việc giữa ISR và vòng lặp chính ra sao?
Khi hai ngắt cùng xảy ra, bạn sẽ kiểm tra cơ chế ưu tiên, cho phép ngắt lồng nhau và thời gian trễ phục vụ từng ngắt như thế nào?
Một cờ ngắt được bật lại ngay sau khi thoát ISR, bạn sẽ phân biệt nguyên nhân chưa xóa cờ, nguồn mức còn kích hoạt và lỗi cấu hình như thế nào?
Bạn sẽ dùng timer phần cứng để tạo nhịp lấy mẫu 1 kHz như thế nào và kiểm tra ảnh hưởng của prescaler, giá trị reload và clock timer ra sao?
Nếu bộ đếm timer 16 bit tràn trong lúc đo thời gian dài, bạn sẽ kéo dài phép đếm bằng phần mềm hoặc cơ chế capture như thế nào?
Một firmware dùng delay bận để chờ cảm biến, khiến giao diện nút nhấn chậm đáp ứng; bạn sẽ tổ chức tác vụ theo mốc timer mà không chặn vòng lặp như thế nào?
Bạn sẽ lựa chọn input capture hay đọc GPIO bằng polling để đo độ rộng xung cảm biến khi xung có độ chính xác micro giây như thế nào?
Khi điều khiển độ sáng LED bằng PWM, bạn sẽ giải thích tần số, chu kỳ nhiệm vụ và ảnh hưởng của mạch tải tới giá trị trung bình như thế nào?
Một tín hiệu PWM dùng để điều khiển động cơ phát ra tiếng rít và nóng bất thường, bạn sẽ đánh giá tần số PWM, tải, driver và dòng điện như thế nào?
Bạn sẽ phân biệt chân DAC thật với PWM đã lọc RC khi tạo tín hiệu điều khiển gần tương tự cho một mạch ngoài như thế nào?
Một cảm biến nhiệt độ analog cho điện áp 0,5–2,5 V nhưng ADC MCU dùng chuẩn 3,3 V, bạn sẽ tính và kiểm tra phép đổi mã ADC thành nhiệt độ như thế nào?
Khi tăng độ phân giải ADC từ 10 lên 12 bit, bạn sẽ giải thích mức lượng tử hóa giảm như thế nào và vì sao độ chính xác thực tế chưa chắc tăng tương ứng?
Một cảm biến có trở kháng đầu ra lớn và ADC đọc thấp hơn điện áp đo bằng đồng hồ, bạn sẽ kiểm tra thời gian lấy mẫu, tụ sample-and-hold và mạch đệm ra sao?
Bạn sẽ kiểm tra điện áp tham chiếu ADC thay đổi theo nguồn cấp gây sai số đo cảm biến ngay cả khi điện áp cảm biến không đổi như thế nào?
Một tín hiệu analog có thành phần nhiễu cao hơn nửa tần số lấy mẫu, bạn sẽ nhận diện aliasing và cân nhắc lọc chống chồng phổ trước ADC như thế nào?
Nếu cảm biến sinh nhiễu xung ngắn trên đường tín hiệu, bạn sẽ chọn giữa lọc analog, lọc số và lấy trung bình nhiều mẫu theo ràng buộc thời gian đáp ứng như thế nào?
Một cảm biến ánh sáng có đặc tuyến phi tuyến và sai khác theo từng phần cứng, bạn sẽ xây dựng phép hiệu chuẩn và đánh giá sai số sau hiệu chuẩn như thế nào?
Khi giá trị nhiệt độ đo được nhảy vô lý, bạn sẽ phân biệt mất kết nối cảm biến, điện áp tham chiếu lỗi, tràn kiểu dữ liệu và lỗi đơn vị như thế nào?
Bạn sẽ thiết kế kiểm tra ngưỡng đo và phát hiện tín hiệu bão hòa ở giá trị ADC tối đa hoặc tối thiểu trước khi điều khiển cơ cấu chấp hành ra sao?
Một cảm biến analog và một cảm biến giao tiếp số cho nhiệt độ khác nhau 3°C, bạn sẽ kiểm tra vị trí lắp, tần suất lấy mẫu và quy trình hiệu chuẩn như thế nào?
Nếu cảm biến cần thời gian ổn định sau khi cấp nguồn, bạn sẽ xác định khi nào được phép dùng dữ liệu đầu tiên và cách đánh dấu mẫu chưa hợp lệ ra sao?
Bạn sẽ phân biệt đo điện áp một đầu so với đo vi sai và cách nối mass phù hợp khi tín hiệu cảm biến chỉ vài milivolt như thế nào?
Một mô-đun cảm biến hoạt động ở 5 V nhưng MCU chỉ chịu mức logic 3,3 V, bạn sẽ kiểm tra khả năng tương thích và mạch chuyển mức trước khi nối dây như thế nào?
Khi kết nối cảm biến I2C, bạn sẽ xác định vai trò điện trở kéo lên và điện áp đường SDA/SCL để tránh lỗi truyền và vượt giới hạn chân MCU ra sao?
Hai cảm biến I2C có cùng địa chỉ 7 bit, bạn sẽ đánh giá các phương án đổi địa chỉ, bộ ghép kênh hoặc dùng bus riêng như thế nào?
Một cảm biến I2C trả về NACK không ổn định, bạn sẽ kiểm tra địa chỉ, trạng thái nguồn, pull-up, tốc độ bus và trình tự lệnh ra sao?
Bạn sẽ dùng bộ phân tích logic để phân biệt lỗi byte địa chỉ, bit ACK và việc cảm biến giữ SCL ở mức thấp khi debug bus I2C như thế nào?
Khi chọn giữa I2C, SPI và UART cho ba cảm biến đặt gần MCU, bạn sẽ cân nhắc số chân, thông lượng, số thiết bị và khả năng chống nhiễu như thế nào?
Một cảm biến SPI cho dữ liệu sai dù xung clock vẫn xuất hiện, bạn sẽ kiểm tra CPOL, CPHA, chip select và thứ tự byte nhận như thế nào?
Nếu hai thiết bị SPI dùng cấu hình mode và tốc độ khác nhau, bạn sẽ quản lý cấu hình trước từng giao dịch và ngăn truy cập đồng thời như thế nào?
Một UART nhận ký tự sai khi MCU và mô-đun ngoài dùng cùng baud trên giấy tờ, bạn sẽ đo sai số baud thực tế và kiểm tra parity, stop bit cùng mức điện áp ra sao?
Khi gói dữ liệu UART đến từng byte bất kỳ, bạn sẽ thiết kế bộ đệm và nhận diện ranh giới khung để không nhầm hai bản tin nối tiếp như thế nào?
Một kết nối UART truyền dữ liệu nhị phân có thể chứa byte giống ký tự kết thúc, bạn sẽ so cách đóng khung bằng độ dài, ký tự thoát và checksum ra sao?
Bạn sẽ phân biệt UART mức TTL với giao tiếp RS-232 hoặc RS-485 ở tầng điện khi lựa chọn bộ chuyển đổi nối với thiết bị ngoài như thế nào?
Nếu thông điệp cảm biến thiếu byte và bị phát lại, bạn sẽ dùng bộ đếm trình tự, timeout và kiểm tra toàn vẹn để phát hiện các trường hợp đó như thế nào?
Một thiết bị gửi dữ liệu định kỳ bằng DMA còn CPU xử lý gói trước đó, bạn sẽ thiết kế quyền sở hữu vùng đệm để tránh bị ghi đè trước khi xử lý như thế nào?
Khi ứng dụng đọc thanh ghi ngoại vi theo polling, bạn sẽ đặt timeout và cách xử lý thiết bị không phản hồi ra sao để firmware không bị kẹt vô hạn?
Bạn sẽ phân biệt hard real-time và soft real-time trong ví dụ đóng van an toàn so với cập nhật thông tin trên màn hình như thế nào?
Một tác vụ phải phản hồi cảm biến trong 5 ms nhưng vòng lặp có nhiều chức năng khác, bạn sẽ đo thời gian thực thi xấu nhất và độ trễ từ ngắt tới xử lý ra sao?
Bạn sẽ thiết kế máy trạng thái cho hệ thống có các chế độ khởi động, chờ, đo, báo lỗi và ngủ để giảm phụ thuộc vào delay chặn như thế nào?
Một bộ đếm millisecond 32 bit tràn sau thời gian hoạt động dài, bạn sẽ tính khoảng thời gian bằng số học modulo để tránh lỗi so sánh thời điểm như thế nào?
Khi vòng lặp chính và ISR cùng sử dụng hàng đợi sự kiện, bạn sẽ thiết kế vùng đệm vòng và điều kiện đầy/rỗng để không mất mẫu như thế nào?
Một thiết bị chạy vài ngày mới ngừng gửi dữ liệu nhưng vẫn còn nguồn, bạn sẽ dùng watchdog và nhật ký trạng thái tối thiểu để phân biệt treo phần mềm với lỗi đường truyền ra sao?
Bạn sẽ chọn thời gian timeout của watchdog như thế nào để phát hiện treo thật nhưng không reset nhầm trong chu kỳ đọc cảm biến dài nhất?
Một MCU có bộ nhớ đệm và DMA cùng truy cập vùng dữ liệu trên một nền tảng cụ thể, bạn sẽ kiểm tra yêu cầu nhất quán bộ nhớ khi CPU đọc mẫu do DMA ghi như thế nào?
Khi nhiều chức năng cần dùng cùng timer phần cứng, bạn sẽ đánh giá xung đột tài nguyên và phương án phân lịch, timer khác hoặc timer ảo ra sao?
Bạn sẽ xây dựng trình tự bật nguồn, cấu hình clock, GPIO, bus cảm biến và bắt đầu vòng lặp chính sao cho thiết bị không kích hoạt tải ngoài ngoài ý muốn như thế nào?
Nếu chân xuất có trạng thái không xác định trong thời gian reset, bạn sẽ phối hợp pull-up/pull-down phần cứng và thứ tự khởi tạo GPIO để bảo đảm trạng thái an toàn như thế nào?
Một bo mạch có hai khối tiêu thụ dòng lớn bật cùng lúc làm cảm biến bị reset, bạn sẽ ước lượng ngân sách dòng, kiểm tra sụt áp và bố trí tụ decoupling như thế nào?
Bạn sẽ phân biệt mass tín hiệu, đường hồi dòng của tải và nguy cơ nhiễu khi nối cảm biến analog với bộ điều khiển động cơ trên cùng bo mạch như thế nào?
Một mạch LED hoạt động tốt trên breadboard nhưng ADC nhiễu khi cắm thêm mô-đun Bluetooth, bạn sẽ kiểm tra nguồn, dây nối, clock và nhiễu điện từ theo thứ tự nào?
Trước khi cắm nguồn cho bo mạch tự lắp, bạn sẽ dùng sơ đồ nguyên lý và đồng hồ đo để kiểm tra ngắn mạch, cực tính, mức điện áp và giới hạn dòng như thế nào?
Khi firmware chạy đúng trên bộ mô phỏng nhưng treo trên bo mạch thật, bạn sẽ phân loại khác biệt về timing, chân thực tế, nguồn, clock và hành vi ngoại vi ra sao?
Bạn sẽ kiểm tra độ tin cậy của mô hình cảm biến trong simulator như thế nào khi mô phỏng không phản ánh nhiễu, độ trễ, hiệu chuẩn hoặc mất kết nối thực?
Một chương trình nháy LED không chạy sau khi nạp, bạn sẽ xác minh ánh xạ chân, cấu hình clock GPIO, cực tính LED, trạng thái reset và cổng nạp như thế nào?
Khi debug bằng SWD hoặc JTAG, bạn sẽ sử dụng breakpoint, xem thanh ghi và theo dõi bộ nhớ để xác định lệnh nào thay đổi trạng thái GPIO sai ra sao?
Bạn sẽ chọn khi nào dùng printf qua UART, chân debug GPIO, bộ phân tích logic và oscilloscope để quan sát lỗi timing mà không làm thay đổi đáng kể hành vi firmware như thế nào?
Một phép đo pulse chỉ sai khi bật tối ưu hóa trình biên dịch, bạn sẽ điều tra tác động của volatile, thứ tự truy cập ngoại vi và thời gian thực thi như thế nào?
Nếu thiết bị báo lỗi ở hiện trường nhưng không thể gắn debugger, bạn sẽ thiết kế mã lỗi, bộ đếm reset và dữ liệu chẩn đoán tối thiểu phù hợp giới hạn bộ nhớ ra sao?
Bạn sẽ xây dựng bộ thử nghiệm phần mềm dùng dữ liệu cảm biến giả để kiểm tra ngưỡng cảnh báo, trạng thái lỗi và vòng lặp chính trước khi có bo mạch thật như thế nào?
Khi chuyển từ simulator sang board thực, bạn sẽ xác nhận thứ tự chân, điện áp logic, độ chính xác clock và phiên bản firmware đã nạp theo danh sách kiểm tra nào?
Một cảm biến trả giá trị hợp lệ nhưng thỉnh thoảng mất kết nối vài giây, bạn sẽ xác định hành vi fail-safe của đầu ra và cách phục hồi khi giao tiếp bình thường trở lại như thế nào?
Bạn sẽ tổ chức bài kiểm thử đo dòng tiêu thụ ở chế độ chạy, chờ và ngủ sao cho có thể tính thời lượng pin dự kiến mà vẫn nêu sai số do chu kỳ hoạt động như thế nào?
Một mạch cần đo nhiệt độ và điều khiển quạt trong khi đồng thời nhận lệnh UART, bạn sẽ phân bổ timer, ngắt, GPIO và vùng đệm để thỏa thời hạn đáp ứng ra sao?
Nếu phải lựa chọn MCU có ít RAM nhưng nhiều ngoại vi hoặc MCU nhiều RAM nhưng ít bộ định thời, bạn sẽ dùng ma trận yêu cầu của ứng dụng cảm biến cụ thể để ra quyết định như thế nào?
