Câu 1: Một lớp C++ sở hữu duy nhất file descriptor POSIX và phải đóng cả khi có exception. Thiết kế nào phù hợp?
A. Lớp copyable giữ int fd mà không định nghĩa destructor.
B. Lớp lưu tham chiếu fd và không quản lý thời gian sống.
C. Lớp dùng con trỏ trần, chỉ đóng fd trong hàm main.
D. Lớp move-only có destructor gọi close khi fd hợp lệ.
Đáp án đúng: D

Câu 2: Hàm nhận std::unique_ptr để chuyển quyền sở hữu tài nguyên từ caller. Cách truyền nào phù hợp?
A. Copy trực tiếp unique_ptr vào hàm nhận giá trị.
B. Chuyển unique_ptr qua std::move khi gọi hàm.
C. Dùng std::ref để tạo bản sao sở hữu mới.
D. Dùng get để chuyển cùng quyền sở hữu vào hàm.
Đáp án đúng: B

Câu 3: Một hàm C++ có liên kết ngoài được định nghĩa không inline trong header và header được include ở nhiều file .cpp. Cách sửa nào giữ một định nghĩa chung?
A. Định nghĩa static trong header cho từng file .cpp.
B. Định nghĩa lại hàm trong mỗi file .cpp cần gọi.
C. Thêm include guard mà giữ nguyên mọi định nghĩa.
D. Khai báo header, định nghĩa ở đúng một file .cpp.
Đáp án đúng: D

Câu 4: C++ cần gọi hàm được xuất từ thư viện biên dịch bằng C, nhưng linker tìm sai tên symbol. Khai báo nào cần kiểm tra?
A. Khai báo hàm liên kết C với extern "C".
B. Đặt các hàm C trong một anonymous namespace.
C. Thêm constexpr vào lời khai báo hàm C.
D. Dùng overload tên hàm C ngay trong file C++.
Đáp án đúng: A

Câu 5: Một thư viện CMake có header công khai được dùng cả khi biên dịch thư viện lẫn executable tiêu thụ thư viện. Scope include directory nào phù hợp?
A. PRIVATE trong target_include_directories của thư viện.
B. INTERFACE trong target_include_directories của thư viện.
C. PUBLIC trong target_include_directories của thư viện.
D. SYSTEM ở riêng target_include_directories của app.
Đáp án đúng: C

Câu 6: Một thư viện CMake dùng dependency chỉ trong phần triển khai .cpp, header công khai không cần dependency đó. Scope liên kết nào mô tả ý định?
A. PRIVATE trong target_link_libraries cho dependency.
B. PUBLIC trong target_link_libraries cho dependency.
C. INTERFACE trong target_link_libraries cho dependency.
D. IMPORTED trong target_link_libraries cho dependency.
Đáp án đúng: A

Câu 7: Hàm xử lý một vùng byte do caller sở hữu, cần xem dữ liệu và độ dài mà không cấp phát hoặc sở hữu mới. Kiểu C++20 nào phù hợp?
A. std::vector<std::byte> để sao chép dữ liệu.
B. std::unique_ptr<std::byte[]> để nhận quyền sở hữu.
C. std::array<std::byte, 1> để giữ một byte.
D. std::span<const std::byte> làm view không sở hữu.
Đáp án đúng: D

Câu 8: Công cụ C++ cần ghép thư mục gốc với tên tệp theo quy tắc đường dẫn của nền tảng. Cách nào phù hợp?
A. Ghép std::filesystem::path bằng toán tử /.
B. Ghép std::string với dấu slash cố định.
C. Ghép std::string với ký tự backslash cứng.
D. Ghép con trỏ char bằng hàm strcat thủ công.
Đáp án đúng: A

Câu 9: Công cụ đo thời lượng xử lý tệp cần đồng hồ không bị chỉnh bởi việc thay đổi thời gian hệ thống. Đồng hồ nào phù hợp?
A. std::chrono::system_clock để đo khoảng thời gian.
B. std::chrono::high_resolution_clock luôn là monotonic.
C. std::chrono::steady_clock để đo khoảng thời gian.
D. std::time_t đọc mốc thời gian từ đồng hồ tường.
Đáp án đúng: C

Câu 10: Muốn dùng std::filesystem::remove mà nhận lỗi theo mã thay vì ném filesystem_error. Cách nào phù hợp?
A. Dùng overload nhận std::error_code tham chiếu.
B. Dùng overload nhận std::exception_ptr tham chiếu.
C. Dùng overload nhận std::optional<bool> tham chiếu.
D. Dùng overload nhận std::string_view tham chiếu.
Đáp án đúng: A

Câu 11: Buffer mạng có thể không được căn chỉnh theo kiểu số đích và phải đọc vài byte thành số nguyên. Cách nào tránh dereference sai alignment?
A. Ép reinterpret_cast rồi dereference số từ buffer.
B. Sao chép bằng std::memcpy vào biến số đã căn chỉnh.
C. Ép static_cast con trỏ byte thành con trỏ số.
D. Đọc số qua union chưa được kích hoạt thành viên.
Đáp án đúng: B

Câu 12: Công cụ cần kiểm thử xử lý short write khi ghi tệp, nhưng tệp thường hiếm khi trả về ít byte. Cách kiểm thử nào phù hợp?
A. Chỉ ghi một buffer nhỏ rồi kiểm file tồn tại.
B. Chỉ kiểm open trả fd hợp lệ trước khi write.
C. Chỉ chạy luồng ghi thành công trên tmpfs.
D. Mock write trả ít byte và kiểm tra ghi tiếp.
Đáp án đúng: D

Câu 13: Ứng dụng C++ đọc binary record từ tệp trên Windows và Linux, không muốn chuyển đổi newline của text mode. Chế độ nào phù hợp?
A. Mở std::ifstream bằng std::ios::app.
B. Mở std::ifstream bằng std::ios::ate.
C. Mở std::ifstream bằng std::ios::binary.
D. Mở std::ifstream bằng std::ios::trunc.
Đáp án đúng: C

Câu 14: API open POSIX thành công trả về loại kết quả nào để thao tác read hoặc write?
A. Con trỏ FILE* quản lý bởi thư viện stdio.
B. Con trỏ HANDLE quản lý bởi thư viện Windows.
C. Số nguyên file descriptor có giá trị không âm.
D. Con trỏ std::fstream quản lý bởi C++ runtime.
Đáp án đúng: C

Câu 15: Hai descriptor tạo ra sau dup cùng tham chiếu một tệp đã mở. Quan hệ file offset nào đúng?
A. Chúng có hai offset độc lập cho mọi lời gọi read.
B. Chúng dùng chung offset của open file description.
C. Chúng luôn có offset bằng không cho tới close.
D. Chúng chỉ chia sẻ offset nếu gọi dup2 thêm lần.
Đáp án đúng: B

Câu 16: Công cụ muốn mở descriptor trong cha nhưng không rò sang chương trình mới sau exec thành công. Cờ nào phù hợp?
A. O_NONBLOCK khi tạo descriptor của tệp.
B. O_APPEND khi tạo descriptor của tệp.
C. O_CLOEXEC khi tạo descriptor của tệp.
D. O_SYNC khi tạo descriptor của tệp.
Đáp án đúng: C

Câu 17: Nhiều thread cùng đọc từ một descriptor nhưng mỗi thread có vị trí đọc riêng và không muốn đổi offset chung. API nào phù hợp?
A. read với biến offset local ở mỗi thread.
B. lseek rồi read mà không khóa các thread.
C. fread qua FILE chia sẻ với các thread.
D. pread với offset chỉ định ở mỗi lượt đọc.
Đáp án đúng: D

Câu 18: Một lời gọi write ghi được ít byte hơn yêu cầu nhưng trả về số dương. Chương trình cần làm gì để ghi đủ buffer?
A. Ghi lại toàn bộ buffer và bỏ qua số byte đã ghi.
B. Tiếp tục ghi từ byte chưa được ghi cho tới khi đủ.
C. Coi lần ghi đã thành công đầy đủ và đóng tệp.
D. Đặt lại offset về đầu tệp sau mỗi lượt ghi.
Đáp án đúng: B

Câu 19: read trả -1 và errno=EINTR trước khi nhận byte nào trên descriptor đang mở hợp lệ. Xử lý nào hợp lý?
A. Cân nhắc gọi read lại sau khi kiểm trạng thái hủy.
B. Coi là EOF và kết thúc luồng đọc ngay lập tức.
C. Cộng số byte yêu cầu vào offset rồi đọc tiếp.
D. Gọi close trên mọi descriptor khác của tiến trình.
Đáp án đúng: A

Câu 20: Một đường dẫn bị đổi tên sau khi fd được mở; cần lấy metadata đúng object đang mở thay vì tên tệp. API nào phù hợp?
A. stat lấy metadata bằng đường dẫn cũ của tệp.
B. lstat lấy metadata bằng đường dẫn mới dự đoán.
C. access lấy metadata bằng đường dẫn ban đầu.
D. fstat lấy metadata bằng descriptor đang giữ.
Đáp án đúng: D

Câu 21: Chương trình ghi bản mới vào tệp tạm cùng filesystem và muốn thay thế tên tệp đích bằng một thao tác nguyên tử ở namespace. API nào phù hợp?
A. rename thay entry tên đích bằng tên tệp nguồn.
B. unlink rồi open để tạo lại tệp ở tên đích.
C. copy_file rồi unlink bản nguồn sau khi copy.
D. link rồi xóa tệp nguồn để hoàn tất thao tác.
Đáp án đúng: A

Câu 22: Sau khi ghi dữ liệu qua descriptor, chương trình cần yêu cầu đồng bộ dữ liệu tệp xuống lưu trữ ổn định. API POSIX nào phù hợp?
A. fstat trên descriptor của tệp vừa ghi.
B. fsync trên descriptor của tệp vừa ghi.
C. lseek trên descriptor của tệp vừa ghi.
D. fdopen trên descriptor của tệp vừa ghi.
Đáp án đúng: B

Câu 23: Sau fork, parent và child dùng các descriptor kế thừa từ cùng một fd đã open trước đó. Offset sẽ được quản lý thế nào?
A. Cùng chia sẻ offset từ một open file description.
B. Mỗi tiến trình luôn có offset độc lập từ fork.
C. Offset ở child luôn trở về đầu tệp sau fork.
D. Descriptor của parent bị đóng khi child dùng fd.
Đáp án đúng: A

Câu 24: Sau khi execve thành công, tiến trình có thay đổi PID của chính nó không?
A. Không, image mới thay thế code trong tiến trình cũ.
B. Có, kernel tạo PID mới cho tiến trình vừa chạy.
C. Có, PID mới luôn là PID con của tiến trình cũ.
D. Không, vì execve chỉ khởi tạo một thread mới.
Đáp án đúng: A

Câu 25: Tiến trình cha cần đợi child thoát và thu trạng thái để tránh zombie. Lời gọi nào phù hợp?
A. getpid để đợi hoặc thu trạng thái của child.
B. setsid để đợi hoặc thu trạng thái của child.
C. kill để đợi hoặc thu trạng thái của child.
D. waitpid để đợi hoặc thu trạng thái của child.
Đáp án đúng: D

Câu 26: Ứng dụng muốn tạo tiến trình bằng API POSIX mà không tự kết hợp fork với exec. API nào phù hợp?
A. pthread_create để tạo tiến trình con chạy chương trình.
B. execve để tạo thêm tiến trình con chạy chương trình.
C. posix_spawn để tạo tiến trình con chạy chương trình.
D. std::async để tạo tiến trình con chạy chương trình.
Đáp án đúng: C

Câu 27: TCP socket dùng SOCK_STREAM để gửi hai bản tin riêng qua hai lần send. Bên nhận phải giả định điều gì?
A. recv luôn trả một bản tin đúng với mỗi lần send.
B. recv luôn trả toàn bộ byte của cả hai lần send.
C. recv tự giải mã length prefix của từng bản tin.
D. recv đọc byte stream, không giữ biên của từng send.
Đáp án đúng: D

Câu 28: Khi recv trên TCP socket đang kết nối trả về 0 với buffer có độ dài dương, điều gì thường được chỉ ra?
A. Socket vừa được đặt vào chế độ nonblocking.
B. Peer đã đóng chiều gửi có trật tự.
C. Buffer nhận đang đầy và phải gọi lại ngay.
D. Peer đã trả một gói TCP payload độ dài 0.
Đáp án đúng: B

Câu 29: Một TCP send trả số dương nhỏ hơn kích thước buffer, chưa có lỗi. Cách xử lý nào phù hợp?
A. Gửi lại từ byte đầu tiên và bỏ qua offset.
B. Coi toàn bộ buffer đã truyền đủ sang peer.
C. Gửi tiếp phần byte còn lại từ offset mới.
D. Đóng socket vì send ngắn luôn là lỗi fatal.
Đáp án đúng: C

Câu 30: Máy chủ TCP muốn chấp nhận kết nối đến trên địa chỉ đã chọn. Thứ tự lời gọi nào đúng?
A. socket, accept, bind, rồi listen để nhận client.
B. socket, listen, accept, rồi bind để nhận client.
C. socket, bind, listen, rồi accept để nhận client.
D. socket, connect, accept, rồi bind để nhận client.
Đáp án đúng: C

Câu 31: Ứng dụng TCP cần hỗ trợ cả địa chỉ IPv4 và IPv6 từ hostname mà không tự viết parser DNS. API nào phù hợp?
A. inet_addr với một chuỗi IPv4 duy nhất.
B. Dùng getaddrinfo với AF_UNSPEC trong hints.
C. gethostbyname chỉ lấy một địa chỉ IPv4.
D. inet_ntoa để lấy danh sách địa chỉ DNS.
Đáp án đúng: B

Câu 32: Server POSIX cần đưa số port 16-bit từ thứ tự byte host sang network byte order khi bind. Hàm nào phù hợp?
A. ntohs để chuyển port từ network sang host.
B. htonl để chuyển giá trị 32-bit sang network.
C. htons để chuyển port từ host sang network.
D. ntohl để chuyển giá trị 32-bit sang host.
Đáp án đúng: C

Câu 33: Kết nối TCP không chặn trả EINPROGRESS ở connect; event loop báo socket có thể ghi. Cần kiểm tra thêm gì trước khi kết luận kết nối thành công?
A. Kiểm tra SO_ERROR qua lời gọi getsockopt.
B. Gọi recv và xem bất kỳ byte nào là thành công.
C. Đọc SO_RCVBUF để xác nhận peer đã chấp nhận.
D. Gọi listen trên socket để hoàn tất connect.
Đáp án đúng: A

Câu 34: Hai tiến trình trên cùng máy cần giao tiếp bằng socket cục bộ thay vì qua địa chỉ IP. Họ socket nào phù hợp?
A. AF_INET dùng địa chỉ IPv4 của interface máy.
B. AF_INET6 dùng địa chỉ IPv6 của interface máy.
C. AF_UNIX dùng địa chỉ trong namespace cục bộ.
D. AF_PACKET dùng khung liên kết của hệ thống.
Đáp án đúng: C

Câu 35: Parent tạo pipe rồi fork; child đọc pipe nhưng không bao giờ thấy EOF dù parent đã đóng đầu ghi. Nguyên nhân nào cần kiểm tra?
A. Mọi đầu đọc pipe đã đóng trước khi child đọc.
B. Vẫn còn một descriptor đầu ghi được mở.
C. Pipe tự khởi tạo lại khi parent gọi close.
D. Đầu đọc pipe luôn đợi dữ liệu ngay cả khi EOF.
Đáp án đúng: B

Câu 36: Hai tiến trình không có quan hệ cha con cần mở một kênh theo pathname được tạo trước đó. API POSIX nào phù hợp?
A. mkfifo tạo FIFO có tên trong filesystem.
B. pipe tạo FIFO có tên trong filesystem.
C. socketpair tạo FIFO có tên trong filesystem.
D. dup2 tạo FIFO có tên trong filesystem.
Đáp án đúng: A

Câu 37: Hai tiến trình có quan hệ fork muốn tạo cặp đầu cuối truyền dữ liệu hai chiều trên cùng máy. API POSIX nào phù hợp?
A. pipe với một descriptor chỉ dành cho đọc.
B. socketpair với AF_UNIX và kiểu SOCK_STREAM.
C. mkfifo với một descriptor chỉ dành cho ghi.
D. shm_open với một đường dẫn FIFO thông thường.
Đáp án đúng: B

Câu 38: Hai tiến trình cần chia sẻ vùng nhớ có tên và cùng nhìn thấy các thay đổi qua mmap. Cặp API POSIX nào phù hợp?
A. open kết hợp mmap với MAP_PRIVATE.
B. mkfifo kết hợp mmap với MAP_PRIVATE.
C. socketpair kết hợp mmap với MAP_PRIVATE.
D. shm_open kết hợp mmap với MAP_SHARED.
Đáp án đúng: D

Câu 39: Ứng dụng Linux cần một event loop giám sát nhiều socket bằng tập đăng ký sự kiện sẵn sàng có thể thay đổi. API nào đặc thù Linux?
A. poll với pollfd và lời gọi poll.
B. epoll_create1, epoll_ctl và epoll_wait.
C. select với fd_set và lời gọi select.
D. pselect với signal mask và fd_set.
Đáp án đúng: B

Câu 40: Worker Linux cần báo hiệu tới event loop qua bộ đếm gắn với file descriptor thay vì một pipe tự quản lý. API nào phù hợp?
A. timerfd_create khởi tạo descriptor hẹn giờ.
B. signalfd khởi tạo descriptor nhận tín hiệu.
C. eventfd khởi tạo descriptor có counter.
D. inotify_init1 khởi tạo descriptor theo dõi file.
Đáp án đúng: C

Câu 41: Ứng dụng Linux cần nhận thông báo khi tệp trong thư mục thay đổi thay vì liên tục gọi readdir. API nào phù hợp?
A. fstat đăng ký sự kiện thay đổi trên fd.
B. getdents64 đăng ký sự kiện thay đổi.
C. rename đăng ký sự kiện thay đổi đường dẫn.
D. Dùng inotify_add_watch theo dõi tệp.
Đáp án đúng: D

Câu 42: Công cụ POSIX cần theo dõi độ sẵn sàng I/O của vài descriptor, không dựa vào API chỉ có trên Linux. Cơ chế nào phù hợp?
A. epoll_wait với tập event của kernel.
B. inotify_add_watch với mask của file.
C. poll với pollfd và thời gian chờ.
D. eventfd với giá trị counter tăng dần.
Đáp án đúng: C

Câu 43: Một std::thread còn joinable khi object thread bị hủy tại cuối scope. Hành vi C++ chuẩn nào xảy ra?
A. Destructor tự gọi join cho thread đang chạy.
B. Destructor tự gọi detach cho thread đang chạy.
C. Destructor tự gửi tín hiệu hủy cho thread.
D. Gọi std::terminate nếu còn joinable.
Đáp án đúng: D

Câu 44: Một std::jthread C++20 còn joinable khi ra khỏi scope. Destructor xử lý thế nào?
A. Gọi detach rồi kết thúc ngay sau khi ra scope.
B. Yêu cầu stop rồi join thread trước khi kết thúc.
C. Gọi terminate mà không yêu cầu stop trước.
D. Gọi join mà không thực hiện yêu cầu stop.
Đáp án đúng: B

Câu 45: Dùng std::mutex để bảo vệ một vùng cập nhật; muốn mutex tự được nhả khi ném exception trong scope. Công cụ nào phù hợp?
A. std::atomic_flag chỉ giữ tên của mutex hiện có.
B. std::thread tự mở khóa mutex khi exception.
C. std::lock_guard giữ mutex đến hết scope.
D. std::condition_variable tự giữ khóa suốt scope.
Đáp án đúng: C

Câu 46: Thread dùng std::condition_variable để chờ queue không rỗng và có thể thức không do signal. Cách nào phù hợp?
A. Dùng một lần wait rồi bỏ qua trạng thái queue.
B. Dùng notify_one trước mỗi lần wait để bảo đảm.
C. Không cần mutex vì wake-up luôn đáng tin cậy.
D. wait theo predicate, kiểm lại khi giữ mutex.
Đáp án đúng: D

Câu 47: Nhiều thread chỉ tăng một bộ đếm độc lập, không có invariant liên quan trường khác. Cách nào tránh data race?
A. Dùng volatile int rồi tăng qua toán tử ++.
B. Dùng int thông thường và kiểm tra sau khi join.
C. Dùng atomic load rồi store giá trị cộng một.
D. Dùng std::atomic<int> với fetch_add khi tăng.
Đáp án đúng: D

Câu 48: Hai mutex cần được khóa cùng lúc trong hàm C++, tránh deadlock khi thread khác xin hai khóa theo thứ tự ngược. Công cụ nào phù hợp?
A. std::scoped_lock khóa nhiều mutex cùng lúc.
B. Hai std::lock_guard khóa riêng theo thứ tự đảo.
C. Hai unique_lock với std::defer_lock nhưng không lock.
D. Hai lần lock trực tiếp theo thứ tự thay đổi.
Đáp án đúng: A

Câu 49: Ứng dụng C++ có data race giữa các thread và muốn công cụ phát hiện khi chạy test. Sanitizer nào phù hợp?
A. ThreadSanitizer với cờ -fsanitize=thread.
B. AddressSanitizer với cờ -fsanitize=address.
C. UndefinedBehaviorSanitizer với -fsanitize=undefined.
D. LeakSanitizer với cờ -fsanitize=leak.
Đáp án đúng: A

Câu 50: Ứng dụng bị truy cập vùng heap sau khi delete; muốn công cụ báo use-after-free trong lúc kiểm thử. Sanitizer nào phù hợp?
A. ThreadSanitizer với cờ -fsanitize=thread.
B. AddressSanitizer với cờ -fsanitize=address.
C. UndefinedBehaviorSanitizer với -fsanitize=undefined.
D. Coverage instrumentation với --coverage.
Đáp án đúng: B

Câu 51: Cần debug C++ ở mức dòng nguồn và xem stack trace bằng GDB; tùy chọn biên dịch nào tạo debug information?
A. Dùng -g để sinh thông tin debug trong binary.
B. Dùng -s để xóa thông tin symbol trong binary.
C. Dùng -O3 để tối ưu mạnh và bỏ thông tin debug.
D. Dùng -DNDEBUG để tắt các assertion trong build.
Đáp án đúng: A

Câu 52: Ứng dụng C++ chạy Linux chậm CPU và cần lấy mẫu các hàm nóng trên thiết bị đích. Bộ công cụ nào phù hợp?
A. strace và strace -c để theo dõi lời gọi hệ thống.
B. perf record và perf report để lấy mẫu CPU.
C. ldd và readelf để kiểm tra dynamic libraries.
D. nm và objdump để liệt kê biểu tượng liên kết.
Đáp án đúng: B

