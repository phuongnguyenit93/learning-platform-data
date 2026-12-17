Bạn phân biệt hệ điều hành thời gian thực với hệ điều hành đa nhiệm thông thường dựa trên tính dự đoán được của độ trễ và thời hạn như thế nào?
Khi một vi điều khiển vừa lấy mẫu cảm biến định kỳ vừa điều khiển động cơ, bạn xác định tác vụ nào thực sự cần ràng buộc thời gian cứng ra sao?
Bạn phân biệt hard real-time, firm real-time và soft real-time qua hậu quả khi bỏ lỡ deadline trong thiết bị nhúng như thế nào?
Bạn chọn sử dụng FreeRTOS, Zephyr hay vòng lặp bare-metal dựa trên số tác vụ, bộ nhớ, ngoại vi và yêu cầu thời gian như thế nào?
Trong thiết kế RTOS, bạn chuyển các chức năng lấy mẫu, xử lý tín hiệu, truyền thông và ghi log thành những tác vụ độc lập dựa trên tiêu chí nào?
Bạn xác định chu kỳ, deadline tương đối, thời gian thực thi và mức ưu tiên cho một tác vụ đọc cảm biến mỗi 5 ms như thế nào?
Khi nhiều tác vụ tranh chấp cùng CPU, bạn giải thích cơ chế lập lịch ưu tiên có quyền tiền nhiệm ảnh hưởng đến thời điểm chạy như thế nào?
Bạn so sánh lập lịch tiền nhiệm và lập lịch hợp tác trong Zephyr theo khả năng đáp ứng tác vụ khẩn cấp và nguy cơ một luồng giữ CPU ra sao?
Trong FreeRTOS, bạn kiểm tra cách các tác vụ cùng mức ưu tiên chia sẻ CPU và ảnh hưởng của cấu hình time slicing như thế nào?
Bạn phân biệt thời điểm tác vụ ở trạng thái ready, running, blocked và suspended để chẩn đoán vì sao một tác vụ không được chạy ra sao?
Khi tác vụ ưu tiên cao luôn sẵn sàng chạy, bạn sẽ tìm nguyên nhân khiến tác vụ ưu tiên thấp bị starvation và lựa chọn hướng xử lý như thế nào?
Bạn xác định mức ưu tiên cho tác vụ điều khiển, tác vụ giao tiếp mạng và tác vụ ghi nhật ký bằng phân tích deadline thay vì chỉ theo mức độ quan trọng nghiệp vụ ra sao?
Nếu hai tác vụ có chu kỳ 10 ms và 100 ms nhưng thời gian xử lý khác nhau, bạn sẽ đánh giá mức ưu tiên theo chu kỳ và yêu cầu đáp ứng như thế nào?
Bạn phân biệt lập lịch rate-monotonic với earliest-deadline-first ở mức nguyên lý và điều kiện áp dụng trong môi trường RTOS nhúng ra sao?
Bạn sử dụng độ sử dụng CPU của các tác vụ định kỳ để sàng lọc sớm một cấu hình có nguy cơ quá tải như thế nào?
Khi một tác vụ xử lý tín hiệu tăng thời gian chạy từ 2 ms lên 7 ms trong giờ cao điểm, bạn đánh giá khả năng ảnh hưởng tới các deadline khác ra sao?
Bạn xác định độ trễ từ lúc sự kiện vật lý xảy ra đến lúc tác vụ ứng dụng bắt đầu xử lý bằng các thành phần thời gian nào?
Bạn phân biệt độ trễ ngắt, độ trễ đánh thức tác vụ và thời gian đáp ứng end-to-end khi đo một luồng xử lý thời gian thực như thế nào?
Nếu tốc độ tick của RTOS là 1 kHz, bạn phân tích giới hạn độ phân giải khi dùng tick để đặt lịch cho một công việc cần độ chính xác micro giây ra sao?
Bạn so sánh trì hoãn tương đối với đánh thức định kỳ theo thời điểm tuyệt đối để tránh trôi pha trong vòng lặp tác vụ như thế nào?
Trong FreeRTOS, bạn lựa chọn cách thực hiện tác vụ định kỳ bằng vTaskDelayUntil so với vTaskDelay dựa trên yêu cầu jitter ra sao?
Bạn xác định cơ chế ngủ định kỳ của thread trong Zephyr và ảnh hưởng của việc công việc chạy quá chu kỳ dự kiến như thế nào?
Nếu tác vụ được yêu cầu chạy mỗi 20 ms nhưng một chu kỳ mất 25 ms, bạn sẽ xác định hành vi khi vượt kỳ và cách phát hiện bỏ lỡ hạn ra sao?
Bạn thiết kế phép đo jitter của tác vụ lấy mẫu theo dấu thời gian thực tế và thời điểm đánh thức kỳ vọng như thế nào?
Khi cảm biến phát ngắt liên tục, bạn quyết định phần công việc nào xử lý trực tiếp trong ISR và phần nào chuyển sang task như thế nào?
Bạn sẽ phân tích tác hại của việc giữ ISR quá lâu đối với các ngắt ưu tiên khác và thời gian đáp ứng của tác vụ như thế nào?
Bạn phân biệt các hàm API được phép gọi từ ISR với API chỉ được gọi từ task trong FreeRTOS và cách kiểm chứng cấu hình ưu tiên ngắt ra sao?
Khi một ngắt thông báo có dữ liệu mới, bạn so sánh task notification, semaphore và queue của FreeRTOS để đánh thức tác vụ tiêu thụ như thế nào?
Bạn lựa chọn k_sem, k_msgq hoặc k_fifo trong Zephyr để truyền sự kiện và dữ liệu giữa ngắt với thread dựa trên đặc điểm tải nào?
Nếu một ISR vừa đẩy dữ liệu vào bộ đệm vừa đánh thức tác vụ, bạn làm thế nào để tránh race condition giữa việc ghi dữ liệu và đọc dữ liệu?
Bạn phân biệt ngắt có thể lồng nhau với chuyển ngữ cảnh sang tác vụ ưu tiên cao sau ISR và ảnh hưởng của từng cơ chế tới độ trễ ra sao?
Khi có ngắt DMA báo hoàn tất truyền dữ liệu, bạn thiết kế cách chuyển quyền sở hữu bộ đệm cho tác vụ xử lý mà không sao chép không cần thiết ra sao?
Bạn xác định lúc nào nên dùng polling, interrupt hoặc DMA cho một ngoại vi tốc độ cao có giới hạn CPU và deadline như thế nào?
Nếu một đợt ngắt dồn dập gây quá tải CPU, bạn đánh giá giải pháp gom sự kiện, điều tiết nguồn ngắt hoặc chuyển xử lý sang worker như thế nào?
Bạn phân biệt message queue, mailbox và shared memory theo yêu cầu thứ tự dữ liệu, dung lượng và chi phí truyền giữa các tác vụ ra sao?
Khi một queue chứa bản ghi cảm biến kích thước lớn, bạn quyết định truyền bản sao dữ liệu hay con trỏ kèm quy tắc sở hữu bộ nhớ như thế nào?
Bạn sẽ phát hiện và xử lý tình trạng producer gửi nhanh hơn consumer làm hàng đợi đầy mà không để mất các thông điệp an toàn như thế nào?
Nếu queue nhận dữ liệu bị đầy, bạn thiết kế chính sách block, drop-oldest, drop-newest hoặc backpressure dựa trên ý nghĩa của từng loại dữ liệu ra sao?
Bạn phân biệt semaphore đếm với mutex khi cần quản lý số tài nguyên khả dụng và bảo vệ một tài nguyên dùng chung như thế nào?
Bạn lựa chọn binary semaphore và task notification cho tín hiệu hoàn tất ngoại vi trong FreeRTOS dựa trên số bên nhận và chi phí bộ nhớ ra sao?
Khi nhiều task phải chờ một nhóm cờ trạng thái, bạn đánh giá event group của FreeRTOS theo điều kiện chờ tất cả hoặc bất kỳ sự kiện nào như thế nào?
Bạn dùng event, semaphore và condition-like signaling trong Zephyr để tránh polling liên tục khi chờ trạng thái hệ thống như thế nào?
Bạn phân biệt timeout khi nhận queue với một thông điệp hợp lệ có nội dung rỗng để tránh nhầm trạng thái giao tiếp giữa các tác vụ ra sao?
Khi một tác vụ bị chặn chờ mutex trong lúc có deadline 10 ms, bạn xác định thời gian chờ khóa vào ngân sách đáp ứng như thế nào?
Bạn giải thích tình huống priority inversion khi tác vụ ưu tiên thấp giữ mutex, tác vụ cao phải chờ và tác vụ trung bình vẫn chạy như thế nào?
Bạn phân tích cơ chế priority inheritance của mutex và giới hạn của nó khi nhiều khóa hoặc chuỗi phụ thuộc cùng xuất hiện như thế nào?
Nếu một tác vụ gọi semaphore như mutex để bảo vệ SPI dùng chung, bạn sẽ kiểm tra việc thiếu cơ chế kế thừa ưu tiên ảnh hưởng tới thời hạn ra sao?
Bạn xây dựng thứ tự lấy khóa nhất quán giữa hai tác vụ truy cập I2C và bộ nhớ log để tránh deadlock như thế nào?
Khi một task giữ mutex rồi thực hiện thao tác mạng có thể chặn lâu, bạn tìm cách giảm thời gian giữ khóa và độ trễ chờ ra sao?
Bạn phân biệt critical section, mutex và vô hiệu hóa ngắt theo phạm vi bảo vệ, thời lượng chặn và khả năng sử dụng trong ISR như thế nào?
Bạn quyết định khi nào biến chia sẻ cần thao tác nguyên tử hoặc hàng rào bộ nhớ thay vì chỉ khai báo volatile như thế nào?
Nếu bộ xử lý đa lõi chạy Zephyr SMP, bạn xác định vì sao tắt ngắt cục bộ không đủ để bảo vệ dữ liệu dùng chung trên các lõi ra sao?
Bạn kiểm tra tính nhất quán của bộ đếm sự kiện 64 bit được cập nhật từ ISR trên MCU 32 bit bằng chiến lược đồng bộ nào?
Khi dữ liệu cảm biến được ghi vào một buffer vòng và đọc bởi task khác, bạn thiết kế chỉ số đọc/ghi, xử lý tràn và hàng rào bộ nhớ như thế nào?
Bạn sử dụng hàng đợi hoặc cơ chế chuyển quyền sở hữu để tránh truy cập đồng thời vào bộ đệm DMA đang được ngoại vi cập nhật như thế nào?
Nếu hai task cùng đọc một cấu hình và thỉnh thoảng có task thay đổi cấu hình, bạn xây dựng cơ chế cập nhật nhất quán mà không khóa quá lâu ra sao?
Bạn xác định trường hợp nào thích hợp dùng timer phần mềm thay vì timer phần cứng để đáp ứng thời điểm xử lý yêu cầu ra sao?
Khi callback timer phần mềm trong FreeRTOS chạy lâu, bạn phân tích ảnh hưởng đến timer service task và các timer khác như thế nào?
Bạn sử dụng timer và workqueue trong Zephyr để hoãn xử lý mà không làm callback chạy quá lâu trong ngữ cảnh không phù hợp như thế nào?
Nếu một timer định kỳ bị callback trước kéo dài, bạn kiểm tra khả năng cộng dồn sự kiện và trôi thời điểm thực thi bằng cách nào?
Bạn xác định cách chọn tick rate dựa trên độ chính xác thời gian, chi phí ngắt tick và điện năng của hệ thống nhúng ra sao?
Khi bật tickless idle để tiết kiệm pin, bạn đánh giá sai lệch thời gian đánh thức và ảnh hưởng đến tác vụ có deadline ngắn như thế nào?
Bạn phân biệt idle task, idle hook và cơ chế sleep của nền tảng khi lập kế hoạch đưa MCU vào chế độ công suất thấp ra sao?
Trong thiết bị sử dụng pin, bạn đo tác động của context switching thường xuyên và tần suất timer lên tiêu thụ năng lượng như thế nào?
Bạn xác định kích thước stack cho mỗi task từ đường gọi hàm, ngắt lồng nhau và độ sâu xử lý trong trường hợp xấu nhất như thế nào?
Bạn phân biệt cấp phát động, cấp phát tĩnh và memory pool khi thiết kế RTOS cần hoạt động liên tục nhiều năm như thế nào?
Nếu bộ nhớ heap bị phân mảnh sau hàng nghìn lần tạo và xóa đối tượng, bạn lựa chọn cách cấp phát ổn định hơn và phép kiểm chứng nào?
Bạn sử dụng high-water mark của task stack trong FreeRTOS để đánh giá phần dự phòng và nhận biết giới hạn của phép đo này như thế nào?
Bạn xác định cách giám sát stack usage và phát hiện stack overflow trên Zephyr khi nhiều thread có tải thay đổi theo tình huống ra sao?
Nếu một task xử lý JSON lớn có nguy cơ dùng quá stack, bạn cân nhắc đặt bộ đệm ở stack, heap hoặc vùng tĩnh theo tiêu chí nào?
Bạn phân tích ảnh hưởng của việc gọi hàm thư viện không reentrant từ nhiều task tới dữ liệu dùng chung và tính đúng đắn như thế nào?
Khi task ưu tiên cao dùng malloc hoặc ghi flash có độ trễ không ổn định, bạn đánh giá rủi ro với thời hạn cứng và chọn hướng thay đổi ra sao?
Bạn xác định worst-case execution time của luồng điều khiển có nhánh hiếm, ngắt và tranh chấp bus dựa trên những phương pháp đo hoặc phân tích nào?
Bạn phân biệt thời gian thực thi riêng tác vụ với thời gian đáp ứng từ khi được kích hoạt tới khi hoàn tất có tính cả tiền nhiệm và chờ khóa như thế nào?
Khi thời gian đáp ứng đo thực tế thấp hơn deadline ở mọi ca kiểm thử, bạn đánh giá vì sao chưa thể kết luận bảo đảm deadline trong mọi tình huống ra sao?
Bạn xây dựng ngân sách thời gian cho chuỗi ISR, tác vụ xử lý, queue và thao tác ngoại vi để đáp ứng thời hạn end-to-end như thế nào?
Nếu ngắt điều khiển động cơ bị trễ chỉ khi mạng hoạt động mạnh, bạn xác định những điểm cần trace để truy nguyên việc ngắt bị che hoặc CPU bị chiếm ra sao?
Bạn chọn độ phân giải timer đo và phương pháp gắn timestamp để đo latency micro giây mà không làm thay đổi đáng kể lịch thực thi như thế nào?
Bạn sử dụng trace event của FreeRTOS hoặc Zephyr để phân biệt task chạy quá lâu, bị chặn đồng bộ và bị tác vụ ưu tiên cao tiền nhiệm như thế nào?
Bạn xây dựng thống kê median, phân vị cao và trường hợp cực đại của jitter nhưng vẫn đánh giá yêu cầu giới hạn cứng ra sao?
Khi có nhiều luồng xử lý bất đồng bộ, bạn liên kết correlation ID và timestamp qua queue để đo thời hạn từ cảm biến tới tác động đầu ra như thế nào?
Bạn phân tích ảnh hưởng của cache, DMA, tranh chấp bus và truy cập flash tới tính dự đoán được của thời gian chạy trên MCU như thế nào?
Bạn xây dựng bài kiểm thử tải cực đại gồm ngắt nhanh, queue đầy và nhiều task sẵn sàng để kiểm chứng biên thời gian của hệ thống như thế nào?
Nếu một tác vụ thỉnh thoảng vượt deadline khi ghi log, bạn xác định cách di chuyển thao tác không quan trọng ra khỏi đường găng xử lý ra sao?
Bạn phân biệt deadline miss do quá tải tính toán với miss do chờ tài nguyên hoặc lỗi lập lịch từ dữ liệu trace như thế nào?
Bạn xác định cách xử lý khi một tác vụ định kỳ hoàn tất muộn, gồm bỏ kỳ, gộp dữ liệu hoặc tiếp tục xử lý, dựa trên yêu cầu an toàn như thế nào?
Trong hệ thống điều khiển có watchdog, bạn thiết kế điều kiện feed watchdog dựa trên tiến triển thực của tác vụ quan trọng thay vì chỉ tick timer như thế nào?
Nếu một task ưu tiên cao rơi vào vòng lặp bận nhưng watchdog vẫn được feed từ ISR, bạn sẽ sửa cơ chế giám sát để phát hiện hệ thống không tiến triển ra sao?
Bạn thiết kế cơ chế giám sát deadline bằng phần mềm hoặc timer phần cứng để phân biệt sự cố quá hạn với mất tín hiệu thiết bị như thế nào?
Khi watchdog reset MCU sau một lần deadlock, bạn lưu dấu chẩn đoán tối thiểu qua reboot mà không gây thêm lỗi ghi flash như thế nào?
Bạn phân biệt xử lý lỗi có thể phục hồi bằng khởi động lại task với lỗi cần đưa toàn hệ thống về trạng thái an toàn như thế nào?
Bạn bảo đảm thứ tự khởi tạo driver, queue, semaphore và task trước khi scheduler chạy để tránh task dùng tài nguyên chưa sẵn sàng như thế nào?
Bạn xác định trường hợp cần dùng thread của Zephyr với cấu hình stack, ưu tiên và lựa chọn cooperative/preemptive dựa trên thiết kế chức năng ra sao?
Khi chuyển một ứng dụng FreeRTOS sang Zephyr, bạn kiểm tra khác biệt về ưu tiên task, API đồng bộ và cấu hình tick để tránh thay đổi hành vi thời gian như thế nào?
Bạn sử dụng devicetree trong Zephyr để mô tả phần cứng và tách thông số ngoại vi khỏi logic thread theo những nguyên tắc nào?
Bạn sử dụng Kconfig trong Zephyr để kiểm soát các tính năng kernel, mức cấp phát bộ nhớ và khả năng chạy trên MCU dung lượng thấp ra sao?
Khi hai build FreeRTOS khác nhau về tick rate, mức ưu tiên và cấu hình hỗ trợ ISR, bạn xác định cách quản lý cấu hình và kiểm thử hồi quy như thế nào?
Bạn kiểm tra hành vi scheduler sau khi tác vụ tự suspend, resume hoặc được đánh thức từ ISR để ngăn mất sự kiện hoặc trì hoãn không chủ đích ra sao?
Trong một thiết bị gồm task xử lý định kỳ và task phục vụ mạng, bạn thiết kế chiến lược giới hạn tác động của tải mạng đột biến đến deadline điều khiển như thế nào?
Bạn thiết kế kiểm thử fault injection bằng cách trì hoãn consumer, chiếm mutex và giả lập ngắt dồn dập để phát hiện lỗi đồng bộ tiềm ẩn ra sao?
Bạn xác định tiêu chí chấp nhận cuối cùng của hệ thống RTOS theo tỷ lệ bỏ lỡ thời hạn, độ trễ cực đại, mức sử dụng CPU và dự phòng bộ nhớ như thế nào?
