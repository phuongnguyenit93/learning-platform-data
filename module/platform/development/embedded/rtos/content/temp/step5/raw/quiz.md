Trong FreeRTOS cấu hình lập lịch ưu tiên có preemption, tác vụ ưu tiên cao vừa Ready khi tác vụ ưu tiên thấp đang chạy; điều gì sẽ xảy ra?
A. Tác vụ thấp chạy hết vòng lặp rồi mới nhường
B. Hai tác vụ đổi lượt sau mỗi lần gọi queue
C. Bộ lập lịch chuyển sang tác vụ ưu tiên cao
D. Tác vụ cao đợi đến khi tác vụ thấp xóa
Đáp án đúng: C

Hai tác vụ FreeRTOS cùng mức ưu tiên luôn Ready và configUSE_TIME_SLICING được bật; CPU thường được phân chia như thế nào?
A. Tác vụ tạo trước luôn giữ toàn bộ thời gian
B. Tác vụ có stack lớn hơn chạy trước mỗi tick
C. Tác vụ có tên ngắn hơn được chọn mỗi lần
D. Đổi lượt theo tick khi cả hai đều sẵn sàng
Đáp án đúng: D

Tác vụ đo cảm biến phải chờ dữ liệu từ ngoại vi nhưng hiện liên tục kiểm tra cờ trong vòng lặp; thay đổi nào giúp tiết kiệm CPU?
A. Chờ tín hiệu đồng bộ ở trạng thái Blocked
B. Tăng ưu tiên tác vụ để vòng lặp chạy nhanh
C. Giảm số tick hệ thống để ít chuyển ngữ cảnh
D. Giữ mutex liên tục đến khi cảm biến sẵn
Đáp án đúng: A

Tác vụ đọc cảm biến cần bắt đầu mỗi 20 ms theo mốc thời gian cố định; API FreeRTOS nào phù hợp nhất?
A. Dùng vTaskDelay sau khi xử lý xong mỗi vòng
B. Dùng taskYIELD sau mỗi lần lấy dữ liệu xong
C. Dùng semaphore không gắn mốc thời gian
D. Dùng vTaskDelayUntil với mốc thức dậy trước
Đáp án đúng: D

Một tác vụ cần phản ứng trong 100 micro giây nhưng RTOS đang chạy tick 1 ms; nhận định nào đúng về cách dùng delay theo tick?
A. Delay một tick luôn đúng bằng 100 micro giây
B. Tăng ưu tiên sẽ làm một tick thành 100 micro giây
C. Delay theo tick không bảo đảm độ chính xác đó
D. Mutex có thể làm bộ đếm tick chạy nhanh hơn
Đáp án đúng: C

Một tác vụ ưu tiên cao luôn chạy vòng tính toán không Block hoặc Yield; tác động có thể xảy ra với tác vụ ưu tiên thấp là gì?
A. Tác vụ thấp có thể bị đói CPU kéo dài
B. Tác vụ thấp luôn được thêm CPU sau mỗi tick
C. Tác vụ thấp tự nâng ưu tiên khi đợi đủ lâu
D. Tác vụ thấp tự chuyển sang nhân khác của MCU
Đáp án đúng: A

Hai tác vụ chạy trung bình chỉ 35% CPU nhưng tác vụ lấy mẫu đôi lúc trễ hạn; cần kiểm tra yếu tố nào thay vì chỉ nhìn mức dùng trung bình?
A. WCET, thời gian bị chặn và tác vụ chen ngang
B. Số lần reset và tổng thời gian bật thiết bị
C. Tên các task và số lượng file cấu hình
D. Dung lượng firmware và số lượng header
Đáp án đúng: A

Tác vụ điều khiển có thời hạn 10 ms, cần 4 ms xử lý và có thể bị chặn 8 ms bởi tài nguyên dùng chung; rủi ro nào cần nêu?
A. Mức xử lý 4 ms bảo đảm kịp hạn 10 ms
B. Chỉ cần CPU trung bình thấp là luôn đúng hạn
C. Thời gian xử lý cộng chặn có thể vượt hạn
D. Bị chặn 8 ms không ảnh hưởng thời gian đáp ứng
Đáp án đúng: C

Tác vụ thấp giữ mutex, tác vụ cao chờ mutex còn tác vụ trung bình chiếm CPU; cơ chế nào giúp giảm đảo ưu tiên?
A. Binary semaphore tự chuyển quyền sở hữu mutex
B. Event group đẩy mọi tác vụ lên ưu tiên cao
C. Queue tự động tăng ưu tiên mọi bên gửi
D. Mutex hỗ trợ kế thừa ưu tiên của tác vụ chờ
Đáp án đúng: D

Vì sao bảo vệ tài nguyên chung bằng mutex thường phù hợp hơn binary semaphore khi có nhiều mức ưu tiên tác vụ?
A. Mutex có sở hữu khóa và hỗ trợ kế thừa ưu tiên
B. Binary semaphore tự ghi nhận chủ sở hữu tài nguyên
C. Mutex cho phép mọi tác vụ nhả khóa tùy ý
D. Binary semaphore luôn tránh được đảo ưu tiên
Đáp án đúng: A

Một ISR báo hoàn thành chuyển đổi ADC và chỉ cần đánh thức một tác vụ xử lý; cơ chế nào phù hợp với ngữ nghĩa báo sự kiện?
A. Mutex dùng để chặn tác vụ ngay trong ISR
B. Bộ đếm tick thay thế tín hiệu hoàn tất ADC
C. Thao tác polling liên tục trong tác vụ điều khiển
D. Semaphore nhị phân hoặc task notification từ ISR
Đáp án đúng: D

Một hệ thống có bốn bộ đệm phần cứng giống nhau được nhiều tác vụ dùng luân phiên; nên dùng kiểu đồng bộ nào để đếm tài nguyên còn rỗi?
A. Counting semaphore khởi tạo theo số bộ đệm
B. Mutex duy nhất bao quanh toàn bộ thời gian sử dụng
C. Event group chỉ đặt một bit khi có bộ đệm
D. Task notification tăng ưu tiên mọi tác vụ chờ
Đáp án đúng: A

Một đoạn cập nhật biến chia sẻ chỉ dài vài lệnh và phải thực hiện nguyên tử trên một MCU đơn nhân; cách bảo vệ nào hợp lý nhất?
A. Mutex giữ trong lúc gọi thiết bị ngoại vi chậm
B. Critical section ngắn quanh thao tác cập nhật
C. Task delay bao quanh lần đọc và lần ghi
D. Queue riêng chỉ để thay đổi độ ưu tiên
Đáp án đúng: B

FreeRTOS queue được tạo với kích thước phần tử bằng một struct nhỏ; xQueueSend thường làm gì với dữ liệu gửi vào?
A. Sao chép số byte phần tử vào vùng nhớ queue
B. Chỉ lưu địa chỉ biến nằm trên stack tác vụ
C. Chỉ gửi thông báo mà không lưu dữ liệu nào
D. Luôn chuyển toàn bộ buffer qua DMA của ngoại vi
Đáp án đúng: A

Tác vụ gửi địa chỉ buffer tạm trên stack qua queue rồi kết thúc hàm, tác vụ nhận có thể đọc sau đó; nguy cơ nào cần xử lý?
A. Kích thước tick khiến queue tự hết hạn buffer
B. Mức ưu tiên tác vụ nhận tự đổi quyền bộ nhớ
C. Vòng đời vùng nhớ không đủ dài cho bên nhận
D. Số phần tử queue làm biến trên stack tồn tại lâu
Đáp án đúng: C

Hàng đợi FreeRTOS đã đầy, tác vụ gửi dữ liệu ưu tiên thấp không được phép chờ vô hạn; hướng xử lý nào phù hợp?
A. Dùng timeout và chính sách khi queue đầy
B. Tăng ưu tiên để xQueueSend luôn thành công
C. Tắt scheduler cho tới khi bên nhận đọc
D. Gửi lại bằng mutex mà không có hàng đợi
Đáp án đúng: A

Một ngắt UART muốn đẩy byte nhận được vào FreeRTOS queue; họ API nào phù hợp trong ngữ cảnh ISR?
A. Gọi xQueueSend và chờ đến khi queue rỗng
B. Gọi vTaskDelay trong ngắt rồi gửi dữ liệu
C. Gọi mutex take với timeout trong ISR
D. Gọi xQueueSendFromISR thay cho bản task
Đáp án đúng: D

Trong ISR FreeRTOS, việc gửi queue đánh thức tác vụ ưu tiên cao hơn; sau đó ISR nên xét hành động nào để giảm độ trễ?
A. Chờ đủ một chu kỳ điều khiển rồi thoát ngắt
B. Yêu cầu chuyển ngữ cảnh qua cơ chế yield ISR
C. Gọi trực tiếp hàm của tác vụ mới từ ISR
D. Vòng lặp cho đến khi mọi task đã chạy
Đáp án đúng: B

Ngắt lấy mẫu xảy ra 5.000 lần mỗi giây nhưng ISR đang giải mã giao thức dài; giải pháp tổ chức xử lý nào phù hợp?
A. Tăng thời gian thực hiện ISR để tránh mất mẫu
B. Chạy thuật toán xử lý trong critical section
C. Đưa toàn bộ công việc vào ISR ưu tiên thấp
D. Giữ ISR ngắn rồi chuyển phần nặng cho task
Đáp án đúng: D

Hai tác vụ FreeRTOS báo xong hai bước độc lập và tác vụ điều phối chỉ tiếp tục khi cả hai đã xong; nên dùng cơ chế nào?
A. Binary semaphore báo một sự kiện bất kỳ
B. Event group chờ đủ hai bit trạng thái
C. Mutex để chờ hai bên nhả đồng thời
D. Queue một byte không phân biệt nguồn
Đáp án đúng: B

Một tác vụ FreeRTOS chỉ cần đánh thức một tác vụ đích khi có DMA xong, không cần chuyển payload; lựa chọn gọn nhẹ nào phù hợp?
A. Queue chứa bản sao toàn bộ vùng dữ liệu DMA
B. Mutex để ISR chuyển quyền sở hữu cho task
C. Direct-to-task notification đến tác vụ đích
D. Event group broadcast cho mọi tác vụ hiện có
Đáp án đúng: C

Ứng dụng dùng FreeRTOS stream buffer để chuyển luồng byte từ một tác vụ gửi sang một tác vụ nhận; giới hạn mặc định nào cần lưu ý?
A. Nhiều bên ghi tự được đồng bộ mọi trường hợp
B. Mọi phần tử có kích thước thông điệp cố định
C. Một bên ghi và một bên đọc đồng thời
D. Dữ liệu truyền luôn có mã thứ tự của từng gói
Đáp án đúng: C

Trong Zephyr, cần chuyển thông điệp kích thước cố định từ luồng cảm biến tới tác vụ xử lý; cấu trúc nào phù hợp nhất?
A. k_fifo chỉ nhận tín hiệu mà không chứa dữ liệu
B. k_msgq sao chép phần tử với kích thước cố định
C. k_sem tự lưu thông điệp có cấu trúc nhị phân
D. k_mutex dùng làm hàng đợi chứa các phần tử
Đáp án đúng: B

Trong Zephyr, tác vụ đưa con trỏ đối tượng đã cấp phát vào k_fifo cho tác vụ khác; trách nhiệm nào quan trọng?
A. Giả định k_fifo sao chép toàn bộ đối tượng khi gửi
B. Hủy đối tượng ngay sau lời gọi đưa vào k_fifo
C. Quản lý vòng đời đối tượng tới khi bên nhận dùng xong
D. Không cần kiểm tra đối tượng vì kernel sở hữu hết
Đáp án đúng: C

Một ISR trong Zephyr nhận ngắt GPIO và cần xử lý dữ liệu dài qua bus I2C có thể Block; nên tổ chức thao tác thế nào?
A. Đọc bus I2C đến khi hoàn tất ngay trong ISR
B. Đẩy công việc xuống k_work để xử lý tại thread
C. Chờ k_sem vô hạn trong ngắt để lấy bus
D. Gọi k_sleep ngay trong ISR rồi xử lý
Đáp án đúng: B

Tác vụ Zephyr muốn chờ nhiều sự kiện từ semaphore, signal hoặc FIFO mà không tự polling liên tục; cơ chế nào được thiết kế cho việc này?
A. k_poll theo dõi tập sự kiện cần chờ
B. k_mutex đợi đồng thời nhiều đối tượng
C. k_timer lưu mọi sự kiện trong hàng đợi
D. k_thread_join chờ cả semaphore và FIFO
Đáp án đúng: A

Một luồng Zephyr ở chế độ cooperative chạy vòng lặp không Yield; hiện tượng nào có thể ảnh hưởng đến các luồng preemptible sẵn sàng?
A. Kernel luôn chia tick đều giữa mọi kiểu luồng
B. Luồng preemptible luôn ngắt luồng cooperative
C. Mọi luồng được tăng ưu tiên sau một chu kỳ
D. Luồng cooperative có thể làm luồng kia đợi
Đáp án đúng: D

Trong Zephyr, nhóm cần bật các tùy chọn kernel và đồng thời mô tả UART cùng chân GPIO trên board; phân công công cụ nào đúng?
A. Devicetree cho tính năng, Kconfig cho driver pin
B. Kconfig cho tính năng, devicetree cho phần cứng
C. CMake cho chân GPIO, Kconfig cho địa chỉ UART
D. Kconfig cho pin điện, linker cho tùy chọn RTOS
Đáp án đúng: B

Một tác vụ chạy ổn lúc khởi động nhưng stack bị tràn khi lồng nhiều hàm xử lý lỗi; cách đo kiểm nào nên dùng?
A. Stack watermark và cơ chế phát hiện tràn
B. Tăng ưu tiên task để giảm bộ nhớ stack
C. Tăng tần số tick để stack tự giải phóng
D. Đổi tên task để tăng vùng nhớ còn trống
Đáp án đúng: A

Thiết bị nhỏ cần thời gian cấp phát dự đoán được và tránh phân mảnh heap sau nhiều ngày chạy; phương án nào đáng cân nhắc?
A. Cấp phát heap mới mỗi lần có mẫu dữ liệu
B. Giữ mọi buffer cũ đến khi reboot hệ thống
C. Cấp phát tĩnh các đối tượng dùng cố định
D. Mở rộng heap tự động sau khi gần cạn
Đáp án đúng: C

DMA hoàn tất nhận một khối ADC và tạo ngắt; cách nào giúp xử lý khối dữ liệu ngoài ISR mà ít ảnh hưởng tới ngắt khác?
A. ISR báo tín hiệu rồi tác vụ xử lý buffer
B. ISR trực tiếp tính mọi đặc trưng của buffer
C. ISR giữ mutex cho tới khi đọc hết buffer
D. ISR chờ tick tiếp theo rồi xử lý hoàn tất
Đáp án đúng: A

Trên Cortex-M dùng FreeRTOS, một ISR được đặt mức ưu tiên khẩn hơn giới hạn cho phép gọi API kernel; điều nào cần tuân thủ?
A. Dùng xQueueSendFromISR vì API này luôn an toàn
B. Giảm thời gian ISR là đủ để được gọi API
C. Dùng vTaskDelayFromISR để chờ đúng giới hạn
D. Không gọi API FromISR từ mức ưu tiên đó
Đáp án đúng: D

Một thiết bị chạy pin ngủ giữa các sự kiện và RTOS liên tục tạo tick dù không có việc; tính năng nào giúp giảm đánh thức không cần thiết?
A. Tăng tần số tick trong mọi trạng thái Idle
B. Tickless idle với nguồn đánh thức phù hợp
C. Giữ tác vụ Idle bận để tránh đổi ngữ cảnh
D. Tắt toàn bộ ngắt để kéo dài giấc ngủ
Đáp án đúng: B

Watchdog vẫn được feed bởi task ưu tiên cao dù task điều khiển đã kẹt không xử lý dữ liệu; thiết kế kiểm tra nào tốt hơn?
A. Feed mỗi vòng lặp độc lập trạng thái hệ thống
B. Tăng mức ưu tiên task feed để chạy thường hơn
C. Chỉ feed khi các tác vụ thiết yếu báo tiến triển
D. Tắt watchdog khi phát hiện task cần giám sát
Đáp án đúng: C

Callback software timer FreeRTOS làm công việc ghi flash trong 200 ms khiến các timer khác gọi chậm; nguyên nhân đáng chú ý là gì?
A. Callback luôn chạy độc lập trên một task riêng
B. Callback chạy trong timer service task chung
C. Callback thực hiện trực tiếp trong ngắt tick
D. Callback không bao giờ ảnh hưởng timer khác
Đáp án đúng: B

Callback hết hạn k_timer của Zephyr đang cố chờ mutex lâu để ghi cảm biến; cách tổ chức nào an toàn hơn?
A. Chờ mutex vô hạn ngay trong timer expiry callback
B. Tăng priority của callback để vượt mọi mutex
C. Gọi k_sleep trong callback rồi xử lý tiếp
D. Để callback ngắn, giao việc cho thread hoặc work
Đáp án đúng: D

Một tác vụ điều khiển có hạn 12 ms, riêng xử lý tốn tối đa 5 ms và chờ mutex tối đa 9 ms; kết luận nào phù hợp?
A. Hai phần này luôn kịp vì mỗi phần dưới 12 ms
B. Chỉ hai phần này đã có thể vượt hạn 12 ms
C. Tác vụ luôn kịp nếu CPU tổng dùng chưa 50%
D. Chờ mutex không được tính vào thời gian đáp ứng
Đáp án đúng: B

Khi đo jitter của tác vụ cảm biến chạy mỗi 10 ms, dữ liệu nào là phù hợp nhất để tính độ lệch khởi động?
A. Thời gian thiết bị bật nguồn cho đến lần đo cuối
B. Thời điểm bắt đầu thực tế so với mốc lịch từng kỳ
C. Tổng thời gian task ở trạng thái Blocked trong ngày
D. Thời gian trung bình mỗi lần ghi một mẫu flash
Đáp án đúng: B

Một tác vụ thời gian thực đôi lúc trễ khi tác vụ ghi log dùng mutex dài; thay đổi nào giải quyết đúng nút nghẽn?
A. Chỉ tăng ưu tiên tác vụ log lên cao nhất
B. Bật time slicing cho mọi mức ưu tiên khác
C. Giữ mutex cả lúc chờ ghi flash hoàn tất
D. Rút ngắn vùng giữ mutex và tách I/O chậm
Đáp án đúng: D

Nhóm xác nhận mọi thời hạn tác vụ trên bench thử không trễ nhưng ngoài hiện trường vẫn có trễ ngẫu nhiên; bước nào giúp tìm nguyên nhân tốt nhất?
A. Chỉ đo CPU trung bình và bỏ qua thời điểm đỉnh
B. Chỉ đọc số lần reboot mà không lưu thời điểm
C. Ghi trace ISR, scheduling và thời gian giữ khóa
D. Chỉ kiểm tra tên task đang có trong firmware
Đáp án đúng: C
