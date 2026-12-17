Một tiện ích Python cần nhận đường dẫn nguồn, thư mục đích và tùy chọn dry-run từ CLI. Cách khai báo tham số nào giúp kiểm tra và hướng dẫn người vận hành?
A. Đọc sys.argv theo chỉ số cố định và tự ghép thông báo
B. Dùng argparse định nghĩa kiểu, giá trị bắt buộc và help
C. Đặt toàn bộ lựa chọn trong một biến toàn cục của script
D. Nhập mọi lựa chọn qua input ngay khi import thư viện
Đáp án đúng: B

Một job chạy theo lịch phát hiện tệp đầu vào không hợp lệ, nhưng chương trình vẫn kết thúc với mã 0 khiến hệ giám sát báo thành công. Bạn nên sửa hợp đồng kết thúc ra sao?
A. Luôn in thông báo lỗi rồi trả mã 0 để lịch chạy tiếp
B. Chỉ ghi lỗi vào file log, bỏ qua trạng thái tiến trình
C. Chuyển mọi lỗi thành cảnh báo rồi đánh dấu đã xử lý
D. Trả exit code khác 0 cho lần chạy thất bại thực sự
Đáp án đúng: D

Một script quét cây thư mục do người dùng chọn và có thể gặp symbolic link trỏ ra ngoài vùng được phép. Cách xử lý phạm vi tệp nào phù hợp nhất?
A. Kiểm tra đường dẫn thực và chính sách đi theo symlink
B. Tin rằng mọi đường dẫn con luôn nằm trong thư mục gốc
C. Chỉ lọc phần mở rộng nên không cần xét liên kết thư mục
D. Chuyển đường dẫn sang chữ thường để xác minh phạm vi
Đáp án đúng: A

Một thao tác đổi tên hai nghìn hóa đơn cần cho người vận hành kiểm tra trước khi tác động đến dữ liệu. Thiết kế dry-run nào hợp lý?
A. Thực hiện đổi tên rồi đổi lại ngay trong cùng một vòng
B. Tạo bản sao toàn bộ thư mục trước mỗi lần in kế hoạch
C. Hiển thị mapping nguồn-đích và xung đột, chưa ghi tệp
D. Đánh dấu hoàn thành khi đã quét xong danh sách nguồn
Đáp án đúng: C

Một job nhận cùng một tệp đầu vào hai lần do hệ thống gửi lại thông báo, nhưng mỗi lần đều tạo thêm bản ghi giống nhau. Thuộc tính nào cần bổ sung?
A. Chạy đồng thời nhiều worker để kết thúc lượt lặp sớm hơn
B. Đặt tên output ngẫu nhiên để mỗi lần tạo một tệp độc lập
C. Nhận dạng lượt xử lý và tránh thực hiện lại tác dụng phụ
D. Thay log văn bản bằng log nhị phân để đọc nhanh hơn
Đáp án đúng: C

Một báo cáo tổng hợp đang được ghi trực tiếp vào tên tệp chính, khiến người đọc bắt gặp nội dung chưa hoàn chỉnh nếu job bị ngắt. Cách xuất tệp nào an toàn?
A. Ghi tệp tạm cùng filesystem, rồi thay tên sau khi hoàn tất
B. Mở tệp chính ở chế độ append cho tất cả các lần chạy
C. Tạo thư mục mới sau khi quá trình ghi đã được bắt đầu
D. Đọc lại tệp chính rồi tiếp tục ghi từ vị trí byte cuối
Đáp án đúng: A

Một bộ xử lý CSV nhận tệp UTF-8 có BOM và tên người Việt có dấu; trên một máy tên cột đầu bị dính ký tự lạ. Cách đọc nào phù hợp?
A. Dùng encoding mặc định của hệ điều hành trên máy chạy
B. Luôn mở CSV dưới dạng bytes rồi giải mã mỗi ô tùy ý
C. Đổi toàn bộ ký tự ngoài ASCII thành dấu hỏi trước khi đọc
D. Chỉ định encoding phù hợp và kiểm thử tiêu đề có BOM
Đáp án đúng: D

Một file CSV chứa địa chỉ có dấu phẩy và trường ghi chú có xuống dòng trong dấu ngoặc kép, nhưng script tách dòng bằng split nên số cột bị lệch. Bạn nên đọc bằng cách nào?
A. Tách mỗi dòng theo dấu phẩy rồi ghép những phần dư lại
B. Dùng csv.reader với newline và dialect được xác định
C. Loại mọi dấu ngoặc kép trong dữ liệu trước khi phân tích
D. Thay tất cả xuống dòng bằng dấu cách rồi tách bằng split
Đáp án đúng: B

Một job đổi tên ảnh theo mã sản phẩm phát hiện hai ảnh khác nhau cùng tạo ra một tên đích. Quy tắc kiểm tra nào cần có trước khi thực thi?
A. Phát hiện collision và yêu cầu quy tắc giải quyết rõ ràng
B. Ghi đè tệp đích mới nhất để giữ dữ liệu vừa xử lý xong
C. Bỏ qua bước kiểm tra vì hệ điều hành đã có bộ xử lý lỗi
D. Thêm hậu tố ngẫu nhiên mà không lưu mapping để tra cứu
Đáp án đúng: A

Một batch xử lý nhiều nghìn tệp cần truy vết tệp nào thành công, thất bại, mất bao lâu và thuộc lần chạy nào. Thiết kế nhật ký nào hữu ích?
A. Chỉ in một dòng tổng kết sau cùng mà không nêu tệp lỗi
B. Ghi toàn bộ nội dung mỗi tệp vào log cho đủ thông tin
C. Ghi run ID, file ID, trạng thái và lỗi bằng trường có cấu trúc
D. Chỉ ghi tên exception cuối cùng rồi xóa các log trước đó
Đáp án đúng: C

Một tác vụ xử lý một trăm file, trong đó ba file bị lỗi định dạng nhưng các file hợp lệ vẫn nên được tiếp tục. Cách tổ chức lỗi nào phù hợp?
A. Dừng ngay toàn bộ batch ở lỗi đầu tiên không phân biệt loại
B. Ghi lỗi theo từng tệp, tiếp tục phần độc lập và tổng hợp cuối
C. Tự sửa tệp hỏng bằng giá trị rỗng rồi báo toàn bộ thành công
D. Chạy lại tất cả file đã thành công khi gặp bất kỳ lỗi nhỏ nào
Đáp án đúng: B

Job tạo báo cáo bị ngắt sau khi xử lý sáu nghìn trên mười nghìn bản ghi, và lần chạy kế cần tiếp tục an toàn. Thiết kế checkpoint nào hữu ích?
A. Lưu số dòng cuối cùng mà không gắn với tệp đầu vào cụ thể
B. Lưu thời điểm bắt đầu rồi đoán các bản ghi chưa xử lý xong
C. Lưu mọi kết quả trong biến toàn cục của tiến trình đang chạy
D. Lưu khóa bản ghi, phiên bản input và trạng thái đã commit
Đáp án đúng: D

Một script gọi API bên ngoài bị treo lâu khi máy chủ không phản hồi, khiến lịch chạy chồng sang lần kế tiếp. Cấu hình HTTP nào cần có?
A. Tăng timeout vô hạn để mỗi request chắc chắn hoàn tất
B. Chỉ kiểm tra kích thước JSON sau khi server đã phản hồi
C. Bỏ phần ghi log để HTTP request có thêm thời gian xử lý
D. Thiết lập timeout rõ ràng và xử lý lỗi khi hết thời hạn
Đáp án đúng: D

Một job POST tạo đơn hàng gặp lỗi kết nối sau khi gửi request, nhưng không biết server đã xử lý hay chưa. Cách retry nào giảm nguy cơ tạo đơn trùng?
A. Retry mọi POST ngay lập tức vì lỗi mạng nghĩa là chưa ghi
B. Dùng idempotency key và đối chiếu kết quả phía server
C. Chỉ tăng số lần retry và không thay đổi hợp đồng API
D. Chuyển mọi POST sang GET để proxy có thể cache kết quả
Đáp án đúng: B

Một API trả HTTP 429 và header Retry-After khi batch vượt giới hạn tốc độ. Cách phục hồi nào phù hợp?
A. Gửi nhiều request song song để tận dụng thời gian còn lại
B. Lặp lại request ngay vì 429 chứng tỏ server vẫn đang chạy
C. Tôn trọng Retry-After và áp giới hạn retry có backoff
D. Bỏ toàn bộ dữ liệu còn lại và đánh dấu batch đã thành công
Đáp án đúng: C

Một script cần gọi API nội bộ nhưng token đang bị viết thẳng vào mã nguồn và xuất hiện trong git. Cách tổ chức bí mật nào đúng?
A. Đọc token từ kho bí mật hoặc môi trường được kiểm soát
B. Mã hóa token bằng Base64 rồi tiếp tục đưa vào repository
C. Đặt token trong chú thích code vì chú thích không thực thi
D. Ghi token ra log một lần để người vận hành dễ kiểm chứng
Đáp án đúng: A

Một API danh sách trả dữ liệu theo cursor nhưng script chỉ đọc trang đầu nên báo cáo thiếu bản ghi. Cách duyệt nào đúng?
A. Lặp theo cursor trả về đến hết, chống lặp trang khi có lỗi
B. Gọi lại cùng URL trang đầu cho tới khi số bản ghi tăng đủ
C. Suy cursor kế tiếp bằng cách cộng một vào chỉ số dòng cuối
D. Bỏ qua cursor vì server sẽ tự nối tất cả trang trong JSON
Đáp án đúng: A

Một job gửi cùng payload cập nhật cho hệ thống đối tác sau khi timeout và vô tình tạo hai giao dịch. Biện pháp nào xử lý ở ranh giới API?
A. Gửi mỗi lần dưới tên tệp khác để hệ thống nhận không trùng
B. Chỉ ghi log thành công ở client mà không đối chiếu server
C. Đặt sleep giữa các lần gửi mà không đổi định danh nghiệp vụ
D. Gắn định danh thao tác ổn định và hỗ trợ kiểm tra kết quả
Đáp án đúng: D

Một batch đồng thời gọi hàng trăm request tới API đối tác, khiến 429 tăng mạnh dù tổng số request không đổi. Bạn nên điều chỉnh cơ chế chạy nào?
A. Tạo thêm worker để các lượt lỗi được phát hiện sớm hơn
B. Bỏ timeout để mọi request có thể chiếm kết nối lâu hơn
C. Giới hạn concurrency và tốc độ gửi theo quota của API
D. Chia request thành nhiều process nhưng không đặt giới hạn
Đáp án đúng: C

Một quy trình báo cáo chạy mỗi ngày lúc 8 giờ địa phương, nhưng server đặt UTC và lịch bị lệch vào một số thời điểm. Cách định lịch nào an toàn?
A. Cộng cứng 7 giờ vào mọi timestamp không xét lịch hệ thống
B. Chỉ định timezone và quy tắc chuyển đổi thời điểm rõ ràng
C. Dùng thời gian sửa đổi file mới nhất làm thời điểm chạy job
D. Chạy mỗi 24 giờ kể từ lần chạy đầu thay vì theo lịch ngày
Đáp án đúng: B

Cron khởi động lượt mới khi lượt trước còn đang tạo báo cáo, khiến hai tiến trình cùng ghi một tệp. Cách tránh chạy chồng nào phù hợp?
A. Đổi tên script mỗi lần bắt đầu để tiến trình không xung đột
B. Giảm số dòng log để lượt trước hoàn tất nhanh hơn bình thường
C. Dùng lock hoặc lease có thời hạn và chính sách bỏ qua lượt
D. Tạo thêm output phụ trong khi hai job cùng sửa file nguồn
Đáp án đúng: C

Một quy trình mỗi sáng gồm tải dữ liệu, kiểm tra, tạo báo cáo và gửi email; email đã gửi dù bước kiểm tra dữ liệu thất bại. Bạn tổ chức phụ thuộc tác vụ thế nào?
A. Chạy tất cả tác vụ song song để giảm thời gian hoàn thành
B. Gửi email trước khi tạo báo cáo rồi đính kèm sau khi xong
C. Bỏ trạng thái thành công, chỉ dựa vào tên tệp đã được tạo
D. Chỉ thực hiện bước sau khi điều kiện bước trước đã đạt
Đáp án đúng: D

Một nguồn CSV bắt đầu thêm cột mới và đổi tên cột quan trọng, nhưng script vẫn đọc theo vị trí cột cũ và tạo số liệu sai. Cách kiểm tra đầu vào nào cần có?
A. Xác minh schema, tên cột và kiểu dữ liệu trước xử lý
B. Bỏ hàng tiêu đề và luôn đọc cột theo vị trí cố định
C. Chuyển mọi cột thành chuỗi rỗng nếu không thể ép kiểu
D. Bỏ qua mọi cột mới mà không cần đối chiếu cột bắt buộc
Đáp án đúng: A

Một script báo xử lý thành công một nghìn giao dịch nhưng file báo cáo chỉ có chín trăm tám mươi bản ghi. Kiểm tra nào giúp phát hiện thất thoát?
A. Chỉ so sánh dung lượng tệp đầu vào và đầu ra theo byte
B. Đối chiếu số lượng, khóa định danh và tổng theo quy tắc
C. Chỉ xem file báo cáo có mở bằng Excel được hay không
D. Tính thời gian xử lý trung bình để phát hiện bản ghi thiếu
Đáp án đúng: B

Một script ghi báo cáo Excel vào workbook mẫu có công thức, định dạng và sheet hướng dẫn. Phương pháp nào bảo toàn cấu trúc tốt hơn?
A. Mở workbook mẫu, cập nhật đúng ô và xác minh sheet còn lại
B. Tạo workbook mới rồi chỉ ghi các giá trị nhìn thấy từ mẫu
C. Chuyển tất cả sheet thành CSV rồi đóng gói trở lại tệp xlsx
D. Ghi trực tiếp các byte CSV vào tập tin có phần mở rộng xlsx
Đáp án đúng: A

Một script openpyxl đọc workbook với data_only=True và nhận giá trị công thức cũ sau khi cập nhật dữ liệu nguồn. Nhận định nào đúng?
A. openpyxl luôn tính lại mọi công thức ngay sau khi save file
B. Thuộc tính data_only tự động tạo kết quả mới theo thời gian
C. Mọi công thức sẽ được tính lại khi Python đọc các ô liên quan
D. data_only đọc giá trị cache; cần bộ tính toán để cập nhật
Đáp án đúng: D

Một job tạo Excel hàng triệu dòng gặp lỗi bộ nhớ vì tích lũy mọi ô trước khi ghi. Chiến lược nào thích hợp?
A. Tạo thêm bản sao DataFrame ở từng bước để dễ so sánh
B. Dùng chế độ ghi tuần tự và chia dữ liệu theo giới hạn sheet
C. Giữ tất cả dữ liệu trong một list rồi mới mở workbook
D. Chuyển mọi số sang chuỗi để giảm chi phí cấp phát tạm thời
Đáp án đúng: B

Một báo cáo xlsx có biểu đồ, định dạng và macro cần giữ, nhưng script ghi lại bằng thư viện không hỗ trợ đầy đủ cấu phần đó. Bạn lựa chọn gì?
A. Bỏ toàn bộ macro vì file vẫn mở được trên máy người nhận
B. Chuyển workbook sang JSON rồi đổi lại đuôi xlsx khi gửi
C. Xác minh hỗ trợ tính năng, giữ bản gốc và test sau khi lưu
D. Chỉ kiểm tra các ô dữ liệu rồi bỏ qua mất mát thành phần khác
Đáp án đúng: C

Một báo cáo Word cần tạo các bảng dữ liệu từ Python với tiêu đề, hàng lặp và nội dung tiếng Việt. Cách làm nào dễ bảo trì?
A. Nối các đoạn XML của DOCX bằng chuỗi thuần rồi lưu trực tiếp
B. Tạo DOCX từ template, điền bảng và kiểm tra bản render cuối
C. Dùng CSV làm tài liệu cuối vì Word tự nhận cấu trúc bảng
D. Chỉ ghi text thuần mà không cần xác minh bố cục và font
Đáp án đúng: B

Một mẫu Word có placeholder được chia thành nhiều run vì định dạng khác nhau, khiến replace trên một run không tìm thấy từ khóa. Bạn xử lý thế nào?
A. Thay thế ở cấp đoạn với ánh xạ run và bảo toàn style cần thiết
B. Bỏ qua các placeholder nếu chúng xuất hiện dưới dạng run lẻ
C. Chỉ tìm placeholder trong tên file vì run không ảnh hưởng
D. Xóa tất cả định dạng của template rồi thay text ở tài liệu mới
Đáp án đúng: A

Một batch PDF cần lấy bảng số liệu từ tài liệu gồm cả trang văn bản số và trang scan ảnh. Cách phân luồng nào phù hợp?
A. Chỉ dùng regex trên bytes của tệp cho cả trang văn bản và ảnh
B. Trích xuất text trực tiếp khi có; OCR có chọn lọc cho trang scan
C. Luôn OCR toàn bộ file dù đã có text layer để chắc chắn đầy đủ
D. Bỏ qua trang scan vì PDF không thể chứa dữ liệu dạng ảnh
Đáp án đúng: B

Một chương trình gặp PDF được bảo vệ mật khẩu và thư viện trích xuất không mở được tài liệu. Cách xử lý nào đúng?
A. Xác định trạng thái mã hóa và yêu cầu quyền hoặc mật khẩu hợp lệ
B. Chuyển phần mở rộng sang txt rồi đọc trực tiếp các byte bên trong
C. Bỏ qua cảnh báo và coi tài liệu là PDF rỗng để xuất báo cáo
D. Tự động ghi password đoán được vào log để thử lại lần sau
Đáp án đúng: A

Một báo cáo PDF có bảng kéo qua nhiều trang nhưng script chỉ đọc trang đầu, khiến các dòng tổng kết thiếu. Cách xác minh phạm vi nào phù hợp?
A. Dùng tên file suy ra số trang thay vì đọc metadata tài liệu
B. Chỉ lấy phần văn bản đứng trước dấu xuống dòng đầu tiên
C. Ghép mọi chữ số theo thứ tự mà không giữ thông tin trang
D. Duyệt từng trang và đối chiếu bảng, tiêu đề cùng hàng tiếp
Đáp án đúng: D

Một batch đổi tên hàng nghìn file đã chạy được một nửa thì phát hiện mapping sai. Thiết kế hoàn tác nào hữu ích?
A. Chỉ nhớ file đổi cuối cùng vì các file khác dễ suy từ thư mục
B. Xóa tất cả file đích rồi tải lại nội dung nếu có thể
C. Lưu manifest nguồn-đích và kiểm tra xung đột trước rollback
D. Đổi ngược theo thứ tự bất kỳ mà không cần ghi lại trạng thái
Đáp án đúng: C

Một job dọn dẹp thư mục phải loại file không hợp lệ nhưng đôi khi quy tắc lọc bị cấu hình nhầm. Hành vi nào giảm rủi ro mất dữ liệu?
A. Xóa vĩnh viễn ngay khi regex khớp vì thao tác có thể chạy lại
B. Chuyển file nghi vấn sang khu cách ly có nhật ký và TTL
C. Ghi đè file bằng nội dung trống để chứng minh đã được xử lý
D. Đổi tên hàng loạt mà không cần kế hoạch hoặc xác nhận trước
Đáp án đúng: B

Một báo cáo chạy lại từ cùng bộ dữ liệu nhưng kết quả khác vì thứ tự dòng và tên tệp phụ thuộc thời điểm chạy. Biện pháp nào cải thiện tính tái lập?
A. Thêm timestamp ngẫu nhiên vào mọi ô dữ liệu được xuất
B. Duyệt dữ liệu theo thứ tự filesystem và giữ tên file bất kỳ
C. Sắp xếp theo khóa ổn định và tách metadata thời gian chạy
D. Giảm mức logging để báo cáo có ít trường dữ liệu hơn
Đáp án đúng: C

Một job gọi API cần log để chẩn đoán lỗi nhưng token và dữ liệu khách hàng xuất hiện trong thông báo lỗi. Chính sách logging nào phù hợp?
A. Ghi toàn bộ request raw để người vận hành có đủ bí mật đối chiếu
B. Chuyển token từ header sang query string rồi ghi như bình thường
C. Chỉ tắt log thành công, giữ nguyên body chứa thông tin nhạy cảm
D. Che token và trường nhạy cảm, giữ request ID cùng mã lỗi
Đáp án đúng: D

Một script xử lý thư mục theo lô có test chỉ chạy trên thư mục thật của người lập trình, nên không phát hiện lỗi ghi đè và chạy lại. Thiết kế kiểm thử nào phù hợp?
A. Dùng thư mục tạm, fixture lỗi và chạy lại để kiểm tra idempotence
B. Chỉ chạy script bằng tay rồi dựa vào số file mà mắt nhìn thấy
C. Bỏ các test lỗi vì batch thường chạy thành công ở máy chính
D. Chỉ mock mọi thao tác file mà không kiểm tra kết quả ghi thực
Đáp án đúng: A

Một script được bàn giao cho đồng nghiệp nhưng chỉ chạy trên máy tác giả vì thiếu dependency và cấu hình được giữ trong biến cá nhân. Bạn chuẩn bị phát hành thế nào?
A. Chép nguyên thư mục site-packages của máy tác giả sang nơi mới
B. Giữ phiên bản Python tùy ý và chỉ mô tả cách chạy bằng lời
C. Đóng gói mã, khóa dependency và mẫu cấu hình không chứa bí mật
D. Gửi các file đầu ra mẫu thay vì cung cấp chương trình thực tế
Đáp án đúng: C

Một quy trình tự động chạy hàng đêm cần bàn giao cho đội vận hành, có thể chạy lại, hoàn tác và xử lý lỗi mà không cần người viết mã. Tài liệu nào cần có?
A. Chỉ liệt kê tên file Python và số dòng mã trong repository
B. Chỉ hướng dẫn cài Python nhưng không nêu điểm kiểm tra kết quả
C. Chỉ viết tóm tắt mục tiêu dự án, bỏ qua quy trình ứng cứu
D. Runbook về input/output, lịch chạy, cảnh báo, resume và rollback
Đáp án đúng: D

