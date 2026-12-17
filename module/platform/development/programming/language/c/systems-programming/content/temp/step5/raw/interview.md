Khi thiết kế công cụ sao chép tệp chạy trên Linux, bạn sẽ phân biệt phần nào có thể viết bằng thư viện ISO C và phần nào bắt buộc dựa vào các API POSIX như open, read, write như thế nào?
Một chương trình dùng FILE* để đọc tệp văn bản nhưng cần kiểm soát descriptor và cờ mở tệp, bạn sẽ so sánh trách nhiệm của stdio trong ISO C với thao tác descriptor của POSIX ra sao?
Một dự án được biên dịch với chế độ C chuẩn nghiêm ngặt nhưng không thấy khai báo hàm POSIX trong header, bạn sẽ kiểm tra feature-test macro và phạm vi tiêu chuẩn như thế nào?
Khi mã sử dụng epoll, inotify và thư mục /proc, bạn sẽ chỉ ra các ràng buộc riêng của Linux và cách tổ chức lớp thay thế trên hệ thống POSIX khác như thế nào?
Một nhóm nhầm rằng mọi hàm trong unistd.h đều là một phần ISO C, bạn sẽ thiết kế cách đánh dấu phụ thuộc nền tảng và tài liệu hóa khả năng biên dịch chéo ra sao?
Một công cụ đọc cấu hình bằng fgets nhưng chuỗi đầu vào dài hơn bộ đệm khiến dòng logic bị chia đôi, bạn sẽ phát hiện và xử lý dòng vượt giới hạn thế nào?
Khi công cụ xuất dữ liệu nhị phân, bạn sẽ so sánh fread và fwrite của ISO C với read và write của POSIX về buffering, đối tượng trả về và cách báo lỗi ra sao?
Một chương trình gọi printf rồi lập tức kết thúc bằng _exit trong tiến trình con, khiến dữ liệu không xuất hiện ở tệp log, bạn sẽ phân tích khác biệt giữa stdio buffer và thao tác thoát tiến trình như thế nào?
Một tiện ích ghi nhật ký chạy đúng khi stdout nối terminal nhưng ghi chậm khi chuyển qua pipe, bạn sẽ kiểm tra chế độ buffering và cách điều chỉnh đầu ra ra sao?
Khi một hàm C gọi perror sau nhiều thao tác khác nhau, thông báo lỗi không còn tương ứng syscall thất bại ban đầu, bạn sẽ tổ chức việc lưu và giải thích errno thế nào?
Một hàm POSIX trả về giá trị bị gián đoạn khi nhận signal, bạn sẽ phân biệt lỗi EINTR với các lỗi thực sự và quyết định khi nào cần thử lại như thế nào?
Khi một API trả về giá trị hợp lệ có thể trùng với giá trị âm, bạn sẽ đọc hợp đồng hàm và xác định thời điểm kiểm tra errno để tránh kết luận sai như thế nào?
Một công cụ mở một tệp hàng nghìn lần trong vòng lặp nhưng không đóng ở nhánh lỗi, khiến tiến trình chạm giới hạn descriptor, bạn sẽ theo dõi và quản lý quyền sở hữu tài nguyên như thế nào?
Bạn sẽ giải thích sự khác nhau giữa file descriptor là số nguyên trong tiến trình, open file description ở kernel và tên đường dẫn tệp khi thiết kế chức năng sao chép như thế nào?
Hai descriptor được tạo bằng dup cùng trỏ tới một open file description, nên thao tác đọc trên descriptor này làm vị trí đọc của descriptor kia thay đổi; bạn sẽ giải thích hiện tượng đó ra sao?
Một công cụ muốn đọc hai phần tệp ở các vị trí độc lập nhưng dùng dup để tạo descriptor thứ hai, gây sai offset, bạn sẽ chọn chiến lược mở hoặc truy cập dữ liệu nào như thế nào?
Khi chuyển từ fopen sang open, bạn sẽ ánh xạ các chế độ đọc, ghi, thêm cuối và tạo mới sang cờ POSIX mà không làm mất ý nghĩa nghiệp vụ như thế nào?
Một tác vụ dùng open với O_CREAT nhưng không truyền quyền tạo tệp đúng kiểu, khiến kết quả khác nhau giữa các lần chạy, bạn sẽ rà hợp đồng tham số và quyền tạo như thế nào?
Hai tiến trình cùng tạo một tệp khóa bằng cách kiểm tra tệp chưa tồn tại rồi mới tạo, dẫn tới cả hai cùng thành công, bạn sẽ thiết kế thao tác tạo độc quyền thế nào?
Một công cụ ghi bổ sung nhật ký bằng lseek tới cuối rồi write, nhưng hai tiến trình ghi đồng thời khiến dữ liệu chồng nhau, bạn sẽ đánh giá việc dùng O_APPEND như thế nào?
Một lần gọi read yêu cầu 4 KiB nhưng chỉ trả về một phần dữ liệu, bạn sẽ viết quy trình tích lũy byte phù hợp với tệp, pipe và điểm kết thúc luồng như thế nào?
Một chương trình tin rằng một lần gọi write luôn ghi đủ số byte được yêu cầu, nên báo cáo bị cắt khi ghi lên pipe, bạn sẽ tổ chức vòng lặp ghi và kiểm tra tiến độ ra sao?
Một descriptor được đặt chế độ nonblocking và read trả EAGAIN dù kênh chưa đóng, bạn sẽ xác định khi nào chờ khả dụng và khi nào coi đó là lỗi như thế nào?
Một tiện ích đọc từ pipe gặp kết quả read bằng không, nhưng lại thử liên tục khiến CPU tăng cao, bạn sẽ giải thích ý nghĩa EOF và điều kiện đóng đầu ghi như thế nào?
Khi sử dụng lseek trên một descriptor gắn với pipe, chương trình nhận ESPIPE, bạn sẽ phân biệt khả năng truy cập ngẫu nhiên của tệp thường và luồng byte như thế nào?
Một công cụ dùng read rồi sửa vị trí bằng lseek trong nhiều thread, khiến các đoạn tệp bị đọc chồng hoặc bỏ sót, bạn sẽ cân nhắc pread và phạm vi đồng bộ như thế nào?
Một nhóm dùng pwrite để ghi các khối độc lập nhưng không xác minh số byte thực sự được ghi, khiến tệp đầu ra có khoảng trống, bạn sẽ thiết kế xử lý ghi thiếu ra sao?
Một ứng dụng cần nhận biết descriptor không còn hợp lệ sau close nhưng vẫn sử dụng bản sao số nguyên ở nơi khác, bạn sẽ tổ chức quy tắc đóng và chuyển giao ownership như thế nào?
Một syscall close trả EINTR trên nền tảng POSIX khác nhau, nhóm đang thử close lặp lại không điều kiện, bạn sẽ đánh giá trạng thái descriptor và nguy cơ đóng nhầm descriptor tái sử dụng ra sao?
Một worker mở rất nhiều tệp song song và đụng giới hạn RLIMIT_NOFILE, bạn sẽ đo mức sử dụng, xử lý lỗi EMFILE và thiết kế chính sách giới hạn đồng thời như thế nào?
Khi một descriptor được tạo trước fork rồi cả cha và con cùng đọc, offset thay đổi ngoài dự kiến, bạn sẽ giải thích quan hệ giữa descriptor kế thừa và open file description ra sao?
Một tiến trình tạo descriptor để đọc bí mật rồi exec chương trình con và vô tình để lộ descriptor đó, bạn sẽ chọn cơ chế close-on-exec và kiểm thử quá trình kế thừa như thế nào?
Khi nhiều thread cùng tạo descriptor và một thread khác có thể fork rồi exec, bạn sẽ đánh giá lý do cần đặt cờ close-on-exec ngay khi tạo tài nguyên ra sao?
Một công cụ thực hiện chuyển hướng stdout sang tệp nhưng lời gọi dup2 được đặt sai thứ tự làm mất descriptor nguồn, bạn sẽ tổ chức thao tác thay descriptor một cách an toàn thế nào?
Một tệp đầu ra đã được write thành công nhưng bị mất sau khi máy mất điện, bạn sẽ phân biệt dữ liệu trong page cache với yêu cầu fsync để bảo đảm bền vững ra sao?
Một ứng dụng thay tệp cấu hình bằng cách ghi tệp tạm rồi rename, nhưng sau mất điện tệp mới không còn, bạn sẽ thiết kế trình tự đồng bộ dữ liệu và thư mục liên quan như thế nào?
Hai luồng cùng cập nhật một tệp bằng cách ghi thẳng vào vị trí đầu, khiến tiến trình đọc thấy nội dung nửa cũ nửa mới, bạn sẽ đánh giá chiến lược thay tệp nguyên tử như thế nào?
Một công cụ dùng rename để chuyển tệp giữa hai filesystem và gặp EXDEV, bạn sẽ phân biệt thao tác đổi tên trong cùng filesystem với quy trình sao chép và xóa ra sao?
Một tệp đã bị unlink khỏi thư mục nhưng tiến trình vẫn có thể tiếp tục đọc qua descriptor đang mở, bạn sẽ giải thích vòng đời tên tệp và tài nguyên kernel như thế nào?
Một tiến trình dùng ftruncate giảm kích thước tệp trong khi worker khác vẫn giữ ánh xạ mmap của phần bị cắt, bạn sẽ phân tích các lỗi truy cập bộ nhớ có thể xảy ra ra sao?
Một công cụ sao chép tệp tin thưa bằng cách đọc rồi ghi toàn bộ byte không, khiến kích thước sử dụng đĩa tăng bất thường, bạn sẽ phát hiện vùng sparse và cân nhắc cơ chế nền tảng thế nào?
Một tiện ích kiểm tra kích thước tệp bằng stat trước khi đọc, nhưng tệp thay đổi trong lúc chạy và dữ liệu cuối không khớp, bạn sẽ thiết kế xử lý tệp biến động ra sao?
Khi cần thao tác trên symbolic link, bạn sẽ phân biệt stat, lstat và fstat để tránh nhầm metadata của liên kết với metadata của đích như thế nào?
Một chương trình kiểm tra đường dẫn an toàn rồi mới gọi open, nhưng tiến trình khác thay symbolic link giữa hai bước, bạn sẽ xác định rủi ro TOCTOU và cách giảm nó ra sao?
Một công cụ tạo tệp tạm trong /tmp bằng tên dự đoán được, dẫn tới xung đột hoặc bị thay liên kết, bạn sẽ chọn API tạo tệp tạm an toàn và quy tắc dọn dẹp nào?
Một dịch vụ mở tệp trong cây thư mục của người dùng nhưng đường dẫn nhập có thể chứa đoạn đi lên thư mục cha, bạn sẽ tổ chức kiểm soát path traversal bằng descriptor thư mục ra sao?
Một ứng dụng dựa vào quyền tệp được truyền khi open để bảo đảm chỉ chủ sở hữu đọc được, nhưng quyền thực tế còn chịu ảnh hưởng của umask, bạn sẽ giải thích và kiểm tra kết quả thế nào?
Một công cụ cần thay đổi quyền sau khi tạo tệp rồi ghi dữ liệu nhạy cảm, khiến có khoảng thời gian quyền quá rộng, bạn sẽ thiết kế thời điểm tạo và bảo vệ tệp như thế nào?
Khi đọc danh sách mục trong thư mục bằng opendir và readdir, bạn sẽ xử lý lỗi, dấu hết danh sách và các mục thay đổi đồng thời trong lúc duyệt ra sao?
Một chương trình dựa vào trường d_type của dirent để kết luận mọi mục đều là tệp thường, nhưng một filesystem trả loại không xác định, bạn sẽ thiết kế kiểm tra bổ sung như thế nào?
Một công cụ truy cập thư mục sâu bằng đường dẫn tuyệt đối dài, nhưng các liên kết thay đổi trong lúc thao tác, bạn sẽ đánh giá cách dùng openat với dirfd để giảm phụ thuộc pathname ra sao?
Một ứng dụng cần nhận thông báo khi nội dung thư mục thay đổi và định dùng inotify, bạn sẽ xác định giới hạn của cơ chế Linux này và cách đối soát khi mất sự kiện như thế nào?
Một nhóm muốn dùng openat2 với các ràng buộc phân giải đường dẫn của Linux nhưng cũng cần hỗ trợ hệ POSIX khác, bạn sẽ thiết kế phân nhánh triển khai và kiểm thử tương thích ra sao?
Bạn sẽ so sánh luồng đọc/ghi stdio FILE* với descriptor POSIX khi một chương trình vừa dùng fileno vừa gọi read trên cùng tệp mà không phối hợp buffering như thế nào?
Một công cụ cần ghi dữ liệu vào tệp lớn nhưng cân nhắc mmap thay vì write thông thường, bạn sẽ đánh giá đánh đổi về địa chỉ bộ nhớ, lỗi truy cập và đồng bộ dữ liệu ra sao?
Hai tiến trình dùng MAP_SHARED để cùng xem một tệp, nhưng ứng dụng tưởng mọi thay đổi đều bền vững ngay trên đĩa, bạn sẽ phân biệt tính hiển thị giữa tiến trình và tính bền vững thế nào?
Một chương trình sửa bộ nhớ được map bằng MAP_PRIVATE rồi kỳ vọng tệp gốc thay đổi, bạn sẽ giải thích nguyên tắc copy-on-write và chọn chế độ mapping theo nhu cầu như thế nào?
Một ứng dụng truy cập vùng nhớ mapped sau khi tệp gốc bị tiến trình khác thu ngắn, bạn sẽ xây phương án xử lý hoặc tránh rủi ro truy cập phần không còn hợp lệ như thế nào?
Hai tiến trình cùng sửa một vùng tệp nhưng chỉ dùng thao tác ghi không có giao ước khóa, khiến trạng thái bị xen kẽ, bạn sẽ phân biệt khóa tư vấn POSIX và yêu cầu phối hợp của các bên ra sao?
Một công cụ đang sử dụng flock vì thuận tiện nhưng triển khai lên nhiều nền tảng POSIX khác nhau, bạn sẽ đánh giá tính khả chuyển và điểm khác với cơ chế khóa fcntl như thế nào?
Một tiện ích so sánh nội dung hai tệp theo đường dẫn, nhưng một tệp bị thay trong khi đọc, bạn sẽ dùng metadata descriptor và chiến lược xác nhận đầu-cuối ra sao?
Một dịch vụ cần hạn chế tài nguyên để tránh lỗi khi người dùng gửi tệp rất lớn, bạn sẽ sử dụng giới hạn tiến trình, kiểm tra kích thước và chính sách đọc theo luồng như thế nào?
Khi chương trình gọi fork sau khi đã mở nhiều kết nối và bộ đệm stdio, bạn sẽ đánh giá trạng thái nào được sao chép và tài nguyên nào tiếp tục được chia sẻ như thế nào?
Một tiến trình con tiếp tục chạy cùng luồng xử lý của cha sau fork rồi cả hai cùng ghi kết quả, bạn sẽ tổ chức phân nhánh giá trị trả về của fork và vai trò từng tiến trình ra sao?
Một chương trình cần chạy công cụ bên ngoài bằng exec nhưng vẫn muốn trả lỗi thực thi cho cha, bạn sẽ thiết kế kênh báo lỗi và thời điểm đóng descriptor như thế nào?
Khi exec thành công thay ảnh tiến trình, bạn sẽ giải thích những thành phần nào của tiến trình được giữ và phần nào bị thay để tránh giả định sai về trạng thái chương trình ra sao?
Một công cụ chạy lệnh do người dùng cấu hình và đang nối chuỗi để gọi shell, bạn sẽ phân biệt exec theo mảng argv với thực thi qua shell nhằm hạn chế diễn giải ngoài ý muốn như thế nào?
Một dịch vụ cần tạo tiến trình con thường xuyên nhưng tiến trình cha có nhiều thread và tài nguyên phức tạp, bạn sẽ cân nhắc posix_spawn so với fork rồi exec như thế nào?
Một tiến trình cha tạo nhiều con nhưng không gọi wait hoặc waitpid, khiến bảng tiến trình xuất hiện zombie, bạn sẽ tổ chức cơ chế thu hồi trạng thái tiến trình ra sao?
Khi waitpid báo một tiến trình con đã kết thúc, bạn sẽ giải mã trạng thái để phân biệt mã thoát, bị signal kết thúc và trường hợp dừng tiếp tục như thế nào?
Một ứng dụng con chạy rất lâu và tiến trình cha muốn ngừng riêng nó mà không ảnh hưởng các con khác, bạn sẽ quản lý PID, nhóm tiến trình và tín hiệu kết thúc như thế nào?
Một công cụ tạo pipeline gồm ba tiến trình nhưng chỉ đóng pipe ở một đầu, khiến tiến trình cuối chờ EOF mãi, bạn sẽ rà mọi descriptor còn mở trong cha và từng con ra sao?
Một tiến trình con sau fork gọi hàm stdio phức tạp trong chương trình có nhiều thread rồi bị deadlock, bạn sẽ giải thích giới hạn thao tác an toàn trước exec và cách tránh nó thế nào?
Một ứng dụng dùng vfork theo ví dụ cũ để tối ưu tạo tiến trình nhưng thay đổi dữ liệu cục bộ trước exec, bạn sẽ đánh giá nguy cơ và lý do nên dùng cách phù hợp hơn như thế nào?
Một chương trình dùng system để thực hiện thao tác quản trị với đầu vào chứa ký tự shell, bạn sẽ đánh giá bề mặt tấn công và cách thay thế giao diện thực thi như thế nào?
Một tiến trình ghi stderr và stdout vào cùng pipe nhưng kết quả bị trộn thứ tự do buffering khác nhau, bạn sẽ thiết kế quy tắc log và chuyển hướng phù hợp ra sao?
Một nhóm muốn chạy công cụ ngoài với giới hạn thời gian, nhưng chỉ kill tiến trình con chính còn các cháu tiếp tục hoạt động, bạn sẽ thiết kế cách quản lý toàn bộ nhóm tiến trình như thế nào?
Một ứng dụng mở tệp trong tiến trình con mà không dọn tài nguyên khi exec thất bại, khiến descriptor tồn tại ngoài ý muốn, bạn sẽ tổ chức nhánh xử lý lỗi và thoát an toàn ra sao?
Một chương trình dùng signal handler gọi printf và malloc để ghi log ngay khi nhận SIGTERM, gây treo ngẫu nhiên, bạn sẽ xác định khái niệm async-signal-safe trong POSIX như thế nào?
Một chương trình cài handler bằng signal nhưng hành vi khởi động lại syscall khác giữa môi trường, bạn sẽ cân nhắc sigaction và cờ xử lý để kiểm soát tín hiệu ra sao?
Một worker đang chờ dữ liệu khi nhận SIGINT, read bị gián đoạn rồi báo lỗi ngoài ý muốn, bạn sẽ phân biệt tín hiệu dừng và yêu cầu tiếp tục thao tác như thế nào?
Hai thread cùng không chặn một tín hiệu process-directed, khiến handler chạy ở thread không dự kiến, bạn sẽ thiết kế signal mask và thread chuyên xử lý tín hiệu ra sao?
Một chương trình đặt cờ dừng trong signal handler nhưng vòng xử lý chính không nhận thay đổi đáng tin, bạn sẽ đánh giá kiểu dữ liệu và cách truyền thông báo an toàn từ handler ra sao?
Một vòng lặp xử lý sự kiện dùng select nhưng có cửa sổ race giữa kiểm tra cờ dừng và chờ, bạn sẽ xem xét pselect hoặc cơ chế thông báo qua descriptor như thế nào?
Một chương trình chỉ đăng ký SIGCHLD nhưng không thu hồi trạng thái mọi tiến trình con, khiến zombie vẫn xuất hiện khi nhiều con kết thúc cùng lúc, bạn sẽ tổ chức vòng waitpid ra sao?
Một dịch vụ ghi vào pipe mà phía đọc đã đóng, gây SIGPIPE và kết thúc tiến trình bất ngờ, bạn sẽ xác định cách xử lý tín hiệu và lỗi EPIPE phù hợp với chính sách ứng dụng ra sao?
Một nhóm dùng alarm để đặt timeout cho nhiều thao tác độc lập trong cùng tiến trình, khiến các bộ đếm can thiệp lẫn nhau, bạn sẽ chọn cách đo thời gian và hủy phù hợp thế nào?
Một công cụ sử dụng nanosleep để chờ theo chu kỳ nhưng bị signal ngắt thường xuyên, bạn sẽ tổ chức việc tiếp tục thời gian chờ và xử lý thời gian còn lại ra sao?
Khi đo độ trễ I/O, bạn sẽ phân biệt đồng hồ thời gian thực với đồng hồ đơn điệu để kết quả không bị ảnh hưởng bởi điều chỉnh giờ hệ thống như thế nào?
Một tiến trình có nhiều thread nhưng dùng biến toàn cục không đồng bộ để tính tổng byte đã đọc, khiến kết quả sai theo từng lần chạy, bạn sẽ nhận diện data race và chọn cơ chế bảo vệ ra sao?
Hai thread truy cập cùng FILE* để ghi log, từng lời gọi có thể được khóa nội bộ nhưng một bản ghi gồm nhiều lời gọi vẫn xen kẽ, bạn sẽ tổ chức thao tác ghi nguyên vẹn như thế nào?
Một thread giữ mutex rồi gọi hàm khác cần khóa ngược thứ tự, khiến chương trình deadlock chỉ khi tải cao, bạn sẽ xác định quy tắc thứ tự khóa và cách kiểm thử ra sao?
Một worker giữ mutex trong lúc thực hiện read có thể chờ mạng rất lâu, khiến các thread khác không tiếp tục được, bạn sẽ tái thiết kế phạm vi vùng khóa như thế nào?
Một chương trình dùng pthread_cond_wait nhưng kiểm tra điều kiện chỉ bằng if, khiến xử lý sai sau khi thức dậy không đúng lúc, bạn sẽ tổ chức kiểm tra điều kiện và mutex ra sao?
Khi dùng pthread_cond_signal và pthread_cond_broadcast cho hàng đợi công việc, bạn sẽ chọn cách đánh thức consumer phù hợp với thay đổi trạng thái chung như thế nào?
Một producer thêm công việc vào danh sách rồi gọi signal ngoài thời điểm bảo vệ trạng thái, khiến consumer đôi lúc ngủ dù queue có việc, bạn sẽ phân tích giao ước mutex và biến điều kiện như thế nào?
Một nhóm tưởng biến atomic đủ để bảo vệ cả ba trường dữ liệu cần cập nhật nhất quán, nhưng thread đọc thấy trạng thái nửa mới nửa cũ, bạn sẽ phân tích giao dịch trạng thái đồng thời ra sao?
Một tác vụ được hủy bằng pthread_cancel khi đang giữ mutex, làm các tác vụ khác chờ mãi, bạn sẽ tổ chức cancellation point và cleanup handler như thế nào?
Một chương trình tạo thread bằng pthread_create nhưng không join hoặc detach theo vòng đời, khiến tài nguyên tích tụ khi chạy lâu, bạn sẽ thiết kế quy tắc sở hữu thread ra sao?
Khi một thread nhận tín hiệu yêu cầu dừng nhưng nhiệm vụ phải ghi nốt dữ liệu, bạn sẽ phối hợp cờ dừng, condition variable và pthread_join để kết thúc có kiểm soát như thế nào?
Một tiện ích gọi fork trong tiến trình có nhiều thread rồi dùng mutex được tạo trước fork, dẫn tới trạng thái khóa không nhất quán ở con, bạn sẽ phân tích rủi ro và giới hạn xử lý thế nào?
Một thư viện dùng hàm trả bộ đệm tĩnh nội bộ trong nhiều thread, khiến dữ liệu của thread này ghi đè thread khác, bạn sẽ đánh giá API thread-safe và cách sở hữu bộ nhớ ra sao?
Một thread giữ con trỏ tới bộ đệm ngăn xếp của thread khác sau khi thread đó kết thúc, gây đọc dữ liệu không hợp lệ, bạn sẽ thiết kế vòng đời bộ nhớ truyền qua pthread ra sao?
Một chương trình muốn đánh thức thread đang chờ công việc khi shutdown, nhưng chỉ cập nhật cờ dừng mà không phát tín hiệu, khiến join bị treo; bạn sẽ kiểm tra giao thức thức dậy như thế nào?
Một hệ thống chạy nhiều thread cùng tăng bộ đếm hiệu năng, nhưng dùng mutex cho từng byte làm throughput giảm mạnh, bạn sẽ so sánh tích lũy cục bộ và cơ chế cập nhật đồng thời ra sao?
Một tiện ích dùng pipe vô danh để truyền dữ liệu cha-con, nhưng bộ đệm pipe đầy và cả hai tiến trình cùng chờ ghi trước khi đọc, bạn sẽ tìm deadlock và điều phối chiều dữ liệu như thế nào?
Một pipe được tạo trước fork nhưng các đầu không cần thiết vẫn mở ở nhiều tiến trình, làm bên đọc không nhận EOF khi bên ghi chính đã thoát, bạn sẽ tổ chức đóng descriptor thế nào?
Khi một ứng dụng cần truyền thông điệp có ranh giới qua pipe vốn là luồng byte, bạn sẽ thiết kế framing, kiểm tra độ dài và xử lý đọc thiếu như thế nào?
Một chương trình gửi nhiều cấu trúc C qua pipe bằng cách write trực tiếp kích thước struct, gây lỗi giữa hai bản build có layout khác nhau, bạn sẽ thiết kế định dạng giao tiếp ổn định ra sao?
Hai tiến trình cần trao đổi dữ liệu hai chiều trong cùng máy, bạn sẽ so sánh hai pipe một chiều với cặp socket Unix domain về giao thức và quản lý descriptor như thế nào?
Một dịch vụ dùng Unix domain socket để nhận yêu cầu cục bộ, nhưng tệp socket cũ còn sau crash làm bind thất bại, bạn sẽ kiểm tra vòng đời endpoint và quyền truy cập ra sao?
Một chương trình cần truyền một descriptor tệp đang mở từ tiến trình này sang tiến trình khác trên Linux, bạn sẽ mô tả cơ chế POSIX liên quan socket Unix và thông điệp phụ trợ như thế nào?
Một server đọc socket ở chế độ nonblocking và nhận EAGAIN, nhưng xem đó là lỗi kết nối rồi đóng client, bạn sẽ phân biệt chờ dữ liệu với kết thúc phiên như thế nào?
Khi quản lý hàng nghìn kết nối cùng lúc, bạn sẽ so sánh select và poll của POSIX với epoll của Linux theo giới hạn descriptor và cách nhận trạng thái sẵn sàng ra sao?
Một vòng epoll dùng chế độ edge-triggered nhưng chỉ đọc một phần dữ liệu, rồi không nhận thêm thông báo dù socket còn dữ liệu, bạn sẽ phân tích quy tắc đọc đến EAGAIN như thế nào?
Một event loop dùng epoll nhưng vẫn giữ descriptor đã đóng trong cấu trúc theo dõi, dẫn tới sự kiện liên quan đối tượng bị tái sử dụng khó truy vết, bạn sẽ thiết kế vòng đời đăng ký ra sao?
Một công cụ cần nhận sự kiện từ timer, tín hiệu và socket trong cùng vòng poll, bạn sẽ phân biệt cơ chế POSIX có thể kết hợp với những descriptor đặc thù của Linux như thế nào?
Một ứng dụng dùng eventfd để đánh thức event loop từ thread khác, nhưng cần chạy trên hệ POSIX không có eventfd, bạn sẽ thiết kế abstraction và phương án dự phòng ra sao?
Một nhóm dùng signalfd để gom tín hiệu vào epoll, nhưng các thread không chặn tín hiệu thống nhất làm một số tín hiệu vẫn chạy handler cũ, bạn sẽ kiểm tra signal mask ra sao?
Một watcher dùng inotify nhận quá nhiều sự kiện thư mục khiến hàng đợi kernel tràn, nhưng chương trình vẫn giả định không bỏ sót thay đổi, bạn sẽ thiết kế bước đồng bộ lại dữ liệu như thế nào?
Một tiện ích dựa vào /proc để đọc thông tin descriptor của tiến trình, nhưng khi chạy trong container thấy danh sách tiến trình khác dự kiến, bạn sẽ kiểm tra namespace và giới hạn công cụ Linux như thế nào?
Một ứng dụng dự định dùng io_uring để tăng throughput đọc ghi tệp, bạn sẽ đánh giá phiên bản kernel, khả năng hỗ trợ và yêu cầu kiểm chứng trước khi thay các API POSIX ra sao?
Một hệ thống chuyển sang dùng syscall riêng Linux như statx nhưng vẫn muốn build trên nền tảng POSIX khác, bạn sẽ thiết kế kiểm tra tính năng ở thời điểm biên dịch và thực thi như thế nào?
Một công cụ báo lỗi chỉ ở production khi số descriptor lớn, nhưng unit test toàn dùng tệp nhỏ, bạn sẽ thiết kế kịch bản giới hạn tài nguyên, tải song song và fault injection ra sao?
Khi chương trình C thi thoảng nhận EINTR, EAGAIN hoặc EPIPE, bạn sẽ thiết kế unit test và integration test để chứng minh từng nhánh xử lý đúng mà không phụ thuộc thời điểm ngẫu nhiên như thế nào?
Một chương trình bị rò rỉ descriptor sau vài ngày hoạt động nhưng log ứng dụng không thể hiện, bạn sẽ dùng /proc, lsof hoặc công cụ theo dõi syscall để đối chiếu vòng đời tài nguyên ra sao?
Một tiện ích trên Linux bị treo khi đọc pipe, bạn sẽ dùng strace kết hợp trạng thái tiến trình và danh sách descriptor mở để khoanh vùng bên nào chưa đóng đầu ghi như thế nào?
Một worker có kết quả sai chỉ khi tăng số thread, bạn sẽ sử dụng ThreadSanitizer hoặc công cụ kiểm tra đồng thời phù hợp để tìm data race và xác nhận bản sửa như thế nào?
Một ứng dụng chạy đúng dưới debugger nhưng lỗi khi bật tối ưu hóa trình biên dịch, bạn sẽ phân biệt undefined behavior của ISO C với lỗi đồng bộ POSIX và thiết kế kiểm thử ra sao?
Một công cụ cần phát hành cho nhiều bản Linux với các phiên bản libc khác nhau, bạn sẽ kiểm tra tương thích ABI, feature macro và việc dùng phần mở rộng riêng hệ thống như thế nào?
Một tiện ích thao tác tệp của người dùng được cấp quyền cao hơn bình thường, bạn sẽ xác định bề mặt tấn công từ pathname, symlink, quyền thư mục và descriptor kế thừa như thế nào?
Khi triển khai một công cụ xử lý tệp có thể bị SIGTERM giữa chừng, bạn sẽ thiết kế tệp tạm, checkpoint, chuyển tên nguyên tử và thu hồi tài nguyên để lần chạy sau phục hồi ra sao?