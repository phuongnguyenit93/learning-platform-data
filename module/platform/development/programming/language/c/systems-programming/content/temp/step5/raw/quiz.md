Câu 1: Hàm fopen và fclose để làm việc với luồng FILE được quy định trực tiếp bởi chuẩn nào?
A. Chỉ đặc tả POSIX và không thuộc ISO C.
B. Chỉ nhân Linux và không có chuẩn portable.
C. Chỉ thư viện GNU ngoài các chuẩn của C.
D. Thư viện chuẩn ISO C của ngôn ngữ C.
Đáp án đúng: D

Câu 2: Sau khi gọi open thành công trên Linux, chương trình nhận về loại tài nguyên gì?
A. Một con trỏ FILE của thư viện stdio.
B. Một số nguyên process identifier mới.
C. Một con trỏ tới nội dung tệp trong RAM.
D. Một số nguyên file descriptor không âm.
Đáp án đúng: D

Câu 3: Hai descriptor được tạo bằng dup từ cùng descriptor ban đầu có quan hệ gì về vị trí đọc?
A. Mỗi descriptor có bộ đếm offset độc lập.
B. Chúng chỉ chia sẻ offset cho lần đọc đầu.
C. Cùng chia sẻ offset của tệp đang mở.
D. Chúng luôn giữ offset bằng không sau dup.
Đáp án đúng: C

Câu 4: Mở cùng một tệp hai lần bằng open độc lập sẽ có trạng thái offset thế nào?
A. Mỗi lượt open tạo open file description riêng.
B. Hai lần open mặc định chia sẻ một offset chung.
C. Offset của lần open sau lấy từ lần open trước.
D. Offset chỉ được lưu trong inode của tệp.
Đáp án đúng: A

Câu 5: Ứng dụng cần descriptor tự đóng sau khi exec thành công nhưng vẫn có trong tiến trình con ngay sau fork. Cờ nào phù hợp?
A. O_NONBLOCK khi tạo file descriptor mới.
B. O_APPEND khi tạo file descriptor mới.
C. O_CLOEXEC khi tạo file descriptor mới.
D. O_SYNC khi tạo file descriptor mới.
Đáp án đúng: C

Câu 6: Hai tiến trình cùng tạo tên tệp mới và phải bảo đảm chỉ một tiến trình thành công nếu tên chưa tồn tại. Cờ nào phù hợp?
A. O_CREAT kết hợp với cờ O_APPEND.
B. O_RDONLY kết hợp với cờ O_SYNC.
C. O_TRUNC kết hợp với cờ O_NONBLOCK.
D. O_CREAT kết hợp với cờ O_EXCL.
Đáp án đúng: D

Câu 7: Một tiến trình ghi thêm nhật ký bằng nhiều lời gọi write, cần mỗi lần ghi bắt đầu từ cuối tệp dù offset đã thay đổi. Cờ nào phù hợp?
A. O_NONBLOCK khi mở descriptor để ghi.
B. O_CLOEXEC khi mở descriptor để ghi.
C. O_DIRECTORY khi mở descriptor để ghi.
D. O_APPEND khi mở descriptor để ghi.
Đáp án đúng: D

Câu 8: Mở thành công tệp thường đã tồn tại với O_WRONLY và O_TRUNC có hệ quả nào ngay sau khi mở?
A. Vị trí đọc đổi nhưng dữ liệu tệp giữ nguyên.
B. Nội dung tệp được cắt về độ dài bằng không.
C. Tệp chỉ bị xóa sau lần close cuối cùng.
D. Quyền truy cập của tệp bị đặt lại mặc định.
Đáp án đúng: B

Câu 9: read trên descriptor của tệp thường trả về 0 khi đã đọc hết dữ liệu. Giá trị này biểu thị điều gì?
A. Đã xảy ra một lỗi và errno chứa nguyên nhân.
B. Descriptor bị đóng nên hệ thống không trả dữ liệu.
C. Yêu cầu đọc bị gián đoạn bởi một tín hiệu.
D. Đã đến cuối tệp ở vị trí đọc hiện hành.
Đáp án đúng: D

Câu 10: write trả về số dương nhỏ hơn số byte cần ghi khi xử lý tệp. Chương trình cần làm gì?
A. Ghi lại toàn bộ buffer từ đầu mà bỏ qua kết quả.
B. Cho rằng mọi byte đã được ghi đủ rồi đóng tệp.
C. Gọi lseek về đầu tệp trước mỗi lần ghi tiếp.
D. Ghi tiếp phần còn thiếu sau số byte đã ghi.
Đáp án đúng: D

Câu 11: read trả về -1 và errno là EINTR trước khi nhận được byte nào. Cách xử lý thông thường nào phù hợp?
A. Coi như cuối tệp và không đọc thêm dữ liệu.
B. Cộng toàn bộ số byte đã yêu cầu vào offset.
C. Cân nhắc gọi đọc lại với trạng thái vẫn hợp lệ.
D. Đóng mọi descriptor của tiến trình ngay lập tức.
Đáp án đúng: C

Câu 12: Gọi lseek trên đầu đọc của một pipe thông thường thất bại với errno nào?
A. ESPIPE vì pipe không có vị trí seek.
B. EBADF vì mọi đầu đọc pipe đều không hợp lệ.
C. EEXIST vì descriptor đã được tạo từ trước.
D. ENOTDIR vì pipe không phải một thư mục.
Đáp án đúng: A

Câu 13: Nhiều thread dùng chung descriptor nhưng mỗi thread phải đọc tại offset chỉ định mà không đổi offset chung. API nào phù hợp?
A. read với một biến offset trong ứng dụng.
B. lseek rồi read mà không có khóa đồng bộ.
C. pread với tham số offset tường minh.
D. fgets từ cùng một FILE dùng chung.
Đáp án đúng: C

Câu 14: Dùng fdopen tạo FILE từ descriptor đã mở và sau đó gọi fclose trên FILE thành công. Điều gì xảy ra với descriptor đó?
A. Descriptor vẫn mở và cần close thêm lần nữa.
B. Descriptor tự động được nhân đôi bởi fdopen.
C. Descriptor liên kết cũng được đóng bởi fclose.
D. Descriptor chỉ đóng sau khi tiến trình kết thúc.
Đáp án đúng: C

Câu 15: Có một FILE đang mở và cần lấy descriptor nền để truyền cho API POSIX. Hàm nào phù hợp?
A. fdopen trả descriptor liên kết với FILE.
B. fileno trả descriptor liên kết với FILE.
C. fseek trả descriptor liên kết với FILE.
D. freopen trả descriptor liên kết với FILE.
Đáp án đúng: B

Câu 16: Ứng dụng đã fflush thành công trên FILE nhưng cần yêu cầu đồng bộ nội dung xuống thiết bị lưu trữ. API nào phù hợp?
A. fsync trên descriptor của tệp liên quan.
B. fseek trên FILE tới vị trí cuối tệp.
C. fileno trên FILE để lấy lại descriptor.
D. rewind trên FILE trước khi tiếp tục ghi.
Đáp án đúng: A

Câu 17: Một tệp được mở rồi đổi tên trong lúc descriptor vẫn còn hiệu lực; chương trình muốn lấy metadata của đúng đối tượng đang mở. API nào phù hợp?
A. stat dựa trên đường dẫn tên tệp cũ.
B. lstat dựa trên đường dẫn tên tệp mới.
C. access dựa trên đường dẫn tên tệp cũ.
D. fstat dựa trên descriptor đã được mở.
Đáp án đúng: D

Câu 18: Chương trình muốn đọc metadata của chính symbolic link mà không theo tới tệp đích. API POSIX nào phù hợp?
A. lstat trên đường dẫn của symbolic link.
B. stat trên đường dẫn của symbolic link.
C. fstat trên descriptor của tệp đích.
D. realpath để mở tệp đích của liên kết.
Đáp án đúng: A

Câu 19: readlink đọc đích symbolic link vào một buffer và trả về độ dài. Điều gì cần lưu ý?
A. Dữ liệu luôn được thêm ký tự NUL kết thúc.
B. Buffer không được tự thêm dấu NUL kết thúc.
C. Dữ liệu luôn là đường dẫn tuyệt đối hợp lệ.
D. Dữ liệu tự giải phóng buffer trước khi trả về.
Đáp án đúng: B

Câu 20: Công cụ ghi bản thay thế vào tệp tạm cùng filesystem rồi cần thay tên tệp đích theo một thao tác nguyên tử. API nào phù hợp?
A. link để tạo thêm một tên cho tệp nguồn.
B. unlink rồi open để tạo lại đường dẫn đích.
C. lseek để đặt lại offset cho tệp tạm.
D. rename để thay thế entry đường dẫn đích.
Đáp án đúng: D

Câu 21: Ứng dụng gọi open tạo tệp với mode 0666 nhưng tệp thực tế không có đủ tất cả bit quyền yêu cầu. Cơ chế nào ảnh hưởng?
A. chdir của tiến trình thêm quyền vào inode.
B. umask của tiến trình loại bớt các bit quyền.
C. getpid của tiến trình giới hạn quyền tệp.
D. waitpid của tiến trình thay đổi mode tệp.
Đáp án đúng: B

Câu 22: Chương trình cần duyệt danh sách entry trong thư mục trên hệ POSIX, không dùng API riêng của Linux. Cặp hàm nào phù hợp?
A. fopen và fread luôn trả cấu trúc dirent.
B. mkdir và rmdir liệt kê các entry thư mục.
C. opendir và readdir để duyệt thư mục.
D. stat và fstat trả lần lượt mọi tên tệp.
Đáp án đúng: C

Câu 23: Đầu đọc pipe được đặt O_NONBLOCK, pipe chưa có dữ liệu nhưng vẫn còn một đầu ghi mở. read thường phản hồi thế nào?
A. Trả 0 báo EOF dù đầu ghi vẫn đang mở.
B. Trả 1 và tạo byte rỗng do hệ thống cấp.
C. Tự chờ vô hạn vì O_NONBLOCK không áp dụng.
D. Trả -1 với EAGAIN hoặc EWOULDBLOCK.
Đáp án đúng: D

Câu 24: Cần bật O_NONBLOCK trên descriptor hiện có mà không làm mất các file status flags khác. Cách nào phù hợp?
A. Gọi F_SETFD và thay tất cả status flags.
B. Đọc F_GETFL rồi thêm cờ và dùng F_SETFL.
C. Gọi dup2 để nhân bản và tự bật nonblocking.
D. Gọi fstat rồi ghi lại mọi mode bit của tệp.
Đáp án đúng: B

Câu 25: Sau fork thành công, giá trị trả về của fork được phân biệt giữa cha và con như thế nào?
A. Bằng 0 ở con và PID dương ở tiến trình cha.
B. Bằng 0 ở cha và PID dương ở tiến trình con.
C. Bằng -1 ở con và PID dương ở tiến trình cha.
D. Bằng cùng PID dương ở cả hai tiến trình.
Đáp án đúng: A

Câu 26: Sau fork, cha và con dùng cùng descriptor đã mở trước fork. Điều nào đúng về file offset của descriptor này?
A. Mỗi tiến trình luôn nhận một offset độc lập.
B. Offset bị đặt về không trong tiến trình con.
C. Descriptor ở tiến trình cha tự đóng khi fork.
D. Cha và con cùng chia sẻ offset của tệp đã mở.
Đáp án đúng: D

Câu 27: Một tiến trình gọi execve thành công để chạy chương trình khác. Điều gì xảy ra với tiến trình gọi?
A. Tiến trình mới được sinh thêm với PID mới.
B. Tiến trình cha luôn kết thúc ngay sau execve.
C. Chương trình đổi image nhưng vẫn giữ PID hiện tại.
D. Mọi descriptor luôn bị đóng kể cả không CLOEXEC.
Đáp án đúng: C

Câu 28: Tiến trình cha cần đợi một child đã kết thúc và thu thập trạng thái thoát. API nào phù hợp?
A. getpid để thu hồi trạng thái của tiến trình con.
B. setsid để thu hồi trạng thái của tiến trình con.
C. waitpid để chờ và thu trạng thái child.
D. kill để thu hồi trạng thái của tiến trình con.
Đáp án đúng: C

Câu 29: Một child đã thoát nhưng parent chưa gọi wait hoặc waitpid để thu trạng thái. Tình trạng nào thường xuất hiện?
A. Một zombie còn chờ được tiến trình cha thu.
B. Tiến trình orphan luôn tiếp tục chạy mã cũ.
C. Một thread detached trong tiến trình cha mới.
D. Một pipe không còn bất kỳ đầu đọc nào mở.
Đáp án đúng: A

Câu 30: Trong child sau fork của chương trình nhiều thread, exec thất bại và không muốn chạy handler atexit hay flush stdio từ parent. Hàm nào phù hợp?
A. exit để kết thúc qua handler stdio chung.
B. return từ hàm main của tiến trình cha.
C. pthread_exit để đóng toàn bộ tiến trình.
D. _exit để kết thúc trực tiếp tiến trình con.
Đáp án đúng: D

Câu 31: Ứng dụng cần tạo một tiến trình mới dùng giao diện chuẩn POSIX theo cơ chế spawn thay vì tự ghép fork và exec. API nào phù hợp?
A. pthread_create để tạo tiến trình con mới.
B. execve để tạo tiến trình con mới.
C. posix_spawn để tạo tiến trình con mới.
D. dlopen để tạo tiến trình con mới.
Đáp án đúng: C

Câu 32: pipe thành công tạo tài nguyên nào cho giao tiếp trong một chiều giữa các tiến trình liên quan?
A. Một descriptor có cả đọc và ghi qua socket.
B. Hai descriptor gồm đầu đọc và đầu ghi.
C. Một tệp thường với tên nằm trong thư mục.
D. Hai process ID của các tiến trình tham gia.
Đáp án đúng: B

Câu 33: Đầu đọc pipe đã tiêu thụ hết dữ liệu và không còn descriptor đầu ghi nào mở ở bất cứ tiến trình nào. read trả gì?
A. Trả -1 với EAGAIN dù không có đầu ghi.
B. Chờ vô hạn cho tới khi có tiến trình mới.
C. Trả 0, báo rằng pipe đã đến EOF.
D. Trả -1 với EEXIST do pipe hết bộ đệm.
Đáp án đúng: C

Câu 34: Chương trình đã bỏ qua tín hiệu SIGPIPE và write vào pipe không còn reader. Kết quả nào thường đúng?
A. write trả 0 và không báo lỗi.
B. write tự tạo đầu đọc pipe mới.
C. write thất bại với errno EPIPE.
D. write trả số byte yêu cầu như thành công.
Đáp án đúng: C

Câu 35: Shell tự viết dùng pipe và muốn lệnh con ghi stdout vào đầu ghi pipe trước khi exec. Cách nào phù hợp?
A. dup2 đầu đọc pipe sang STDIN_FILENO.
B. dup2 đầu ghi pipe sang STDOUT_FILENO.
C. lseek đầu ghi pipe về offset bằng 0.
D. fstat đầu đọc pipe rồi exec không chuyển.
Đáp án đúng: B

Câu 36: Hai tiến trình không có quan hệ cha con cần mở cùng tên kênh giao tiếp được tạo trên filesystem. API nào tạo FIFO POSIX?
A. pipe tạo một named pipe ở đường dẫn.
B. mkfifo tạo một named pipe ở đường dẫn.
C. socketpair tạo một named pipe ở đường dẫn.
D. dup tạo một named pipe ở đường dẫn.
Đáp án đúng: B

Câu 37: Công cụ cần theo dõi nhiều descriptor để biết cái nào sẵn sàng đọc mà không tạo thread cho mỗi descriptor. API nào thuộc POSIX?
A. poll theo dõi tập descriptor và sự kiện.
B. epoll_wait theo dõi tập descriptor POSIX.
C. inotify_add_watch theo dõi mọi descriptor.
D. eventfd tạo luồng theo dõi descriptor.
Đáp án đúng: A

Câu 38: Ứng dụng Linux dùng mô hình theo dõi sẵn sàng I/O với tập descriptor lớn và một instance đăng ký sự kiện. Cơ chế nào riêng Linux?
A. epoll với epoll_ctl và epoll_wait.
B. poll với pollfd và lời gọi poll.
C. select với fd_set và lời gọi select.
D. stdio với FILE và lời gọi fread.
Đáp án đúng: A

Câu 39: Công cụ Linux cần nhận thông báo khi tệp trong thư mục được tạo, sửa hoặc xóa mà không tự quét định kỳ. API nào phù hợp?
A. fstat với descriptor của từng entry.
B. readdir để chờ các entry tự phát sự kiện.
C. inotify kết hợp inotify_add_watch.
D. getcwd để phát hiện thay đổi nội dung.
Đáp án đúng: C

Câu 40: Hai thread hoặc tiến trình Linux cần báo hiệu qua bộ đếm gắn với một file descriptor cho event loop. API nào phù hợp?
A. eventfd tạo descriptor gắn với bộ đếm.
B. signalfd tạo descriptor gắn với bộ đếm.
C. timerfd tạo descriptor gắn với bộ đếm.
D. memfd_create tạo descriptor gắn bộ đếm.
Đáp án đúng: A

Câu 41: Chương trình C trên Linux cần khởi tạo luồng theo API chuẩn POSIX thay vì API luồng ISO C11. Hàm nào phù hợp?
A. pthread_create trong thư viện pthread.
B. thrd_create với đối số thuộc threads.h.
C. fork với đối số thuộc unistd.h.
D. clone với đối số riêng nhân Linux.
Đáp án đúng: A

Câu 42: Một thread joinable đã kết thúc và thread khác cần lấy giá trị trả về đồng thời thu hồi tài nguyên join. API nào phù hợp?
A. pthread_detach đợi và thu kết quả thread.
B. pthread_cancel đợi và thu kết quả thread.
C. pthread_join đợi và thu kết quả thread.
D. pthread_self đợi và thu kết quả thread.
Đáp án đúng: C

Câu 43: Thread không cần được join và muốn tài nguyên của nó tự thu hồi khi kết thúc. Thao tác nào phù hợp?
A. pthread_join trên thread còn joinable.
B. pthread_detach để tách thread joinable.
C. pthread_kill trên thread còn joinable.
D. pthread_equal trên thread còn joinable.
Đáp án đúng: B

Câu 44: Nhiều thread cùng cập nhật bộ đếm trong bộ nhớ gây mất lần tăng do thao tác đọc-sửa-ghi đồng thời. Công cụ POSIX nào phù hợp?
A. pthread_cond_signal bảo vệ đoạn cập nhật.
B. pthread_mutex_lock bảo vệ đoạn cập nhật.
C. pthread_self bảo vệ đoạn cập nhật.
D. pthread_detach bảo vệ đoạn cập nhật.
Đáp án đúng: B

Câu 45: Một thread đang chờ điều kiện với pthread_cond_wait và giữ mutex trước lời gọi. Điều gì xảy ra trong lúc chờ?
A. Nhả mutex nguyên tử và khóa lại khi thức.
B. Mutex được giữ liên tục cho tới khi thức.
C. Mutex được hủy vĩnh viễn khi thread chờ.
D. Mutex tự chuyển thành semaphore dùng chung.
Đáp án đúng: A

Câu 46: Thread bị đánh thức khỏi pthread_cond_wait dù điều kiện nghiệp vụ chưa thỏa. Cách nào xử lý đúng?
A. Giả định mọi lần thức đều có điều kiện đúng.
B. Dùng vòng while kiểm tra lại predicate.
C. Chỉ gọi signal thêm lần nữa ngoài mutex.
D. Tắt cơ chế lock của mutex sau lần thức.
Đáp án đúng: B

Câu 47: Một hàm khởi tạo tài nguyên dùng chung phải chỉ được chạy một lần dù nhiều thread gọi đồng thời. API POSIX nào phù hợp?
A. pthread_self phối hợp cờ once_control.
B. pthread_once phối hợp cờ once_control.
C. pthread_join phối hợp cờ once_control.
D. pthread_cancel phối hợp cờ once_control.
Đáp án đúng: B

Câu 48: Một lời gọi open trả -1; chương trình cần ghi nguyên nhân lỗi chính xác. Cách sử dụng errno nào phù hợp?
A. Đọc errno trước open rồi coi đó là lỗi mới.
B. Chỉ kiểm tra errno khi open đã thành công.
C. Dùng errno như mã PID của tiến trình lỗi.
D. Đọc errno ngay sau lỗi trước khi gọi hàm khác.
Đáp án đúng: D

Câu 49: Hai tiến trình ánh xạ cùng vùng tệp bằng mmap với MAP_SHARED và cùng quyền ghi. Đặc điểm nào phù hợp?
A. Mỗi ánh xạ tự tạo một bản copy riêng khi ghi.
B. Chỉ process tạo tệp mới đọc được ánh xạ.
C. MAP_SHARED luôn biến tệp thành pipe ẩn.
D. Thay đổi có thể thấy qua các ánh xạ dùng chung.
Đáp án đúng: D

Câu 50: Ứng dụng POSIX muốn cài handler tín hiệu với cách kiểm soát mask và flags cụ thể hơn signal của ISO C. API nào phù hợp?
A. sigaction cấu hình handler và signal mask.
B. pthread_join cấu hình handler và signal mask.
C. waitpid cấu hình handler và signal mask.
D. posix_spawn cấu hình handler và mask.
Đáp án đúng: A

Câu 51: Công cụ kiểm tra quyền hoặc tồn tại qua access rồi mới open cùng pathname, nhưng attacker có thể đổi file giữa hai lời gọi. Rủi ro nào cần nhận diện?
A. Race TOCTOU giữa kiểm tra và sử dụng path.
B. Deadlock giữa hai mutex của cùng một thread.
C. Data race trên biến đếm của chương trình.
D. Lỗi aliasing khi ép kiểu con trỏ C.
Đáp án đúng: A

Câu 52: Đã mở một tệp thường có quyền ghi và cần thay chiều dài thành 0 theo descriptor đang giữ. API POSIX nào phù hợp?
A. fsync với descriptor và chiều dài mới.
B. ftruncate(fd, 0) để cắt ngắn tệp.
C. fstat với descriptor và chiều dài mới.
D. fdopen với descriptor và chiều dài mới.
Đáp án đúng: B

