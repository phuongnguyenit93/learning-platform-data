Một phòng kế toán muốn thay thao tác sao chép dữ liệu thủ công hằng ngày bằng Python, nhưng mỗi người đang làm theo một quy trình hơi khác; bạn sẽ khám phá quy tắc nghiệp vụ và tiêu chí thành công trước khi viết script như thế nào?
Một công cụ tự động hóa phải chạy được trên laptop và máy chủ CI, nhưng hiện chứa đường dẫn tuyệt đối của tác giả; bạn sẽ thiết kế cách nhận đường dẫn đầu vào và cấu hình theo môi trường ra sao?
Một script có ba bước nhập dữ liệu, làm sạch và xuất báo cáo, nhưng một bước lỗi khiến người vận hành phải chạy lại tất cả; bạn sẽ thiết kế ranh giới từng bước và đầu ra trung gian như thế nào?
Một nghiệp vụ ban đầu chỉ xử lý vài chục tệp nhưng tăng lên hàng trăm nghìn tệp mỗi đêm, khiến một script đơn giản không còn đáp ứng; bạn sẽ xác định những nút thắt và tiêu chí mở rộng ra sao?
Một nhân viên chỉ cần chạy lệnh để tổng hợp báo cáo tháng, nhưng script buộc sửa biến trong source mỗi lần; bạn sẽ thiết kế giao diện dòng lệnh bằng argparse hoặc công cụ tương đương như thế nào?
Một CLI nhận cả ngày bắt đầu, ngày kết thúc và đường dẫn xuất, nhưng người dùng truyền sai định dạng hoặc đảo thứ tự ngày; bạn sẽ định nghĩa quy tắc kiểm tra tham số và thông báo lỗi ra sao?
Một chương trình có tùy chọn --dry-run nhưng trong chế độ xem trước vẫn gửi email thật cho khách; bạn sẽ đặt ranh giới giữa mô phỏng và tác dụng phụ để kiểm thử an toàn như thế nào?
Một script thực hiện xóa tệp hàng loạt cần người chạy xác nhận, nhưng được dùng cả trong CI không tương tác; bạn sẽ thiết kế chế độ xác nhận, giới hạn và chính sách từ chối mặc định ra sao?
Một hệ thống phải nhận cấu hình từ file, biến môi trường và tham số CLI cùng lúc, khiến giá trị thực tế khó dự đoán; bạn sẽ định nghĩa thứ tự ưu tiên và cách hiển thị cấu hình hiệu lực thế nào?
Một ứng dụng dùng file YAML cấu hình công việc nhưng vô tình ghi cả token API vào Git, khiến lịch sử repository lưu bí mật; bạn sẽ thiết kế phân tách cấu hình và secret như thế nào?
Một CLI dự kiến được gọi từ shell script cần trả mã thoát khác nhau cho lỗi nhập liệu, lỗi mạng và thành công; bạn sẽ xác định hợp đồng exit code có ích cho hệ thống điều phối ra sao?
Một chương trình in cả kết quả JSON và log tiến độ lên stdout, khiến hệ thống kế tiếp không parse được; bạn sẽ phân chia stdout, stderr và định dạng đầu ra cho giao tiếp máy-máy thế nào?
Một nhóm muốn cài công cụ tự động hóa như lệnh riêng thay vì chạy python script.py, nhưng cấu trúc package chưa hỗ trợ; bạn sẽ thiết kế entry point và cách phân phối lệnh như thế nào?
Một dự án dùng thư viện Excel, PDF và HTTP với nhiều phiên bản trên máy khác nhau, khiến kết quả xử lý lệch; bạn sẽ chọn cách quản lý môi trường, khóa phụ thuộc và tái lập cài đặt ra sao?
Một script chạy đúng trên Python mới ở máy phát triển nhưng máy chủ chỉ có phiên bản cũ, khiến cú pháp và API không tương thích; bạn sẽ quản lý phiên bản Python tối thiểu và ma trận kiểm thử ra sao?
Một bộ xử lý văn bản đọc file UTF-8 trên Linux nhưng thất bại với file Windows chứa BOM và ký tự tiếng Việt; bạn sẽ thiết kế phát hiện mã hóa, chuẩn hóa dữ liệu và báo lỗi ra sao?
Một lệnh xử lý đường dẫn có dấu cách và ký tự Unicode hoạt động trên máy này nhưng lỗi ở máy khác; bạn sẽ kiểm tra lựa chọn pathlib và cách truyền tham số cho hệ điều hành như thế nào?
Một công cụ gom các file CSV theo glob nhưng vô tình duyệt luôn thư mục output nằm dưới thư mục input, khiến lần chạy sau nhân đôi kết quả; bạn sẽ thiết kế quy tắc phát hiện file nguồn ra sao?
Một job quét thư mục theo đệ quy và gặp symbolic link trỏ ngược lên thư mục cha, làm thao tác lặp không kết thúc; bạn sẽ kiểm soát traversal và nhận diện đường dẫn thế nào?
Một quy trình đổi tên hàng nghìn ảnh theo ngày chụp nhưng nhiều ảnh có cùng timestamp, khiến tên đích trùng; bạn sẽ xây chiến lược ánh xạ tên và xử lý xung đột như thế nào?
Một script xóa file tạm theo đuôi mở rộng nhưng chọn nhầm toàn bộ thư mục chia sẻ vì thiếu kiểm tra gốc đường dẫn; bạn sẽ thiết kế giới hạn phạm vi thao tác và kiểm tra trước xóa ra sao?
Một pipeline xử lý file trong thư mục mạng nơi dữ liệu có thể bị người khác cập nhật giữa chừng, khiến kết quả không nhất quán; bạn sẽ xác định ảnh chụp đầu vào hoặc kiểm tra thay đổi như thế nào?
Một chức năng sao chép dữ liệu sang kho lưu trữ bị ngắt giữa chừng, để lại một file đích chỉ ghi được nửa nội dung; bạn sẽ thiết kế ghi tạm và chuyển tên nguyên tử như thế nào?
Một script tạo báo cáo ghi trực tiếp lên file kết quả của hôm trước và gặp exception giữa lúc ghi, khiến cả bản cũ lẫn bản mới không dùng được; bạn sẽ bảo vệ đầu ra và phiên bản báo cáo ra sao?
Một chương trình cần xử lý file 20 GB nhưng đọc toàn bộ bằng read_bytes khiến máy cạn bộ nhớ; bạn sẽ thiết kế đọc theo luồng và điều khiển kích thước bộ đệm như thế nào?
Một job xử lý hơn một triệu dòng CSV nhưng dùng list lưu mọi bản ghi trước khi lọc, khiến RAM tăng liên tục; bạn sẽ cân nhắc iterator, generator và xử lý theo khối ra sao?
Một tệp đầu vào đang được đồng bộ từ ứng dụng khác nhưng job tự động đọc ngay khi vừa nhìn thấy, khiến dữ liệu thiếu; bạn sẽ xác định tín hiệu file đã hoàn tất và thời điểm bắt đầu xử lý thế nào?
Một chương trình tìm các file cần chạy theo thời gian sửa đổi, nhưng đồng hồ của nguồn chia sẻ lệch và vài file cũ bị bỏ sót; bạn sẽ thiết kế checkpoint đáng tin hơn metadata thời gian ra sao?
Một job tải xuống file từ API rồi kiểm tra tên file nhưng không kiểm tra nội dung, dẫn đến xử lý nhầm trang lỗi HTML thành CSV; bạn sẽ xác minh định dạng, kích thước và tính toàn vẹn ra sao?
Một script nhận zip của đối tác và giải nén tự động, nhưng tên file trong archive có đoạn đường dẫn đi ra ngoài thư mục đích; bạn sẽ bảo vệ ranh giới đường dẫn khi giải nén như thế nào?
Một quy trình xử lý hàng loạt có tệp bị hỏng giữa nhiều tệp hợp lệ, nhưng hiện dừng toàn bộ ở lỗi đầu tiên; bạn sẽ phân loại lỗi có thể bỏ qua và lỗi cần dừng như thế nào?
Một chương trình đọc CSV do nhiều đơn vị gửi, nhưng dấu phân cách và dấu thập phân khác nhau, khiến số tiền bị parse sai; bạn sẽ nhận diện dialect và quy chuẩn hóa dữ liệu như thế nào?
Một file CSV có cột mô tả chứa dấu xuống dòng trong chuỗi được trích dẫn, làm script tách mỗi dòng vật lý thành một bản ghi; bạn sẽ thiết kế parser và bộ test dữ liệu biên ra sao?
Một job ghép nhiều CSV có cột tên tương tự nhưng thứ tự khác nhau, khiến dữ liệu chuyển sang cột sai; bạn sẽ xác định schema chuẩn và ánh xạ cột như thế nào?
Một bộ lọc dữ liệu thấy cùng mã đơn hàng ở hai nguồn với thời điểm cập nhật khác nhau, khiến báo cáo bị đếm trùng; bạn sẽ xác định khóa định danh và quy tắc hợp nhất bản ghi ra sao?
Một hàm làm sạch tự động sửa số điện thoại bắt đầu bằng số không thành số nguyên và làm mất số đầu, gây sai dữ liệu liên hệ; bạn sẽ chọn kiểu dữ liệu và quy tắc kiểm tra như thế nào?
Một pipeline nhận ngày tháng ở cả dạng ngày/tháng/năm và tháng/ngày/năm, khiến một số bản ghi được hiểu sai nhưng không báo lỗi; bạn sẽ thiết kế kiểm tra mơ hồ và từ chối dữ liệu ra sao?
Một chương trình tự động chuẩn hóa tên khách hàng bằng cách viết hoa toàn bộ, nhưng làm sai chữ có dấu và tên đặc biệt; bạn sẽ kiểm tra quy tắc Unicode và bảo toàn dữ liệu gốc như thế nào?
Một tệp Excel có cột tiền ở định dạng hiển thị tiền tệ nhưng giá trị thực lưu kiểu khác, khiến tổng tiền sau chuyển đổi sai; bạn sẽ phân biệt giá trị ô và định dạng trình bày như thế nào?
Một báo cáo có công thức Excel nhưng thư viện Python chỉ đọc công thức hoặc giá trị cache cũ tùy chế độ, khiến kết quả không như mong đợi; bạn sẽ kiểm tra cơ chế tính toán lại ra sao?
Một pipeline dùng openpyxl để sửa workbook có macro, nhưng file phát hành sau đó làm mất chức năng VBA; bạn sẽ đánh giá loại workbook, cách mở/lưu và khả năng bảo toàn macro ra sao?
Một báo cáo Excel có nhiều sheet với tên được sinh từ tên phòng ban, nhưng vài tên dài hoặc chứa ký tự không hợp lệ khiến ghi lỗi; bạn sẽ thiết kế quy tắc chuẩn hóa tên sheet ra sao?
Một chương trình ghi hàng trăm nghìn dòng vào workbook và tiêu tốn RAM tăng vọt, trong khi báo cáo chỉ cần xuất theo thứ tự; bạn sẽ cân nhắc chế độ ghi tuần tự và giới hạn định dạng thế nào?
Một job gộp nhiều workbook thành bảng tổng hợp nhưng một file có merged cells khiến cột tiêu đề rỗng ở một số dòng; bạn sẽ xử lý cấu trúc ô hợp nhất và tiêu đề chuẩn ra sao?
Một đối tác gửi Excel trong đó mã bưu chính chứa số không đầu và kiểu ô khác nhau giữa các sheet, khiến báo cáo sai; bạn sẽ định nghĩa schema nhập và kiểm tra kiểu từng cột như thế nào?
Một file Excel chứa công thức người dùng cung cấp và nhóm muốn xuất thêm dữ liệu vào workbook mà không chạy mã độc; bạn sẽ đánh giá vùng tin cậy và các thành phần workbook ra sao?
Một hệ thống xuất CSV cho người dùng mở bằng Excel, nhưng tên khách hàng bắt đầu bằng dấu bằng và có thể bị diễn giải thành công thức; bạn sẽ kiểm soát CSV formula injection thế nào?
Một báo cáo hàng tháng cần đánh dấu dòng sai quy tắc bằng màu sắc nhưng không được làm mất khả năng đọc bởi phần mềm khác; bạn sẽ thiết kế lớp trình bày và dữ liệu thô như thế nào?
Một script điền template Excel có số lượng dòng thay đổi, khiến ô tổng kết và tham chiếu công thức trỏ sai sau khi thêm dòng; bạn sẽ kiểm tra vùng dữ liệu và công thức ra sao?
Một quy trình dựa vào bảng pivot có sẵn trong file Excel nhưng thư viện Python không tái tính đầy đủ mọi thành phần đó; bạn sẽ xác định ranh giới hỗ trợ và cách kiểm thử output như thế nào?
Một báo cáo xuất ra nhiều sheet nhưng kiểm tra chỉ xác nhận file tồn tại, không phát hiện sheet thiếu và tổng tiền lệch; bạn sẽ thiết kế bước đối soát tự động nào trước bàn giao như thế nào?
Một file Excel nhập có nhiều hàng ẩn và bộ lọc đang bật, nhưng job lại xử lý cả các hàng người dùng không nhìn thấy; bạn sẽ xác định hợp đồng chọn bản ghi nào như thế nào?
Một job phân loại dữ liệu theo chi nhánh từ Excel nhưng tên chi nhánh có dấu cách và cách viết không nhất quán; bạn sẽ chuẩn hóa khóa nhóm và lưu bằng chứng biến đổi ra sao?
Một quy trình tạo file Word từ thông tin khách hàng nhưng phần placeholder trong template bị tách thành nhiều run, khiến thay thế chuỗi đơn giản thất bại; bạn sẽ kiểm tra cấu trúc tài liệu như thế nào?
Một ứng dụng tạo hợp đồng Word theo mẫu nhưng sau khi điền tên dài, bảng và phần ký bị đẩy sang trang khác; bạn sẽ xây kiểm thử nội dung và bố cục trước phát hành như thế nào?
Một job điền bảng Word với số dòng động, nhưng hàng tiêu đề không được lặp khi bảng qua trang và người đọc khó theo dõi; bạn sẽ thiết kế và kiểm tra mẫu bảng ra sao?
Một template Word có header, footer và nhiều section khác nhau, nhưng script chỉ thay dữ liệu phần body rồi bỏ sót mã hợp đồng ở header; bạn sẽ rà phạm vi thành phần tài liệu ra sao?
Một quy trình xuất báo cáo Word dùng cùng hình logo cho hàng trăm hồ sơ, nhưng kích thước ảnh không đồng nhất và file tăng lớn; bạn sẽ quản lý tài nguyên ảnh và bố cục thế nào?
Một tài liệu Word được sinh tự động có mục lục và trường tham chiếu, nhưng ứng dụng đọc không cập nhật ngay các field; bạn sẽ xác định giới hạn cập nhật trường và bước xác minh ra sao?
Một file docx template chứa comment và tracked changes, nhưng nhóm muốn tạo tài liệu sạch cho khách; bạn sẽ xác định chính sách giữ hoặc loại bỏ thông tin biên tập như thế nào?
Một báo cáo có cả tiếng Việt, tiếng Anh và ký tự đặc biệt, nhưng phông chữ ở máy người nhận khác làm bố cục Word biến dạng; bạn sẽ chọn cách quản lý style và kiểm tra môi trường thế nào?
Một job cần kết hợp dữ liệu từ Excel vào nhiều trang Word nhưng chưa xác định nguồn sự thật khi số liệu hai bên không khớp; bạn sẽ xây quy tắc đối chiếu và ghi nhận sai lệch ra sao?
Một script chuyển Word sang PDF bằng ứng dụng văn phòng trên máy chủ, nhưng máy chạy lịch không có ứng dụng tương ứng; bạn sẽ thiết kế dependency và kiểm tra điều kiện chuyển đổi thế nào?
Một hóa đơn PDF có văn bản chọn được nên script trích xuất thành công, nhưng thứ tự cột bị đảo khi đọc theo dòng; bạn sẽ đánh giá bố cục PDF và cách khôi phục cấu trúc bảng ra sao?
Một bộ chứng từ PDF là ảnh scan nên công cụ trích xuất text trả rỗng, nhưng nhóm tưởng file không có dữ liệu; bạn sẽ xác định khi nào cần OCR và cách đánh giá độ tin cậy thế nào?
Một job trích số tiền từ PDF nhưng cùng văn bản xuất hiện trong phần ghi chú và phần tổng kết, khiến regex chọn sai; bạn sẽ kết hợp ngữ cảnh trang, vùng và kiểm tra dữ liệu ra sao?
Một thư viện PDF nhận file có mật khẩu và thất bại khi chạy đêm, nhưng chưa có quy trình quản lý mật khẩu hợp lệ; bạn sẽ phân loại đầu vào cần giải mã và cách nhận secret an toàn ra sao?
Một batch xử lý nhiều PDF có trang xoay hoặc kích thước khác nhau, khiến kết quả trích xuất sai vị trí; bạn sẽ kiểm tra phép biến đổi tọa độ và trang bất thường như thế nào?
Một báo cáo tổng hợp phải gắn từng giá trị đã trích từ PDF với file và số trang gốc để kiểm toán, nhưng hiện chỉ lưu giá trị cuối; bạn sẽ thiết kế dữ liệu provenance ra sao?
Một thư mục chứa PDF có bảng trải qua nhiều trang và hàng tiêu đề lặp, khiến job ghép kết quả thành các dòng trùng; bạn sẽ nhận diện ranh giới bảng và dòng tiếp nối như thế nào?
Một tổ chức cần che thông tin cá nhân trước khi gửi PDF ra ngoài, nhưng thao tác chỉ vẽ hộp đen lên trang mà text vẫn trích xuất được; bạn sẽ xác minh kết quả redaction thực sự ra sao?
Một pipeline chuyển trang PDF thành ảnh để phân tích nhưng độ phân giải quá thấp làm số liệu dễ đọc nhầm, còn độ phân giải cao làm bộ nhớ tăng; bạn sẽ xây tiêu chí render và đo chất lượng ra sao?
Một script gom nhiều PDF thành một file duy nhất nhưng đầu ra có trang thiếu, sai thứ tự và metadata cũ; bạn sẽ thiết kế manifest và kiểm tra cấu trúc file hợp nhất như thế nào?
Một công cụ đọc văn bản từ PDF nhiều cột nhưng thuật toán nối các từ theo tọa độ không phù hợp, khiến câu bị trộn; bạn sẽ chọn chiến lược xác minh văn bản trên các layout khác nhau ra sao?
Một job xuất PDF từ dữ liệu bảng tính có yêu cầu trình bày giống mẫu pháp lý, nhưng kết quả khác tùy trình chuyển đổi; bạn sẽ thiết kế so sánh hình ảnh và quy tắc chấp nhận như thế nào?
Một dịch vụ tải dữ liệu từ REST API bằng requests nhưng gọi không đặt timeout, khiến lịch chạy đôi khi treo đến sáng hôm sau; bạn sẽ thiết kế timeout và giới hạn tổng thời gian như thế nào?
Một API nội bộ trả dữ liệu theo trang nhưng script chỉ lấy trang đầu tiên và báo hoàn thành, làm báo cáo thiếu hàng nghìn bản ghi; bạn sẽ xác định điều kiện dừng phân trang ra sao?
Một API dùng cursor cho trang tiếp theo, nhưng job lưu lại cursor từ phiên trước và bỏ sót dữ liệu mới; bạn sẽ quản lý checkpoint theo phiên và thời điểm truy vấn như thế nào?
Một dịch vụ đối tác giới hạn 100 yêu cầu mỗi phút và trả HTTP 429, nhưng script thử lại liên tục làm bị khóa lâu hơn; bạn sẽ phối hợp rate limiting, Retry-After và backoff ra sao?
Một job gọi API qua nhiều endpoint mà một endpoint trả HTTP 500 thoáng qua, khiến pipeline ngừng ngay lập tức; bạn sẽ xác định retry policy và phân biệt lỗi tạm thời như thế nào?
Một script tự động gửi POST tạo hóa đơn, bị mất kết nối sau khi server xử lý nhưng trước lúc client nhận phản hồi; bạn sẽ thiết kế chống gửi trùng và khóa idempotency ra sao?
Một tác vụ gọi API cập nhật dữ liệu với PUT và PATCH nhưng nhóm dùng cùng payload cho cả hai, dẫn tới xóa trường ngoài ý muốn; bạn sẽ kiểm tra hợp đồng và phương pháp cập nhật như thế nào?
Một hệ thống lưu token API trong biến môi trường, nhưng token hết hạn giữa một batch kéo dài nhiều giờ; bạn sẽ thiết kế cơ chế làm mới và khôi phục tác vụ đang chạy ra sao?
Một API trả HTTP 200 cùng body thông báo thất bại nghiệp vụ, nhưng script chỉ xét status code và ghi nhận thành công; bạn sẽ xác thực schema và trạng thái nghiệp vụ ra sao?
Một dịch vụ thay đổi schema JSON và đổi một trường bắt buộc thành tùy chọn, khiến bước ghi Excel lỗi ở một số bản ghi; bạn sẽ quản lý phiên bản schema và dữ liệu thiếu như thế nào?
Một API dùng ngày giờ UTC nhưng file Excel dùng thời gian địa phương, khiến số liệu cuối ngày bị chuyển sang ngày kế tiếp; bạn sẽ xác định timezone và thời điểm quy đổi ra sao?
Một script tải dữ liệu từ API rồi ghi file nhạy cảm vào thư mục công khai để tiện gỡ lỗi, làm dữ liệu bị lộ; bạn sẽ thiết kế quy tắc dữ liệu tạm và phân quyền truy cập như thế nào?
Một job nhận webhook làm tín hiệu kích hoạt nhưng cùng sự kiện được gửi lại nhiều lần khi server đáp chậm, khiến xử lý trùng; bạn sẽ xây cách xác minh và deduplicate sự kiện như thế nào?
Một dịch vụ dùng API có phân trang offset trong lúc nguồn thêm bản ghi liên tục, khiến một số hàng bị đọc lặp hoặc bỏ sót; bạn sẽ chọn snapshot hoặc chiến lược đối soát như thế nào?
Một batch gọi đồng thời hàng trăm API bằng async để tăng tốc nhưng vượt quota và tạo tải lên service đối tác; bạn sẽ giới hạn concurrency và đánh giá throughput như thế nào?
Một script gọi subprocess với tên file do người dùng cung cấp và ghép trực tiếp thành shell command, gây nguy cơ thực thi ngoài ý muốn; bạn sẽ thiết kế truyền argument và giới hạn quyền ra sao?
Một job tự động gọi công cụ ngoài rồi đọc file kết quả mà không kiểm tra exit code, khiến dữ liệu lỗi vẫn được dùng; bạn sẽ xác định hợp đồng thành công của subprocess như thế nào?
Một pipeline lấy danh sách bản ghi từ API và muốn cập nhật vào Excel theo từng đợt, nhưng API thất bại ở giữa làm file chỉ chứa một phần; bạn sẽ chọn mô hình commit đầu ra nào như thế nào?
Một script quét mailbox để tìm file đính kèm cần xử lý, nhưng có nhiều bản gửi lại cùng tên file và khác nội dung; bạn sẽ thiết kế nhận diện phiên bản và nguồn dữ liệu như thế nào?
Một công cụ gửi báo cáo qua email sau khi tạo xong file, nhưng email thất bại và lần chạy lại tạo báo cáo trùng; bạn sẽ tổ chức trạng thái tạo file và trạng thái gửi như thế nào?
Một quy trình định dùng cron chạy mỗi sáng, nhưng chạy thủ công cùng lúc cũng ghi vào một file output; bạn sẽ thiết kế khóa công việc và chính sách tránh chạy chồng ra sao?
Một job chạy theo lịch lúc nửa đêm tại nơi có đổi giờ mùa hè, khiến ngày đó chạy hai lần hoặc không chạy; bạn sẽ mô hình hóa lịch với timezone và chính sách bù lần chạy ra sao?
Một công ty cần chạy báo cáo vào ngày làm việc cuối tháng nhưng chỉ cấu hình lịch mỗi 30 ngày, dẫn đến sai ngày; bạn sẽ thiết kế lịch theo lịch nghiệp vụ và ngày nghỉ như thế nào?
Một lịch chạy trên Windows Task Scheduler thành công khi người dùng đăng nhập nhưng lỗi khi chạy nền vì thư mục hiện tại và quyền khác; bạn sẽ chẩn đoán môi trường thực thi như thế nào?
Một cron job phụ thuộc vào PATH của shell tương tác nên chỉ thất bại trên máy chủ khi chạy lịch, dù chạy lệnh thủ công thì đạt; bạn sẽ thiết kế môi trường và đường dẫn thực thi ra sao?
Một đợt mất điện khiến ba lần chạy hằng ngày bị bỏ lỡ, nhưng khi hệ thống bật lại chỉ có lịch hiện tại được xử lý; bạn sẽ xác định cơ chế backfill và giới hạn bù dữ liệu như thế nào?
Một báo cáo chỉ được chạy khi file đầu vào được chuyển đến đầy đủ, nhưng lịch hiện chỉ dựa vào giờ và thường chạy trước khi upload xong; bạn sẽ xác định dependency giữa tín hiệu file và lịch ra sao?
Một pipeline có ba nguồn dữ liệu đến ở thời điểm khác nhau, nhưng báo cáo phải phản ánh cùng kỳ chốt; bạn sẽ thiết kế watermark và quy tắc chờ nguồn như thế nào?
Một lệnh chạy theo lịch thường vượt thời gian cho phép vào ngày cuối quý, khiến lần sau bắt đầu khi lần trước chưa kết thúc; bạn sẽ đặt timeout và chính sách xử lý backlog như thế nào?
Một script được thiết kế để chạy trên máy cá nhân nhưng chuyển sang container có filesystem tạm và bị mất checkpoint sau restart; bạn sẽ bố trí trạng thái và dữ liệu bền vững ra sao?
Một nhóm muốn chạy nhiều tenant trên cùng một worker nhưng tệp tạm và checkpoint đang dùng tên chung, gây lẫn dữ liệu; bạn sẽ xác định phạm vi cách ly theo tenant như thế nào?
Một batch có 10.000 bản ghi và dừng ở bản ghi 7.000, nhưng checkpoint chỉ lưu số thứ tự dòng trong file có thể bị thay; bạn sẽ thiết kế khóa tiến độ ổn định như thế nào?
Một script ghi checkpoint trước khi thực sự hoàn tất gọi API, khiến lần chạy lại bỏ qua các bản ghi chưa cập nhật; bạn sẽ xác định thời điểm commit trạng thái công việc như thế nào?
Một tác vụ thực hiện hai cập nhật ở hai hệ thống không hỗ trợ giao dịch chung, rồi hệ thống thứ hai thất bại, để lại trạng thái dở dang; bạn sẽ thiết kế bù trừ và đối soát như thế nào?
Một công cụ đánh dấu đã xử lý file bằng cách chuyển nó sang thư mục archive, nhưng thất bại ngay sau khi xuất báo cáo và trước khi chuyển; bạn sẽ thiết kế xử lý idempotent ra sao?
Một job cập nhật hàng loạt tên file nhưng người dùng phát hiện quy tắc đặt tên sai sau khi chạy xong, khiến khó khôi phục; bạn sẽ thiết kế manifest before/after và cơ chế rollback thế nào?
Một chế độ dry-run báo sẽ sửa 5.000 bản ghi, nhưng giữa xem trước và chạy thật nguồn dữ liệu thay đổi, làm kế hoạch không còn đúng; bạn sẽ kiểm tra drift và xác nhận kế hoạch ra sao?
Một script cho phép --force ghi đè kết quả cũ, nhưng người vận hành không thể biết thay đổi nào đã được áp dụng; bạn sẽ thiết kế log tác động và bản sao để hoàn tác như thế nào?
Một quá trình phát hành báo cáo gồm tạo file, kiểm tra số liệu và gửi cho người nhận, nhưng lỗi kiểm tra chỉ xảy ra sau bước gửi; bạn sẽ thiết kế các gate trước tác dụng phụ ra sao?
Một job sửa hàng nghìn dòng Excel nhưng vài bản ghi không hợp lệ, và nhóm phải chọn bỏ qua, cách ly hay dừng toàn bộ; bạn sẽ định nghĩa chính sách lỗi dữ liệu với nghiệp vụ như thế nào?
Một script import khách hàng phát hiện 3% bản ghi thiếu email nhưng vẫn báo hoàn thành mà không có cảnh báo, khiến đội vận hành tưởng đầy đủ; bạn sẽ thiết kế ngưỡng chất lượng dữ liệu ra sao?
Một pipeline có nhiều bước chuyển đổi và kết quả tổng cuối đúng nhưng vài dòng bị gán nhầm mã đơn, khiến khó truy ra nguồn; bạn sẽ thiết kế lineage từng bản ghi như thế nào?
Một hệ thống tự động gộp file của nhiều phòng ban, nhưng mỗi nguồn cập nhật một thời điểm khác nhau và không có version; bạn sẽ định nghĩa báo cáo trạng thái nhất quán ra sao?
Một báo cáo tổng hợp tiền tệ bằng float và bị sai vài xu qua hàng triệu giao dịch, khiến đối soát tài chính thất bại; bạn sẽ chọn mô hình số liệu và quy tắc làm tròn như thế nào?
Một tập đầu vào có giá trị thiếu và chuỗi trắng ở những cột bắt buộc, nhưng mã chỉ kiểm tra None nên không phát hiện; bạn sẽ xây bộ kiểm tra dữ liệu đầu vào như thế nào?
Một chương trình xử lý dữ liệu người dùng phải xóa thông tin cá nhân sau thời hạn lưu trữ, nhưng các file tạm và log vẫn chứa bản sao; bạn sẽ thiết kế vòng đời dữ liệu như thế nào?
Một job chạy ban đêm bị lỗi nhưng chỉ in traceback lên console của phiên không ai theo dõi, khiến đến cuối tuần mới phát hiện; bạn sẽ thiết kế logging và cảnh báo theo mức độ ra sao?
Một tác vụ có hàng nghìn bản ghi và log từng dòng chi tiết khiến file log rất lớn, nhưng khi có lỗi lại không biết bản ghi nào liên quan; bạn sẽ thiết kế log có cấu trúc và sampling thế nào?
Một chuỗi chạy tự động gồm nhiều script khác nhau nhưng log không có mã phiên chạy chung, khiến khó ghép sự kiện khi điều tra; bạn sẽ gắn correlation ID và metadata ra sao?
Một script ghi lại toàn bộ request và response API để debug rồi vô tình chứa access token và số giấy tờ của người dùng; bạn sẽ đặt chính sách che dữ liệu trong log như thế nào?
Một pipeline báo thành công dù vẫn có 27 bản ghi bị bỏ qua vì lỗi định dạng, nhưng hệ thống theo dõi chỉ xem exit code; bạn sẽ phân biệt success, partial success và failure ra sao?
Một job sinh nhiều file báo cáo nhưng không có manifest, khiến người nhận không biết file nào thiếu sau một lần ngắt; bạn sẽ thiết kế danh sách artifact và trạng thái bàn giao như thế nào?
Một báo cáo tháng có số lượng dòng đúng nhưng tổng kiểm soát không khớp với hệ thống nguồn, khiến khó chấp nhận kết quả; bạn sẽ thiết kế bước reconciliation nhiều mức như thế nào?
Một ứng dụng tự động cần phát hiện input giống hệt lần chạy trước và bỏ qua tác vụ không thay đổi, nhưng hash file không bao gồm phiên bản quy tắc xử lý; bạn sẽ thiết kế khóa cache như thế nào?
Một pipeline có thể bị gọi nhiều lần với cùng input, nhưng file đầu ra chứa timestamp hiện tại khiến so sánh kết quả khác nhau; bạn sẽ tăng tính xác định và khả năng tái lập ra sao?
Một nhóm muốn tối ưu một job rất chậm bằng chạy song song, nhưng có vài bước ghi vào cùng workbook và không an toàn khi nhiều process cùng mở; bạn sẽ tìm ranh giới song song như thế nào?
Một tác vụ I/O-bound tải nhiều file qua HTTP nhưng chạy tuần tự quá lâu, trong khi máy có mạng ổn; bạn sẽ đánh giá thread pool, async và giới hạn kết nối như thế nào?
Một job dùng ProcessPoolExecutor cho công việc CPU-bound nhưng thời gian thực tăng vì phải chuyển nhiều object dữ liệu lớn giữa tiến trình; bạn sẽ đo chi phí IPC và chia việc như thế nào?
Một bộ xử lý chuyển tệp rất lớn trong nhiều bước và mỗi bước tạo bản sao nguyên vẹn, làm đầy ổ đĩa tạm; bạn sẽ thiết kế streaming, cleanup và giới hạn dung lượng như thế nào?
Một lệnh gọi API thường treo ở một request cá biệt dù nhiều request khác xử lý nhanh, khiến toàn bộ batch chờ mãi; bạn sẽ kết hợp timeout từng request với deadline toàn job ra sao?
Một nhóm thiết kế retry mọi exception không phân loại, làm lỗi dữ liệu cố định bị thử lại hàng trăm lần; bạn sẽ xây taxonomy lỗi và chính sách retry theo nguyên nhân ra sao?
Một dịch vụ bên ngoài có thời gian hồi phục dài nhưng script liên tục tạo thêm request dù nhận lỗi, khiến cả hai hệ thống quá tải; bạn sẽ thiết kế circuit breaker và điều kiện mở lại ra sao?
Một bài test cho bước xóa tệp đã vô tình xóa dữ liệu thật vì dùng đường dẫn nhập từ môi trường phát triển; bạn sẽ cấu hình sandbox và fixture an toàn như thế nào?
Một test API chỉ dùng mock luôn trả 200 nên không kiểm tra logic phân trang, 429 hay kết nối bị ngắt; bạn sẽ thiết kế test suite từ unit đến integration như thế nào?
Một quy trình sinh Excel được test bằng cách so sánh toàn bộ byte của file xlsx, nhưng metadata và thứ tự zip khiến test flaky; bạn sẽ thiết kế so sánh cấu trúc và nội dung như thế nào?
Một script tạo Word từ template nhưng unit test chỉ kiểm tra placeholder đã biến mất mà không phát hiện bảng bị tràn trang; bạn sẽ thiết kế bước kiểm chứng bố cục như thế nào?
Một pipeline PDF trích xuất được cùng số dòng trên nhiều file, nhưng một số con số bị nối nhầm theo cột; bạn sẽ xây golden dataset và kiểm tra sai lệch nội dung như thế nào?
Một đội định dùng OCR cho mọi PDF để đơn giản hóa pipeline, khiến văn bản vốn trích được chính xác lại bị nhận dạng sai; bạn sẽ quyết định đường trích xuất theo loại đầu vào như thế nào?
Một bản sửa thư viện Python làm đầu ra của job thay đổi ở vài edge case nhưng regression test không có dữ liệu tương ứng; bạn sẽ tổ chức bộ dữ liệu hồi quy như thế nào?
Một pipeline nâng phiên bản pandas hoặc openpyxl rồi xuất hiện cảnh báo mới và sai kiểu dữ liệu ở file cũ; bạn sẽ thiết kế kiểm thử tương thích phụ thuộc trước khi cập nhật ra sao?
Một CLI có --help ngắn nhưng nhân viên mới vẫn không biết dùng tham số nào cho báo cáo tuần, khiến họ chạy sai quy trình; bạn sẽ viết tài liệu sử dụng và ví dụ có kiểm soát ra sao?
Một tác vụ tự động nhiều bước yêu cầu bàn giao cho nhóm vận hành không biết Python, nhưng toàn bộ tri thức nằm trong đầu tác giả; bạn sẽ thiết kế runbook và sơ đồ xử lý sự cố như thế nào?
Một báo cáo phát hành thất bại vào cuối tuần khi tác giả nghỉ phép, còn log không ghi phiên bản code và cấu hình đang chạy; bạn sẽ bổ sung metadata vận hành và cách rollback release ra sao?
Một công ty muốn kiểm tra số lượng đơn đã xử lý và tỷ lệ lỗi theo ngày, nhưng chỉ có file log rời rạc từng máy; bạn sẽ thiết kế metric, dashboard và ngưỡng cảnh báo như thế nào?
Một job đã chạy ổn nhiều tháng nhưng thay đổi quyền truy cập thư mục dùng chung khiến đầu ra rỗng mà không có lỗi rõ ràng; bạn sẽ thiết kế health check và kiểm tra quyền đầu vào ra sao?
Một pipeline mới thay thao tác tay nhưng chưa đo mức giảm thời gian, tỷ lệ lỗi hoặc số lần can thiệp thủ công, khiến khó chứng minh giá trị; bạn sẽ chọn KPI đánh giá tự động hóa như thế nào?
Một nhóm muốn phát hành CLI cho người dùng Windows không có Python, nhưng bản gói thử nghiệm thiếu tài nguyên dữ liệu và thư viện native; bạn sẽ kiểm tra đóng gói và chạy trên máy sạch ra sao?
Một thư viện nội bộ tự động hóa có nhiều lệnh giống nhau nhưng mỗi lệnh tự viết cách log, config và retry, dẫn tới hành vi khác nhau; bạn sẽ thiết kế thành phần dùng chung thế nào?
Một quy trình có bước phê duyệt con người trước khi gửi báo cáo ra bên ngoài, nhưng hệ thống mới muốn tự động hoàn toàn; bạn sẽ phân biệt tác vụ có thể tự động và điểm bắt buộc xác nhận ra sao?
Một chương trình thực hiện thao tác không thể hoàn tác như gửi email hoặc gọi API thanh toán, nhưng user muốn rollback toàn bộ bằng một nút; bạn sẽ đặt kỳ vọng và cơ chế bù trừ như thế nào?
Một job cuối tháng phải xử lý dữ liệu nhiều năm nhưng các quy tắc nghiệp vụ từng thay đổi theo thời gian, khiến chạy lại dữ liệu lịch sử cho kết quả khác; bạn sẽ version hóa logic xử lý như thế nào?
Một nhóm chuyển từ script đơn lẻ sang dịch vụ tự động hóa dài hạn nhưng thiếu định nghĩa chủ sở hữu, lịch bảo trì và quy trình nâng cấp; bạn sẽ xây điều kiện bàn giao và trách nhiệm vận hành ra sao?