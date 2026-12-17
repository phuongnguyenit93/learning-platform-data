Một nhóm phát triển công cụ C đọc cấu hình bằng fopen trên Linux, nhưng phải chạy được trên một hệ thống không có POSIX; nhóm cần phân biệt phần thao tác FILE của ISO C với các lệnh truy cập file descriptor không thể mang theo nguyên dạng.
Một chương trình di chuyển dữ liệu dùng fread để đọc file nhị phân rồi mặc định mỗi lần gọi đều lấy đủ số phần tử yêu cầu, khiến tệp bị cắt ngắn được coi là hợp lệ; nhóm cần xác định cách kiểm tra số phần tử và trạng thái EOF hoặc lỗi của thư viện C.
Một công cụ xuất báo cáo ghi qua fwrite nhưng sau khi tiến trình chết dữ liệu cuối chưa xuất hiện trong tệp, dù lệnh ghi trước đó báo thành công; nhóm cần làm rõ bộ đệm stdio, fflush và sự khác biệt với độ bền dữ liệu trên đĩa.
Một ứng dụng Linux cần chuyển từ FILE* sang descriptor để dùng poll, nhưng một số nhánh vẫn gọi fclose và close trên cùng tài nguyên; nhóm cần truy nguyên quan hệ fileno, fdopen và quyền sở hữu descriptor.
Một công cụ nhập số từ file văn bản dùng fscanf với định dạng số cố định nhưng hành vi thay đổi khi locale dùng dấu phẩy thập phân; nhóm cần xác định quy tắc parsing, kiểm tra kết quả và phần nào do thư viện ISO C cung cấp.
Một ứng dụng C dùng fseek và ftell để xử lý tệp lớn trên máy 32 bit nhưng vị trí vượt giới hạn kiểu long, trong khi lseek trên Linux vẫn hỗ trợ offset lớn; nhóm cần xác định giới hạn kiểu và lựa chọn API phù hợp.
Một tiện ích xử lý log dùng errno để phân loại thất bại của read, rồi nhận thấy errno giữ giá trị cũ sau một lời gọi thành công; nhóm cần làm rõ khi nào được đọc errno và cách tạo thông điệp lỗi không sai ngữ cảnh.
Một dự án dùng getline để đọc dòng không biết trước độ dài, nhưng khi mang code sang trình biên dịch chỉ cung cấp ISO C thì hàm không được khai báo; nhóm cần xác định hợp đồng POSIX và phương án thay thế portable.
Một chương trình sử dụng getopt để xử lý các tùy chọn dòng lệnh, nhưng bản build cho môi trường không cung cấp POSIX thiếu khai báo; nhóm cần phân biệt thư viện tiêu chuẩn C, POSIX và lớp tương thích cần thiết.
Một thư viện C hỗ trợ Linux và một hệ nhúng chỉ có ISO C đã trực tiếp gọi pthread_create trong API công khai, khiến mọi người dùng phải liên kết pthread; nhóm cần thiết kế cách tách tính năng POSIX khỏi giao diện portable.
Một công cụ sao chép tệp dùng open để đọc nguồn nhưng để nguyên chế độ truy cập mặc định khiến tệp đích không tạo được; nhóm cần xác định cách chọn cờ O_RDONLY, O_WRONLY, O_CREAT và mode của open trên POSIX.
Một ứng dụng xử lý giao dịch dùng open với O_CREAT nhưng quên tính đến umask của tiến trình, dẫn đến quyền tệp tạo ra khác cấu hình dự kiến; nhóm cần điều tra tương tác giữa mode, umask và chính sách phân quyền.
Một chương trình lưu khóa bí mật tạo tệp bằng chế độ công khai rồi mới chmod để hạn chế quyền, khiến tiến trình khác có thể mở trong khoảng ngắn; nhóm cần thiết kế cách tạo tệp an toàn ngay từ thời điểm đầu.
Một tiện ích log hai tiến trình cùng ghi với O_APPEND nhưng mỗi bản ghi bị chia thành nhiều lần write, dẫn đến nội dung xen kẽ; nhóm cần phân tích tính nguyên tử của offset append và ranh giới một lần ghi.
Một trình đóng gói xử lý read trên descriptor rồi giả định nhận đủ số byte được yêu cầu, khiến file lớn bị thiếu dữ liệu khi gặp lời gọi trả về ngắn; nhóm cần thiết kế vòng lặp đọc và tiêu chí kết thúc.
Một chương trình gửi dữ liệu xuống pipe dùng write nhưng chỉ một phần buffer được chấp nhận, rồi lập tức tăng con trỏ bằng toàn bộ kích thước; nhóm cần xử lý partial write mà không làm mất dữ liệu.
Một công cụ đọc file bị gián đoạn bởi tín hiệu và read trả lỗi EINTR, nhưng chương trình coi đó là lỗi vĩnh viễn; nhóm cần xác định khi nào retry và khi nào dừng vì người dùng đã yêu cầu hủy.
Một dịch vụ sử dụng descriptor nonblocking nhưng read thỉnh thoảng trả EAGAIN hoặc EWOULDBLOCK, khiến log ghi lỗi liên tục; nhóm cần phân biệt chưa có dữ liệu với lỗi thật và thiết kế chờ readiness.
Một ứng dụng Linux mở đồng thời hàng nghìn tệp và nhận EMFILE, dù ổ đĩa còn nhiều dung lượng; nhóm cần kiểm tra giới hạn descriptor, rò rỉ close và cơ chế backpressure.
Một chương trình mở tệp nguồn rồi gọi dup để truyền cho bộ đọc thứ hai, nhưng lseek ở bộ đọc này khiến vị trí đọc của bộ thứ nhất cũng đổi; nhóm cần phân biệt descriptor với open file description được chia sẻ.
Một công cụ thay thế stderr của tiến trình con bằng file log, nhưng thứ tự close và dup2 khiến thông báo lỗi vẫn đi ra terminal; nhóm cần xác định quy tắc chuyển hướng descriptor và xử lý lỗi trước exec.
Một phần mềm xuất kết quả gọi printf và write trên cùng stdout bị redirect, khiến dòng log đảo thứ tự dù mã gọi đúng thứ tự; nhóm cần giải thích bộ đệm stdio và I/O descriptor khi trộn hai tầng API.
Một công cụ xử lý dữ liệu dùng lseek để kiểm tra kích thước file, nhưng đầu vào có thể là pipe khiến thao tác thất bại với ESPIPE; nhóm cần thiết kế xử lý khác nhau cho tệp seekable và luồng không seekable.
Một ứng dụng xây chỉ mục đọc file có các lỗ sparse, nhưng tính dung lượng sử dụng bằng st_size và dự báo đầy đĩa sai; nhóm cần đối chiếu kích thước logic với block thực sự được cấp phát.
Một chương trình lưu ảnh sau khi ghi gọi fsync trên file nhưng không kiểm tra lỗi trả về, dẫn đến báo thành công khi dữ liệu chưa đảm bảo bền; nhóm cần thiết kế kiểm tra lỗi writeback và thông báo phù hợp.
Một hệ thống ghi cấu hình dùng file tạm rồi rename để thay file hiện có, nhưng sau mất điện đôi lúc thiếu tên file mới; nhóm cần xác định thứ tự fsync của file và thư mục chứa cùng giới hạn bảo đảm của hệ tệp.
Một tiến trình cập nhật báo cáo dùng rename để thay nội dung mà độc giả đang mở descriptor cũ, khiến người dùng vẫn đọc phiên bản trước; nhóm cần phân tích danh tính inode và thời điểm mở file để đặt kỳ vọng nhất quán.
Một công cụ ghi file dữ liệu muốn giữ file cũ khi lỗi giữa chừng nhưng đang ghi trực tiếp bằng O_TRUNC, làm mất nội dung hợp lệ; nhóm cần thiết kế tạo file tạm, kiểm tra ghi đủ và đổi tên an toàn.
Một tiện ích dọn file dùng stat trước khi mở rồi mới kiểm tra quyền, nhưng kẻ khác thay symlink giữa hai bước để chuyển hướng thao tác; nhóm cần phân tích lỗ hổng TOCTOU và ranh giới thao tác dựa trên descriptor.
Một chương trình quét thư mục dùng readdir rồi xóa các tên vừa đọc mà không kiểm tra khả năng thư mục đổi đồng thời; nhóm cần thiết kế xử lý lỗi và tránh dựa vào snapshot không được bảo đảm.
Một trình duyệt tệp dùng stat để kiểm tra link mềm nhưng lại nhận thông tin của file đích thay vì chính symlink; nhóm cần phân biệt stat, lstat và hành vi theo link khi thu thập metadata.
Một công cụ sao lưu cần xử lý tệp có tên chứa dấu xuống dòng và byte không hợp lệ theo UTF-8, nhưng danh sách file được parse theo dòng; nhóm cần xác định biểu diễn an toàn của tên tệp trên Linux.
Một chương trình lọc tệp gọi path traversal trên đường dẫn do người dùng nhập và vô tình mở file ngoài thư mục được phép; nhóm cần thiết kế kiểm tra đường dẫn với openat và hạn chế rủi ro symlink.
Một dịch vụ đa người dùng mở file trong thư mục chia sẻ bằng path tương đối sau khi tiến trình khác thay working directory, khiến tệp sai được ghi; nhóm cần chuyển sang thao tác theo directory descriptor.
Một chương trình tạo file tạm bằng cách tự ghép PID và tên dự đoán được, rồi file bị chiếm trước khi mở; nhóm cần đánh giá mkstemp và quyền sở hữu file tạm.
Một dịch vụ tải file dùng O_EXCL cùng O_CREAT để tránh ghi đè, nhưng tiếp tục sử dụng code cũ kiểm tra sự tồn tại trước khi open; nhóm cần xác định chiến lược tạo nguyên tử và xử lý EEXIST.
Một ứng dụng nhiều luồng cùng ghi vào một descriptor mà không có ranh giới bản ghi, khiến nội dung báo cáo trộn; nhóm cần đánh giá cấp đồng bộ phù hợp và ảnh hưởng của việc chia sẻ open file description.
Một công cụ tổng hợp log đọc một tệp trong khi tiến trình khác truncate và ghi lại tệp đó, khiến offset cũ nằm ngoài phần dữ liệu mới; nhóm cần xác định cách phát hiện rotation và tái mở nguồn dữ liệu.
Một chương trình phân loại tệp dùng d_type từ readdir để tránh gọi stat, nhưng trên một số hệ tệp giá trị DT_UNKNOWN khiến mọi file bị bỏ qua; nhóm cần thiết kế fallback metadata đúng và tránh giả định hệ tệp.
Một công cụ chạy dưới user không có quyền đọc thư mục nhận EACCES khi mở file, nhưng log chỉ ghi 'không tồn tại'; nhóm cần phân loại errno, quyền traverse thư mục và cách trình bày lỗi chính xác.
Một ứng dụng Linux giám sát file cấu hình bằng inotify, nhưng thư mục bị đổi tên khiến watch không còn theo dõi vị trí mong muốn; nhóm cần thiết kế phục hồi watch và phân biệt API Linux-only với POSIX.
Một bộ đồng bộ sử dụng inotify để ghi nhận thay đổi, nhưng khi hàng đợi overflow một số sự kiện bị bỏ qua; nhóm cần xác định cơ chế quét đối chiếu toàn bộ và giới hạn dùng sự kiện như nguồn sự thật.
Một chương trình kiểm kê cần tìm file mới bằng cách đọc /proc và dữ liệu inode, nhưng bản chạy trên hệ Unix khác không có /proc tương đương; nhóm cần nêu ranh giới cơ chế riêng Linux và fallback portable.
Một tiện ích xử lý tệp lớn dùng mmap để đọc ngẫu nhiên, nhưng file bị tiến trình khác rút ngắn khiến truy cập vùng ánh xạ gây SIGBUS; nhóm cần đánh giá đồng bộ thay đổi file và xử lý lỗi memory mapping.
Một công cụ parse file nhị phân dùng mmap với độ lệch không căn theo page size và nhận EINVAL, khiến bản chạy chỉ lỗi với một số offset; nhóm cần xác định yêu cầu căn chỉnh và chuyển đổi địa chỉ ánh xạ.
Một chương trình cập nhật file mmap chia sẻ rồi thoát ngay mà không xét msync và fsync, khiến cam kết độ bền dữ liệu không rõ; nhóm cần xác định yêu cầu đồng bộ bộ nhớ, page cache và lưu trữ.
Một tiện ích copy tệp dùng sendfile như giải pháp bắt buộc, nhưng khi biên dịch trên một Unix POSIX khác không có chữ ký hàm tương tự; nhóm cần đánh giá fallback read/write và phạm vi Linux-specific.
Một ứng dụng dùng copy_file_range để chuyển tệp nhanh nhưng gặp EXDEV hoặc giới hạn hệ tệp, khiến copy dừng mà không báo trạng thái chính xác; nhóm cần thiết kế xử lý partial copy và phương án fallback.
Một chương trình dùng io_uring cho hàng nghìn I/O đồng thời, nhưng khi triển khai trên kernel cũ xuất hiện lỗi do tính năng không được hỗ trợ; nhóm cần xác định phát hiện capability và đường fallback POSIX.
Một công cụ nhập dữ liệu đa nền tảng muốn dùng O_TMPFILE để tạo file vô danh trên Linux, nhưng hệ tệp đích từ chối cờ; nhóm cần đánh giá giới hạn kernel, hệ tệp và kế hoạch dùng file tạm truyền thống.
Một ứng dụng cần kiểm tra metadata tệp rất nhiều lần và cân nhắc statx, nhưng thư viện được dùng trên môi trường POSIX chung; nhóm cần xác định phần tiện ích riêng của Linux và cách giữ API portable.
Một tiến trình đọc file trong thư mục không tin cậy cần chống theo symlink qua nhiều cấp, nhưng open với O_NOFOLLOW ở đoạn cuối chưa bao phủ toàn đường dẫn; nhóm cần đánh giá openat2 của Linux và giới hạn sử dụng.
Một tiện ích muốn thay file chỉ khi file đích chưa tồn tại, nhưng rename truyền thống có thể ghi đè; nhóm cần cân nhắc renameat2 với cờ riêng Linux và phương án xử lý khi kernel không hỗ trợ.
Một ứng dụng dọn tài nguyên dùng link và unlink để thay đổi tên nhưng vẫn tin số lượng link là chỉ báo duy nhất file đang được mở; nhóm cần phân tích vòng đời inode khi descriptor vẫn tồn tại.
Một hệ thống bảo mật kiểm tra ownership của file bằng đường dẫn trước khi truy cập, nhưng symlink bị đổi sau khi kiểm tra; nhóm cần thiết kế kiểm tra qua fstat trên descriptor đã mở và ranh giới tin cậy.
Một công cụ đọc file cấu hình qua thư viện stdio và xử lý tín hiệu reload, nhưng signal handler gọi printf và malloc khiến chương trình treo ngẫu nhiên; nhóm cần xác định giới hạn async-signal-safe của POSIX.
Một chương trình thu thập dữ liệu được gọi qua cron nhưng chờ dữ liệu từ stdin như khi chạy terminal, khiến job treo mãi; nhóm cần thiết kế phát hiện nguồn đầu vào và ranh giới timeout hợp lý.
Một tiện ích CLI tạo tiến trình con để chạy công cụ nén, nhưng đường dẫn executable phụ thuộc PATH khác nhau giữa môi trường người dùng và cron; nhóm cần chọn biến thể exec và kiểm soát môi trường.
Một dịch vụ dùng fork rồi exec để chạy trình xử lý ảnh, nhưng một nhánh lỗi exec tiếp tục thực thi mã cha trong tiến trình con; nhóm cần đánh giá việc kết thúc con an toàn khi exec thất bại.
Một ứng dụng đa luồng gọi fork rồi tiến trình con ghi log qua mutex đang bị luồng khác giữ, gây deadlock trước exec; nhóm cần phân tích quy tắc an toàn sau fork trong chương trình có pthread.
Một công cụ pipe dữ liệu từ tiến trình A sang B, nhưng tiến trình B đợi EOF mãi vì cha và các tiến trình khác còn giữ đầu ghi; nhóm cần xác định đầu pipe cần đóng ở từng tiến trình.
Một chương trình chạy hai lệnh qua pipeline và chỉ chờ tiến trình cuối, khiến lỗi của tiến trình đầu không được báo; nhóm cần thiết kế waitpid và chính sách tổng hợp exit status của pipeline.
Một tiện ích giám sát con sử dụng waitpid ở chế độ blocking trên UI chính, khiến CLI không còn phản hồi tín hiệu hủy; nhóm cần xét cách chờ không chặn và vòng lặp sự kiện.
Một dịch vụ tạo hàng trăm tiến trình con mà không thu hồi exit status, khiến danh sách zombie tăng; nhóm cần xác định vòng đời waitpid, SIGCHLD và nguyên tắc reap child.
Một chương trình quản lý tác vụ đọc WEXITSTATUS mà không kiểm tra WIFEXITED, dẫn đến báo mã thoát sai khi con chết vì tín hiệu; nhóm cần xử lý đầy đủ trạng thái tiến trình.
Một công cụ hủy nhóm tiến trình con bằng kill một PID, nhưng shell con đã sinh thêm worker nên công việc vẫn tiếp tục; nhóm cần đánh giá process group và phạm vi tín hiệu hủy.
Một ứng dụng sử dụng alarm để giới hạn thời gian một tác vụ, nhưng cùng tiến trình có nhiều tác vụ nên timer của tác vụ này ghi đè timer khác; nhóm cần thiết kế deadline độc lập và phân biệt timer POSIX với cơ chế Linux-only.
Một dịch vụ CLI bị SIGPIPE khi đầu đọc pipeline đóng sớm, khiến quá trình không ghi được trạng thái lỗi mong muốn; nhóm cần thiết kế xử lý write thất bại và chính sách tín hiệu.
Một trình giám sát tiến trình lưu PID trong file để dừng job về sau, nhưng PID được hệ điều hành tái sử dụng làm tín hiệu gửi nhầm tiến trình; nhóm cần phân tích danh tính tiến trình và khả năng dùng pidfd_open trên Linux.
Một dịch vụ Linux dùng pidfd_open để theo dõi con sau khi spawn, nhưng code chỉ dựa trên PID mà không kiểm tra kernel hỗ trợ; nhóm cần xác định đường fallback dựa trên waitpid và ranh giới POSIX.
Một công cụ chạy con dùng posix_spawn để tránh xử lý nhiều công việc sau fork ở ứng dụng đa luồng, nhưng chuyển hướng stdin/stdout của con bị sai; nhóm cần thiết kế file actions và kiểm tra lỗi spawn.
Một tiện ích chạy tác vụ tách rời dùng setsid nhưng vẫn để mở terminal descriptor, khiến tiến trình có hành vi phụ thuộc terminal sau logout; nhóm cần xác định phiên, process group và chính sách đóng descriptor.
Một dịch vụ tạo con rồi để thừa descriptor kết nối database qua exec, làm tệp và socket bị giữ sống bất thường; nhóm cần kiểm tra FD_CLOEXEC và việc mở descriptor atomically.
Một phần mềm thu thập dữ liệu có race khi một luồng đang tạo file descriptor còn luồng khác fork/exec; nhóm cần đánh giá O_CLOEXEC so với đặt FD_CLOEXEC sau open.
Một công cụ muốn thay stderr và stdout của con bằng hai file riêng, nhưng dùng dup2 và close sai thứ tự khiến thông tin hai kênh gộp chung; nhóm cần kiểm tra chính xác bản đồ descriptor trước exec.
Một chương trình gọi execvp khi tên chương trình có thể bị người dùng kiểm soát và PATH chứa thư mục không tin cậy, khiến binary ngoài ý muốn được chạy; nhóm cần thiết kế giới hạn executable và môi trường.
Một công cụ gọi system để chuyển đổi file với tham số chứa ký tự shell, dẫn đến chạy câu lệnh ngoài dự định; nhóm cần đánh giá tránh shell và sử dụng argv rõ ràng khi tạo con.
Một tiến trình giám sát cài SIGCHLD handler nhưng làm quá nhiều việc trong handler, khiến lỗi không tái hiện được; nhóm cần thiết kế cơ chế chuyển tín hiệu về event loop để xử lý ở ngữ cảnh bình thường.
Một chương trình dùng pipe kết hợp select để đọc stdout và stderr của con, nhưng chỉ đọc một kênh khiến kênh còn lại đầy rồi gây deadlock; nhóm cần thiết kế giám sát đồng thời hai nguồn.
Một dịch vụ đọc stdout của tiến trình con theo dòng, nhưng con không flush khi stdout được chuyển vào pipe, làm người dùng tưởng job bị treo; nhóm cần phân biệt buffering của stdio theo thiết bị đích.
Một công cụ chạy lệnh con cần giới hạn số tiến trình hoạt động đồng thời, nhưng hàng đợi spawn không có giới hạn khiến máy hết PID và descriptor; nhóm cần xác định backpressure, deadline và dọn tài nguyên.
Một chương trình sau khi spawn chờ con 5 giây rồi gửi SIGTERM, nhưng không xác nhận tiến trình đã thoát nên vẫn để lại zombie; nhóm cần thiết kế hủy theo giai đoạn và thu hồi trạng thái cuối.
Một tiện ích kết hợp đọc log và phát tín hiệu, nhưng signal handler tự đặt cờ kiểu int thường và trình biên dịch tối ưu hóa làm vòng lặp không thấy thay đổi; nhóm cần xác định hợp đồng signal-safe và đồng bộ cờ.
Một thư viện C chạy công việc song song bằng pthread_create, nhưng truyền địa chỉ của biến đếm vòng for cho mọi luồng nên tất cả nhận cùng ID; nhóm cần thiết kế dữ liệu đối số và thời gian sống vùng nhớ.
Một ứng dụng xử lý file nhiều luồng cập nhật biến đếm tổng số byte bằng phép cộng thường, gây thiếu số liệu khi tải lớn; nhóm cần phân tích data race và lựa chọn atomic hoặc mutex.
Một công cụ quản lý bộ đệm có mutex bảo vệ danh sách nhưng một nhánh lỗi quên unlock, khiến các tác vụ sau chờ vô hạn; nhóm cần thiết kế đường cleanup và thứ tự mở khóa khi trả lỗi.
Một chương trình có hai mutex cho cache và log, nhưng hai luồng khóa chúng theo thứ tự ngược nhau rồi deadlock; nhóm cần xây quy tắc lock ordering và bài kiểm thử tái hiện.
Một dịch vụ xây hàng đợi producer-consumer bằng pthread_cond_wait nhưng dùng if thay vì vòng lặp, khiến worker đôi lúc lấy phần tử khi queue rỗng; nhóm cần xử lý spurious wakeup và điều kiện chờ.
Một hệ thống đặt cờ hoàn tất bên ngoài mutex rồi signal condition variable, khiến thread chờ đôi khi không nhận trạng thái cập nhật; nhóm cần đánh giá predicate, lock và thời điểm báo thức.
Một công cụ có nhiều luồng đọc một cấu trúc và một luồng ghi, nhưng dùng volatile để thay cho đồng bộ, làm kết quả đôi lúc sai; nhóm cần phân biệt volatile của C với memory ordering và synchronization.
Một dịch vụ Linux muốn lấy ID luồng cho log và dùng gettid như API POSIX chung, khiến bản build khác không có hàm; nhóm cần phân biệt pthread_self với cơ chế gettid riêng Linux.
Một ứng dụng cập nhật bảng thống kê dùng pthread_rwlock cho nhiều reader, nhưng writer chờ quá lâu khi tải đọc tăng cao; nhóm cần đo contention và đánh giá mức phù hợp của reader-writer lock.
Một tiện ích dùng pthread_once để khởi tạo cache, nhưng hàm khởi tạo thất bại và các luồng sau vẫn coi cache sẵn sàng; nhóm cần thiết kế biểu diễn trạng thái lỗi và khả năng phục hồi khởi tạo.
Một thư viện xử lý file dùng thread-local data để giữ bộ đệm riêng mỗi luồng, nhưng không giải phóng dữ liệu khi thread thoát; nhóm cần kiểm tra destructor của pthread_key và rò rỉ bộ nhớ.
Một dịch vụ có nhiều worker thread bị hủy giữa lúc đang giữ mutex, khiến ứng dụng treo khi worker khác cần khóa; nhóm cần thiết kế cancellation point, cleanup handler và chính sách hủy hợp tác.
Một chương trình tạo nhiều joinable threads nhưng không pthread_join và cũng không detach, khiến tài nguyên thread tích lũy dù hàm worker đã kết thúc; nhóm cần thiết kế ownership và kết thúc vòng đời.
Một thư viện C muốn dùng thrd_create của C11 trên mọi compiler, nhưng một target chỉ hỗ trợ pthread POSIX; nhóm cần xác định mức hỗ trợ ISO C của toolchain và lớp abstraction phù hợp.
Một hệ thống đọc nhiều file cùng lúc có một thread giữ khóa toàn cục qua thao tác read chặn, khiến các thread còn lại đứng chờ; nhóm cần giảm vùng critical section và đánh giá I/O blocking.
Một chương trình xử lý tín hiệu SIGINT trong nhiều worker threads mà không cấu hình pthread_sigmask nhất quán, khiến hành vi hủy thay đổi theo lần chạy; nhóm cần thiết kế một đầu mối nhận tín hiệu rõ ràng.
Một ứng dụng chia buffer giữa threads, nhưng thread sản xuất trả bộ nhớ về allocator trước khi thread tiêu thụ hoàn tất, dẫn đến use-after-free; nhóm cần xác định ownership, đồng bộ và điểm giải phóng.
Một dịch vụ muốn sử dụng futex để tăng tốc khóa trên Linux, nhưng thư viện cần chạy cả trên POSIX khác; nhóm cần xác định ranh giới kernel primitive và phương án pthread mutex portable.
Một ứng dụng pool xử lý công việc có một worker ném lỗi và thoát, làm queue không được tiêu thụ hết dù process vẫn chạy; nhóm cần thiết kế giám sát worker, báo lỗi và dừng có kiểm soát.
Một công cụ tách việc đọc file và parse trong nhiều thread dùng bounded queue nhưng khi dừng chỉ đóng producer, khiến consumer chờ mãi; nhóm cần định nghĩa tín hiệu hoàn tất và shutdown không deadlock.
Một chương trình benchmark các luồng nhưng đồng hồ dùng clock() của ISO C để đo độ trễ I/O thực, làm kết luận sai; nhóm cần chọn phép đo wall-clock hoặc monotonic phù hợp trên POSIX.
Một ứng dụng dùng pthread_mutex để bảo vệ file descriptor trong khi một thread khác gọi close và thread đầu vẫn đang read, gây kết quả không xác định ở tầng ứng dụng; nhóm cần thiết kế quyền sở hữu descriptor và tuần tự hóa đóng.
Một dịch vụ đa luồng cần reload cấu hình bằng cách thay con trỏ toàn cục, nhưng các thread đọc cấu hình cũ sau khi nó đã được free; nhóm cần thiết kế vòng đời bản chụp và cơ chế đồng bộ cập nhật.
Một chương trình đóng pipe ngay khi thread gửi báo xong nhưng thread nhận vẫn có thể sử dụng descriptor bị tái cấp phát, làm dữ liệu đi nhầm tài nguyên; nhóm cần xác định trình tự dừng và quản lý descriptor chung.
Một công cụ truyền dữ liệu giữa hai tiến trình dùng pipe vô danh, nhưng sau khi parent đóng đầu ghi con vẫn không nhận EOF vì descriptor được thừa kế ở một tiến trình thứ ba; nhóm cần xác định sơ đồ sở hữu đầu pipe.
Một ứng dụng cần gửi thông báo từ hai tiến trình độc lập không có quan hệ cha con và định dùng unnamed pipe đã tạo trong tiến trình riêng; nhóm cần đánh giá named FIFO hoặc Unix domain socket.
Một bộ nhận dữ liệu từ FIFO mở chỉ đọc khi chưa có writer và ứng dụng đứng chờ mãi lúc khởi động; nhóm cần xác định hành vi open blocking/nonblocking và điểm timeout.
Một chương trình truyền thông điệp qua pipe bằng nhiều write lớn hơn PIPE_BUF từ các producer khác nhau, khiến dữ liệu từng bản tin bị xen kẽ; nhóm cần thiết kế framing và giới hạn atomic write của POSIX.
Một dịch vụ dùng socketpair để trao đổi hai chiều giữa cha và con, nhưng sau fork mỗi bên còn giữ quá nhiều đầu socket khiến kết nối không báo đóng đúng lúc; nhóm cần xác định bộ descriptor phải close.
Một daemon nhận nhiều kết nối Unix domain socket và chỉ gọi read một lần để lấy thông điệp JSON đầy đủ, khiến bản tin dài bị cắt; nhóm cần thiết kế giao thức message framing độc lập với chunk I/O.
Một ứng dụng truyền file descriptor qua Unix domain socket bằng ancillary data, nhưng receiver không đóng descriptor sau khi dùng khiến số file mở tăng; nhóm cần xác định ownership của descriptor nhận qua SCM_RIGHTS.
Một chương trình giao tiếp client-server bằng Unix socket đặt path trong thư mục công cộng, cho phép tiến trình khác kết nối không mong muốn; nhóm cần thiết kế quyền trên socket và xác minh danh tính peer.
Một dịch vụ báo tiến độ tác vụ qua POSIX message queue, nhưng gửi quá nhiều sự kiện làm queue đầy và producer chặn vô hạn; nhóm cần xác định backpressure và giới hạn kích thước bản tin.
Một ứng dụng dùng shm_open cùng mmap để chia sẻ trạng thái giữa hai tiến trình, nhưng cả hai cập nhật biến đếm thường làm mất cập nhật; nhóm cần xác định đồng bộ tiến trình và vòng đời shared memory.
Một hệ thống sử dụng sem_open để chặn nhiều worker cùng viết file, nhưng sau crash semaphore giữ trạng thái làm worker tiếp theo chờ; nhóm cần thiết kế phục hồi trạng thái và giới hạn semaphore POSIX.
Một ứng dụng dùng System V shared memory trên Linux nhưng lại mô tả nó là thư viện ISO C, khiến tài liệu và build portable sai; nhóm cần phân biệt lớp XSI/System V với ISO C và các mở rộng POSIX.
Một bộ giám sát yêu cầu đọc đồng thời hàng trăm pipe và socket, nhưng dùng select với descriptor cao hơn FD_SETSIZE gây lỗi; nhóm cần so sánh select với poll và mô hình theo dõi Linux phù hợp.
Một server Linux chuyển từ poll sang epoll để giám sát nhiều socket, nhưng vẫn nghĩ epoll là một hàm trong ISO C nên không xây fallback; nhóm cần phân định API Linux-specific và mức phụ thuộc kernel.
Một chương trình dùng epoll edge-triggered nhưng chỉ read một lần rồi chờ thêm notification, khiến dữ liệu còn trong buffer không bao giờ được xử lý; nhóm cần làm rõ yêu cầu drain đến EAGAIN.
Một ứng dụng dùng epoll trên descriptor bị đóng ở một nhánh nhưng bản sao descriptor vẫn tồn tại, dẫn đến sự kiện tiếp tục phát sinh bất ngờ; nhóm cần xác định danh tính open file description và cách xóa registration.
Một công cụ dùng eventfd để đánh thức vòng lặp epoll khi worker thread có dữ liệu mới, nhưng worker ghi liên tục mà loop không drain counter; nhóm cần thiết kế đọc/ghi counter đúng và backpressure.
Một dịch vụ muốn xử lý tín hiệu mà không chạy callback phức tạp trong signal handler nên cân nhắc signalfd của Linux; nhóm cần đánh giá signal mask, vòng lặp sự kiện và fallback POSIX.
Một chương trình cần timeout lặp lại trong event loop nên dùng timerfd trên Linux, nhưng bản build cho hệ Unix khác thất bại; nhóm cần xác định ranh giới API Linux-only và giải pháp clock/timer chung.
Một công cụ nén xử lý file lớn bằng splice giữa hai descriptor nhưng nguồn là tệp không hỗ trợ đường truyền này, khiến pipeline lỗi; nhóm cần thiết kế capability check và fallback read/write.
Một dịch vụ dùng memfd_create để tạo dữ liệu tạm trong bộ nhớ rồi truyền fd sang tiến trình khác, nhưng môi trường sandbox chặn syscall; nhóm cần xác định fallback an toàn và vòng đời resource Linux.
Một chương trình theo dõi thay đổi cấu hình dựa hoàn toàn vào inotify và bỏ qua lỗi khi watch quota cạn, khiến thay đổi không còn được xử lý; nhóm cần thiết kế giám sát sức khỏe watch và quét đối chiếu.
Một công cụ muốn kiểm tra thời gian phản hồi cao nhất của syscalls nhưng dựa trên /proc và /sys của Linux, trong khi phiên bản POSIX khác không có đường dẫn tương tự; nhóm cần tách data source tùy nền tảng.
Một dự án dùng #ifdef __linux__ để bật epoll, nhưng gọi epoll_create1 dù bản kernel chạy thực tế quá cũ; nhóm cần kết hợp kiểm tra build-time và runtime feature.
Một thư viện C được build với _GNU_SOURCE để dùng pipe2, nhưng cùng header gây xung đột tên với một môi trường nghiêm ngặt hơn; nhóm cần thiết kế feature-test macro và phân loại API không thuộc POSIX.
Một phần mềm Linux cần ghi nhận sự kiện đóng tệp từ inotify nhưng chạy trong container với filesystem mount đặc thù, khiến sự kiện không đầy đủ; nhóm cần đánh giá tính tin cậy của notification và đối soát thực tế.
Một công cụ triển khai trong container nhận OOM kill khi mmap nhiều file lớn rồi truy cập liên tiếp, dù kích thước ánh xạ chưa bằng dung lượng RAM; nhóm cần đo working set và giới hạn cgroup của Linux.
Một dự án có unit test giả lập read và write luôn thành công đủ số byte, nhưng chạy thật qua pipe xuất hiện EINTR, EAGAIN và partial I/O; nhóm cần thiết kế test tích hợp và fault injection cho POSIX I/O.
Một ứng dụng thử nghiệm pipeline chỉ trên tệp thường, nhưng khi nhận stdin từ FIFO lại deadlock vì chiến lược seek; nhóm cần xây ma trận test cho regular file, pipe, FIFO và socket.
Một nhóm chạy test fork/exec hàng trăm lần song song, nhưng zombie còn tồn tại sau test khiến CI hết tài nguyên; nhóm cần kiểm tra fixture process lifecycle và thu hồi con trong mọi đường lỗi.
Một công cụ so sánh hiệu năng copy bằng fread/fwrite, read/write và mmap, nhưng kết quả lệch vì page cache nóng và kích thước block khác nhau; nhóm cần thiết kế benchmark công bằng và tách throughput khỏi CPU.
Một dịch vụ mở file theo path của người dùng được test bằng path sạch, nhưng production gặp symlink race và thư mục bị thay đổi; nhóm cần tổ chức kiểm thử cạnh tranh thay path và phân quyền descriptor.
Một dự án dùng thư viện libc với các hàm POSIX nhưng chạy trong image Linux tối giản thiếu tính năng kỳ vọng, khiến lỗi chỉ xuất hiện sau deploy; nhóm cần xác định giả định glibc/musl, syscall và phiên bản kernel.
Một bộ CLI chạy trên Linux x86_64 nhưng lỗi khi chuyển sang ARM64 vì cấu trúc nhị phân được ghi trực tiếp bằng fwrite khác alignment; nhóm cần kiểm tra endianness, padding và định dạng file portable.
Một ứng dụng xử lý file nhật ký theo timestamp dùng time và localtime khi có nhiều thread, nhưng múi giờ và bộ đệm nội bộ làm kết quả không nhất quán; nhóm cần xác định API thời gian thread-safe và chuẩn dữ liệu.
Một công cụ cài đặt setuid để đọc tệp hệ thống nhưng giữ nguyên PATH và biến môi trường của người dùng khi gọi exec, tạo nguy cơ chạy chương trình không đáng tin; nhóm cần đánh giá ranh giới quyền và môi trường tiến trình.
Một ứng dụng nhận dữ liệu đường dẫn ngoài ý muốn có byte NUL trong payload, rồi dùng hàm chuỗi ISO C khiến kiểm tra path và path thực thi không giống nhau; nhóm cần xác định quy tắc xác thực độ dài và biểu diễn chuỗi.
Một nhóm viết wrapper descriptor dựa trên mã trả về của close để quyết định có retry, nhưng cách retry làm đóng nhầm fd đã được thread khác dùng lại; nhóm cần đánh giá lỗi close và quy tắc không retry mù quáng.
Một chương trình sao lưu muốn xác nhận dữ liệu bền sau ghi nhưng các test chỉ kiểm tra close trả về 0, không thử mất điện; nhóm cần xác định giới hạn test trên filesystem và thứ tự fsync, rename và thư mục.
Một công cụ build trên Linux với gcc nhưng các header bị ẩn vì thiếu _POSIX_C_SOURCE, khiến mã POSIX không có prototype; nhóm cần kiểm tra standard mode và feature-test macros khi biên dịch.
Một dịch vụ dùng struct stat để serialize metadata vào file liên nền tảng, nhưng layout struct khác giữa libc và kiến trúc; nhóm cần thiết kế định dạng ổn định thay vì ghi trực tiếp cấu trúc nội bộ.
Một thư viện muốn thêm tối ưu io_uring cho hệ Linux mới nhưng vẫn giữ khách hàng POSIX hiện có; nhóm cần xác định hợp đồng API bất biến và cách đo lợi ích trước khi bật đường tối ưu.
Một công cụ kiểm tra độ ổn định khởi động nghìn job đồng thời nhưng chỉ theo dõi CPU, bỏ qua descriptor, giới hạn tiến trình và độ dài hàng đợi; nhóm cần xác định chỉ số tài nguyên và tiêu chí suy giảm có thể đo.
Một ứng dụng xử lý dữ liệu cần dừng êm khi nhận SIGTERM, nhưng có thread đang ghi file và tiến trình con đang nén, khiến file xuất ra hỏng; nhóm cần thiết kế trình tự đóng nhận việc, hủy tác vụ, chờ con và commit file.
Một nhóm xây tiện ích Linux có mục tiêu hỗ trợ thêm FreeBSD sau sáu tháng, nhưng mã lẫn mmap, pthread và epoll ở mọi lớp; nhóm cần lập ranh giới ISO C, POSIX và Linux-only và tiêu chí test từng nền tảng.
