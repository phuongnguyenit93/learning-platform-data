Khi xây dựng thư viện C++ phải chạy trên Linux và Windows, anh/chị sẽ tách phần nghiệp vụ khỏi API hệ điều hành như thế nào để giữ khả năng kiểm thử và thay thế từng backend?
Một dịch vụ C++ mở hàng nghìn file và socket trong thời gian dài, anh/chị sẽ thiết kế lớp sở hữu native handle và cơ chế RAII như thế nào để tránh rò rỉ khi có ngoại lệ?
Khi một đối tượng C++ đang sở hữu file descriptor được truyền sang một worker khác, anh/chị sẽ thiết kế move semantics và giới hạn sao chép ra sao để không đóng tài nguyên hai lần?
Một lệnh gọi API hệ điều hành thất bại nhưng chỉ trả mã lỗi số, anh/chị sẽ xây dựng cơ chế chuyển lỗi thành thông tin chẩn đoán mà vẫn giữ ngữ cảnh thao tác và mã lỗi gốc như thế nào?
Một ứng dụng xử lý tệp có tên chứa tiếng Việt chạy đúng trên Linux nhưng không mở được cùng đường dẫn trên Windows, anh/chị sẽ phân tích encoding và API đường dẫn theo nền tảng ra sao?
Một dịch vụ kiểm tra tệp có tồn tại rồi mới mở để ghi, trong khoảng giữa hai thao tác tệp có thể bị thay thế, anh/chị sẽ đánh giá nguy cơ TOCTOU và ranh giới tin cậy như thế nào?
Một chương trình dọn dữ liệu đi theo symbolic link trong thư mục do người dùng kiểm soát và có thể xóa nhầm tệp ngoài vùng cho phép, anh/chị sẽ thiết kế kiểm tra đường dẫn và thao tác file an toàn ra sao?
Một công cụ sao lưu tạo file chứa thông tin khách hàng nhưng quyền mặc định cho phép người dùng khác đọc, anh/chị sẽ xác định chính sách quyền truy cập và thứ tự tạo tệp như thế nào?
Một tiến trình cập nhật file cấu hình đang chạy và bị mất điện giữa lúc ghi, anh/chị sẽ thiết kế ghi tạm, thay thế nguyên tử và chiến lược khôi phục phiên bản hợp lệ như thế nào?
Khi dữ liệu đã được ghi vào stream C++ nhưng vẫn mất sau sự cố nguồn điện, anh/chị sẽ giải thích khác biệt giữa flush bộ đệm và bảo đảm lưu bền vững tại hệ điều hành như thế nào?
Hai tiến trình ghi nhật ký chung vào một file và các dòng đôi khi bị trộn hoặc mất, anh/chị sẽ đánh giá atomic append, khóa file và cấu trúc ghi theo tiến trình ra sao?
Một chương trình xử lý bản ghi phải đọc và ghi các vùng độc lập của cùng tệp từ nhiều luồng, anh/chị sẽ so sánh thao tác seek dùng chung với I/O theo offset như thế nào?
Một lệnh đọc từ pipe hoặc socket trả ít byte hơn số lượng yêu cầu nhưng chưa gặp EOF, anh/chị sẽ thiết kế vòng đọc và hợp đồng bộ đệm để không làm mất khung dữ liệu như thế nào?
Một công cụ đọc file rất lớn bằng cách nạp toàn bộ nội dung vào vector khiến bộ nhớ tăng đột biến, anh/chị sẽ đánh giá đọc streaming, buffer size và throughput theo dữ liệu thực tế ra sao?
Khi một file được ánh xạ bằng memory-mapped I/O nhưng tiến trình khác rút ngắn file trong lúc truy cập, anh/chị sẽ phân tích tính an toàn, đồng bộ và cơ chế phát hiện lỗi như thế nào?
Một hệ thống tạo file log dạng sparse khiến kích thước hiển thị lớn hơn dung lượng ổ thực dùng, anh/chị sẽ phân biệt logical size và allocated size khi kiểm soát quota như thế nào?
Một công cụ 32-bit đọc các file dữ liệu dài hơn 4 GB và báo offset âm hoặc sai vị trí, anh/chị sẽ xác định kiểu offset, API hỗ trợ file lớn và cách kiểm thử biên ra sao?
Một tiến trình theo dõi thư mục bằng API notification bị bỏ sót thay đổi khi có hàng nghìn file được tạo cùng lúc, anh/chị sẽ xác định giới hạn hàng đợi sự kiện và chiến lược đối soát trạng thái như thế nào?
Một chương trình tạo file tạm để ghép dữ liệu rồi gặp lỗi ở giữa khiến thư mục đầy tệp rác sau nhiều ngày, anh/chị sẽ tổ chức ownership và cleanup tệp tạm trong cả luồng thành công lẫn lỗi ra sao?
Một ứng dụng dùng lớp iostream để đọc dữ liệu nhị phân đa nền tảng, nhưng các bản ghi có endian và kích cỡ kiểu khác nhau giữa máy, anh/chị sẽ xác định định dạng lưu trữ bền vững như thế nào?
Một dịch vụ phải chạy chương trình con với đối số chứa dấu cách và ký tự đặc biệt, anh/chị sẽ phân biệt API spawn trực tiếp với ghép lệnh qua shell để tránh sai đối số và rủi ro bảo mật ra sao?
Khi mã tạo tiến trình con hoạt động trên POSIX nhưng lỗi trên Windows, anh/chị sẽ xác định khác biệt về fork/exec, CreateProcess và mô hình handle kế thừa như thế nào?
Một tiến trình cha cần chạy công cụ chuyển đổi rồi thu cả stdout lẫn stderr, anh/chị sẽ thiết kế pipe và luồng đọc để tránh tiến trình con bị treo khi bộ đệm đầy như thế nào?
Một worker con đã kết thúc nhưng tiến trình cha không thu hồi trạng thái khiến hệ thống xuất hiện zombie process, anh/chị sẽ thiết kế quản lý vòng đời tiến trình và thu exit status như thế nào?
Một ứng dụng khởi chạy nhiều worker rồi đóng tiến trình cha, nhưng một số worker vẫn tiếp tục ghi file ngoài kiểm soát, anh/chị sẽ đánh giá process group, job object và cách chấm dứt toàn bộ nhóm như thế nào?
Một lệnh gọi công cụ ngoài trả mã thoát khác 0 nhưng thư viện C++ chỉ ghi nhận có output text, anh/chị sẽ xác định hợp đồng kết quả gồm exit code, signal và thông tin lỗi ra sao?
Một dịch vụ nhận tín hiệu dừng trong lúc đang ghi cơ sở dữ liệu và có thể để lại file trạng thái dở dang, anh/chị sẽ thiết kế trình tự shutdown và deadline dừng an toàn như thế nào?
Khi handler tín hiệu trên POSIX đang gọi hàm cấp phát bộ nhớ và ghi log phức tạp làm tiến trình thỉnh thoảng deadlock, anh/chị sẽ phân tích async-signal-safety và cách chuyển việc xử lý sang luồng thường ra sao?
Một chương trình đa luồng dùng fork rồi thực hiện công việc phức tạp trong tiến trình con trước exec, anh/chị sẽ đánh giá nguy cơ lock kế thừa và những thao tác được phép ở giai đoạn đó như thế nào?
Một ứng dụng chạy như service không có terminal nhưng vẫn ghi lỗi ra console và bị mất dấu khi restart, anh/chị sẽ thiết kế kênh logging và vòng đời dịch vụ theo hệ điều hành như thế nào?
Một worker xử lý video có thể tiêu thụ hết bộ nhớ và số file descriptor của máy, anh/chị sẽ xác định resource limits, quota và phản hồi lỗi khi bị giới hạn như thế nào?
Một chương trình tạo tiến trình con cần truyền thông tin cấu hình nhưng không được để lộ mật khẩu qua tham số dòng lệnh, anh/chị sẽ đánh giá các kênh truyền và phạm vi lộ dữ liệu của môi trường tiến trình ra sao?
Một công cụ cần chạy được từ nhiều working directory khác nhau nhưng tìm file tài nguyên theo đường dẫn tương đối và lỗi ở môi trường production, anh/chị sẽ xác định chính sách đường dẫn và vị trí tài nguyên như thế nào?
Một ứng dụng muốn tách tác vụ nặng khỏi process giao diện, anh/chị sẽ so sánh tiến trình con, thread và service độc lập theo khả năng cô lập lỗi, chi phí và triển khai như thế nào?
Hai tiến trình trên cùng máy cần trao đổi thông báo nhỏ với độ trễ thấp, anh/chị sẽ so sánh pipe, Unix domain socket và named pipe Windows theo quyền truy cập và vòng đời như thế nào?
Một ứng dụng chia sẻ vùng nhớ lớn cho nhiều tiến trình và mỗi tiến trình thấy giá trị bị ghi dở, anh/chị sẽ xác định giao thức đồng bộ shared memory và cơ chế bảo vệ tính nhất quán ra sao?
Khi một tiến trình đang giữ semaphore liên tiến trình bị crash trước khi giải phóng, anh/chị sẽ đánh giá khả năng phục hồi, timeout và nguy cơ treo của các tiến trình khác như thế nào?
Một hàng đợi message queue hệ điều hành bị đầy khi bên nhận xử lý chậm, anh/chị sẽ xác định giới hạn dung lượng, chính sách backpressure và xử lý mất thông điệp như thế nào?
Hai phiên bản ứng dụng trao đổi dữ liệu nhị phân qua IPC nhưng cấu trúc C++ thay đổi kích thước hoặc alignment, anh/chị sẽ thiết kế phiên bản hóa thông điệp độc lập với layout bộ nhớ như thế nào?
Một dịch vụ truyền file descriptor qua Unix domain socket cho tiến trình ít quyền hơn, anh/chị sẽ phân tích quyền sở hữu tài nguyên sau truyền và trách nhiệm đóng ở từng phía ra sao?
Một kênh IPC chỉ mở cho tiến trình cùng máy nhưng bị chương trình người dùng khác kết nối vào và gửi lệnh, anh/chị sẽ xác định cơ chế xác thực danh tính peer và kiểm soát quyền như thế nào?
Một server TCP bằng C++ chấp nhận kết nối từ nhiều client nhưng bị chậm khi một client gửi rất ít dữ liệu, anh/chị sẽ phân tích blocking I/O và mô hình quản lý kết nối ra sao?
Một client gọi send một lần cho thông điệp lớn rồi cho rằng tất cả byte đã được gửi, nhưng bên nhận thấy thiếu dữ liệu khi tải cao, anh/chị sẽ giải thích partial write và cách quản lý buffer chưa gửi như thế nào?
Hai thông điệp TCP được gửi liên tiếp nhưng bên nhận đôi khi nhận trong một lần đọc hoặc tách làm nhiều đoạn, anh/chị sẽ thiết kế framing protocol và kiểm tra độ dài thông điệp như thế nào?
Một hệ thống gửi bản tin trạng thái thiết bị bằng UDP và một số gói đến sai thứ tự hoặc không đến, anh/chị sẽ xác định yêu cầu độ tin cậy, sequence number và hành vi ứng dụng khi mất gói như thế nào?
Khi tên miền của dịch vụ đổi địa chỉ trong lúc app chạy, một client chỉ phân giải DNS khi startup và tiếp tục kết nối IP cũ, anh/chị sẽ đánh giá cơ chế resolve lại và quản lý timeout như thế nào?
Một socket client hỗ trợ cả IPv4 và IPv6 nhưng hoạt động trên một số mạng và timeout trên mạng khác, anh/chị sẽ kiểm tra address family, thứ tự thử kết nối và cấu hình endpoint ra sao?
Một yêu cầu mạng có timeout tổng 10 giây nhưng riêng bước DNS và kết nối có thể chiếm hết thời gian, anh/chị sẽ chia deadline cho các giai đoạn và xử lý hủy tác vụ như thế nào?
Một chương trình chuyển socket sang nonblocking mode nhưng xử lý EAGAIN như lỗi vĩnh viễn rồi đóng kết nối, anh/chị sẽ thiết kế vòng chờ readiness và điều kiện retry an toàn như thế nào?
Một server Linux dùng select để theo dõi rất nhiều socket và gặp giới hạn descriptor cũng như chi phí quét, anh/chị sẽ so sánh poll, epoll và mô hình event-driven theo tải thực như thế nào?
Khi một server dùng epoll ở chế độ edge-triggered nhưng chỉ đọc một lần mỗi sự kiện, kết nối có dữ liệu vẫn treo mà không nhận tiếp, anh/chị sẽ phân tích hợp đồng tiêu thụ dữ liệu và readiness như thế nào?
Một ứng dụng C++ trên Windows xử lý hàng nghìn yêu cầu socket bất đồng bộ, anh/chị sẽ đánh giá I/O completion ports so với mô hình readiness để quản lý completion và tài nguyên ra sao?
Một server gửi dữ liệu tới client chậm nhanh hơn tốc độ client đọc khiến bộ nhớ hàng đợi tăng liên tục, anh/chị sẽ thiết kế backpressure và giới hạn buffer cho từng kết nối như thế nào?
Một phía TCP đã đóng nửa chiều gửi nhưng vẫn cần đọc dữ liệu còn lại, anh/chị sẽ phân biệt EOF, half-close và socket error trong giao thức ứng dụng như thế nào?
Một client tự kết nối lại sau khi mất mạng nhưng gửi lặp yêu cầu tạo giao dịch đã được server thực hiện, anh/chị sẽ xác định idempotency và đối soát kết quả sau reconnect như thế nào?
Một dịch vụ giữ kết nối TCP mở lâu nhưng không biết peer đã biến mất sau sự cố mạng, anh/chị sẽ so sánh TCP keepalive và heartbeat tầng ứng dụng theo yêu cầu phát hiện lỗi như thế nào?
Khi tích hợp TLS vào client C++, anh/chị sẽ xác định việc kiểm chứng chứng chỉ, hostname, thời hạn và chính sách tin cậy để không vô hiệu hóa bảo mật khi gặp lỗi như thế nào?
Một server xử lý cả network I/O lẫn phép tính CPU dài trên cùng event loop khiến mọi client tăng độ trễ, anh/chị sẽ tổ chức thread pool và luồng xử lý tác vụ như thế nào?
Khi một dịch vụ có thể nhận kết nối nhanh hơn khả năng xử lý request, anh/chị sẽ thiết kế giới hạn kết nối và số tác vụ đang chờ để tránh cạn tài nguyên ra sao?
Một API C++ nhận callback network nhưng callback có thể được gọi sau khi đối tượng chủ đã bị hủy, anh/chị sẽ tổ chức lifetime và cancellation cho callback bất đồng bộ như thế nào?
Hai thread cùng sửa cấu trúc dữ liệu dùng chung mà không đồng bộ dẫn tới lỗi ngẫu nhiên trên release build, anh/chị sẽ phát hiện data race và xác định ranh giới sở hữu trạng thái như thế nào?
Một chương trình giữ mutex khi gọi API mạng chậm và các luồng khác bị treo dù không dùng mạng, anh/chị sẽ đánh giá phạm vi critical section và cách giảm lock contention như thế nào?
Một hàng đợi tác vụ C++ dùng condition_variable đôi lúc thức dậy nhưng hàng vẫn rỗng, anh/chị sẽ giải thích cách kiểm tra predicate và xử lý spurious wakeup ra sao?
Hai luồng cần giữ hai mutex khác nhau theo thứ tự trái nhau và production gặp deadlock hiếm, anh/chị sẽ xác định quy tắc lock ordering và phương pháp tái hiện như thế nào?
Một bộ đếm thống kê được tăng từ nhiều luồng và muốn dùng std::atomic thay mutex, anh/chị sẽ lựa chọn memory order dựa trên yêu cầu đồng bộ thực sự như thế nào?
Khi một cờ atomic báo dữ liệu đã sẵn sàng nhưng luồng đọc vẫn quan sát dữ liệu chưa khởi tạo đầy đủ, anh/chị sẽ phân tích quan hệ happens-before và release/acquire như thế nào?
Một ứng dụng có nhiều bộ đếm atomic độc lập nhưng throughput giảm do các bộ đếm nằm gần nhau trên cache line, anh/chị sẽ kiểm tra hiện tượng false sharing và cách đo ra sao?
Một thread pool nhận tác vụ không giới hạn và bộ nhớ tăng khi nguồn việc lớn hơn tốc độ xử lý, anh/chị sẽ thiết kế bounded queue cùng chính sách từ chối hoặc trì hoãn như thế nào?
Một tác vụ nền cần dừng khi dịch vụ shutdown nhưng đang chờ điều kiện lâu, anh/chị sẽ thiết kế cooperative cancellation và kiểm tra ranh giới dừng trong C++ như thế nào?
Một ứng dụng xử lý song song các yêu cầu ngắn và dài nhưng yêu cầu ngắn thường bị chờ lâu sau các tác vụ nặng, anh/chị sẽ đánh giá fairness và cách phân lớp hàng đợi như thế nào?
Một tiến trình xử lý âm thanh có yêu cầu độ trễ chặt và không thể chịu dừng lâu vì cấp phát bộ nhớ, anh/chị sẽ xác định hạn chế của real-time scheduling và cách đo worst-case latency như thế nào?
Một ứng dụng kết hợp thread và process để tăng throughput nhưng dữ liệu chia sẻ nhiều khiến chi phí IPC lớn, anh/chị sẽ lập phép đo để so sánh concurrency và isolation giữa các kiến trúc như thế nào?
Một thư viện C++ dùng buffer tự quản lý với pointer và capacity, khi dữ liệu nhận từ mạng dài bất thường có nguy cơ vượt kích thước, anh/chị sẽ xác định giới hạn và cách kiểm tra arithmetic overflow như thế nào?
Một dịch vụ tạo hàng triệu object ngắn hạn gây tốn thời gian allocator, anh/chị sẽ đánh giá pooling, custom allocator và rủi ro phân mảnh bộ nhớ như thế nào?
Khi thư viện plugin C++ được biên dịch bằng compiler khác với ứng dụng host và crash ở chỗ truyền std::string, anh/chị sẽ phân tích ABI, runtime và ranh giới giao diện nhị phân như thế nào?
Một ứng dụng nạp shared library ở runtime nhưng gặp undefined symbol chỉ trên máy khách, anh/chị sẽ truy vết symbol visibility, phiên bản thư viện và thứ tự liên kết như thế nào?
Khi hai thư viện dùng tên symbol trùng nhau làm một chức năng được gọi từ implementation không mong muốn, anh/chị sẽ xác định nguyên nhân xung đột và biện pháp kiểm chứng link map ra sao?
Một dự án cân nhắc liên kết thư viện tĩnh và thư viện động cho công cụ phân phối tới nhiều máy, anh/chị sẽ đánh giá kích thước, cập nhật phụ thuộc và tính tương thích ABI như thế nào?
Một module C++ chỉ build được khi link thủ công trên máy tác giả nhưng fail ở CI, anh/chị sẽ tổ chức target, include directories và dependency visibility trong CMake như thế nào?
Một dự án cần cross-compile từ Linux x86 sang ARM và vô tình link thư viện host thay cho target, anh/chị sẽ kiểm tra toolchain file, sysroot và định dạng binary như thế nào?
Một ứng dụng dùng các compiler flags khác nhau giữa các thư viện làm thay đổi ngoại lệ, RTTI hoặc cấu trúc ABI, anh/chị sẽ xác định ma trận tùy chọn biên dịch và kiểm chứng tương thích như thế nào?
Khi build release có kết quả khác giữa hai máy dù cùng commit, anh/chị sẽ truy nguồn compiler, dependency version, timestamp và đường dẫn build để cải thiện reproducibility như thế nào?
Một chương trình dùng các nhánh tiền xử lý theo hệ điều hành khiến behavior của Windows và Linux không còn đồng nhất, anh/chị sẽ tổ chức portability layer và ma trận kiểm thử như thế nào?
Một tính năng cần thao tác filesystem có thể dùng std::filesystem hoặc system call riêng, anh/chị sẽ chọn ranh giới thư viện chuẩn và API hệ điều hành dựa trên yêu cầu chức năng như thế nào?
Một bộ test file I/O luôn đạt trên ổ cục bộ nhưng lỗi khi chạy trên network filesystem, anh/chị sẽ xây kịch bản kiểm thử cache, atomicity và quyền truy cập như thế nào?
Một bộ test quản lý process khởi chạy công cụ hệ thống thực tế và phụ thuộc vào PATH của máy chạy CI, anh/chị sẽ cô lập môi trường, binary và exit code của tiến trình con như thế nào?
Một server socket vượt qua unit test parser nhưng lỗi khi client chia một thông điệp thành nhiều packet nhỏ, anh/chị sẽ xây integration test framing và partial I/O như thế nào?
Một thư viện gọi trực tiếp API hệ điều hành nên rất khó mô phỏng lỗi permission hoặc resource exhausted, anh/chị sẽ thiết kế abstraction và fault injection như thế nào?
Một ứng dụng ghi dữ liệu sai khi ổ đĩa đầy nhưng test chỉ chạy trên filesystem còn nhiều dung lượng, anh/chị sẽ lập kịch bản kiểm thử partial write, ENOSPC và rollback trạng thái ra sao?
Một service bị kill giữa lúc thay thế file dữ liệu và sau restart đọc phiên bản không hoàn chỉnh, anh/chị sẽ thiết kế crash-consistency test và tiêu chí kiểm tra phục hồi như thế nào?
Khi AddressSanitizer phát hiện use-after-free còn ThreadSanitizer phát hiện data race ở hai đường chạy khác nhau, anh/chị sẽ phân loại lỗi và tổ chức pipeline kiểm thử sanitizer như thế nào?
Một lỗi segmentation fault chỉ xuất hiện ở production và còn lại core dump, anh/chị sẽ sử dụng symbol debug, stack trace và phiên bản binary để truy nguyên như thế nào?
Một bản release đã strip symbol để giảm kích thước, nhưng đội vận hành không thể giải mã stack trace từ địa chỉ crash, anh/chị sẽ tổ chức lưu symbol và mapping build ID như thế nào?
Một dịch vụ Linux tiêu tốn CPU nhưng log không chỉ ra hàm tốn thời gian, anh/chị sẽ dùng sampling profiler và flame graph để xác định điểm nóng như thế nào?
Một request mất nhiều thời gian dù CPU thấp và ứng dụng không bận xử lý, anh/chị sẽ phân biệt off-CPU time, chờ lock và chờ I/O bằng số liệu nào?
Một benchmark chỉ so throughput trung bình và bỏ qua các request chậm bất thường, anh/chị sẽ xác định thêm p95, p99 latency và điều kiện tải khi đánh giá hiệu năng như thế nào?
Một tiến trình có RSS tăng đều sau nhiều giờ nhưng sanitizer không báo memory leak rõ ràng, anh/chị sẽ điều tra cache, fragmentation, mapped memory và native handle còn mở như thế nào?
Một tối ưu bộ nhớ làm giảm cấp phát nhưng lại tăng contention và độ trễ của server nhiều luồng, anh/chị sẽ thiết kế benchmark có kiểm soát để nhận biết trade-off như thế nào?
Một ứng dụng C++ chạy tốt trên workstation nhưng chậm trên máy ARM mục tiêu có cache và storage khác, anh/chị sẽ thiết kế phép đo trực tiếp trên target và so sánh profile như thế nào?
Một hệ thống dùng asynchronous I/O để tăng throughput nhưng số syscall giảm không đi kèm giảm độ trễ, anh/chị sẽ xác định các chỉ số chờ, hàng đợi và contention cần đo ra sao?
Một dịch vụ nhận đường dẫn tệp từ request bên ngoài và có thể đọc ra ngoài thư mục được phép, anh/chị sẽ phân tích path traversal, canonicalization và cách giới hạn quyền filesystem như thế nào?
Một ứng dụng xây chuỗi command bằng cách ghép tham số do người dùng nhập rồi gọi shell, anh/chị sẽ đánh giá nguy cơ command injection và cách truyền tham số có cấu trúc ra sao?
Một daemon chạy quyền root dù chỉ một thao tác lúc khởi động cần đặc quyền, anh/chị sẽ thiết kế privilege separation và hạn chế tác động khi tiến trình bị khai thác như thế nào?
Một service xử lý frame IPC do tiến trình khác gửi và có thể nhận độ dài không hợp lệ, anh/chị sẽ xác định giới hạn buffer, kiểm tra input và chiến lược đóng kết nối lỗi như thế nào?
Một ứng dụng ghi toàn bộ command line và biến môi trường khi crash, vô tình đưa token và mật khẩu vào log, anh/chị sẽ xác định chính sách redaction và quyền truy cập dữ liệu chẩn đoán như thế nào?
Một dịch vụ cần nhận cấu hình thay đổi khi đang chạy nhưng không được gây race giữa các thread, anh/chị sẽ thiết kế bản snapshot cấu hình và thời điểm áp dụng có kiểm soát như thế nào?
Một binary C++ dùng nhiều shared libraries nhưng chỉ chạy trên máy phát triển do thiếu thư viện runtime tại máy đích, anh/chị sẽ xác định dependency closure và quy trình đóng gói như thế nào?
Một bản cập nhật daemon đổi cấu trúc file trạng thái trên đĩa và phiên bản trước không thể đọc sau rollback, anh/chị sẽ lập chiến lược tương thích định dạng và kế hoạch phục hồi dữ liệu như thế nào?
Một service C++ được systemd khởi động lại liên tục sau crash nhưng mỗi lần khởi động lại tiếp tục xử lý cùng tác vụ gây lỗi, anh/chị sẽ thiết kế chính sách restart, readiness và quản lý tác vụ lỗi như thế nào?
Một dịch vụ cần dừng an toàn khi triển khai phiên bản mới nhưng vẫn còn kết nối TCP đang phục vụ, anh/chị sẽ lập trình tự ngừng accept, drain request và giải phóng tài nguyên với deadline như thế nào?
Một pipeline CI chỉ chạy unit test trên Linux debug nhưng release còn phải hỗ trợ Windows và ARM, anh/chị sẽ thiết kế ma trận build, link, sanitizer và integration test trên nền tảng đích như thế nào?
Một tính năng C++ thay đổi lớp thao tác file và network trong cùng bản phát hành, anh/chị sẽ xác định smoke test và tiêu chí nghiệm thu nhằm phát hiện lỗi quyền, đường dẫn và kết nối sau triển khai như thế nào?
Khi bàn giao một dịch vụ hệ thống C++ cho đội vận hành, anh/chị sẽ yêu cầu những bằng chứng nào về binary, symbol, dependency, giới hạn tài nguyên, profile, kịch bản crash và phục hồi để có thể hỗ trợ production?
