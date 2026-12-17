Một chương trình C nhập tên thiết bị từ cổng nối tiếp rồi gọi strlen trên vùng byte nhận được; dữ liệu đầu vào không có ký tự kết thúc null và đôi khi chương trình đọc quá ranh giới bộ đệm.
Một bộ đọc gói tin nhị phân dùng strlen để xác định số byte của payload; gói chứa byte 0 ở giữa khiến dữ liệu sau vị trí đó bị bỏ qua khi ghi ra tệp.
Ứng dụng nhập tên khách hàng bằng strcpy vào mảng char cố định; tên do người dùng gửi có thể dài hơn vùng đích và làm thay đổi dữ liệu lân cận.
Một tiện ích xử lý lệnh dùng strncpy để sao chép tối đa bằng kích thước mảng đích; khi chuỗi nguồn dài, thông báo in ra tiếp tục đọc vì dữ liệu đích không có byte kết thúc.
Một trình ghép đường dẫn dùng strncat với đối số đếm bằng toàn bộ dung lượng bộ đệm; đường dẫn gốc đã chiếm gần hết chỗ và phép ghép ghi quá cuối mảng.
Một ứng dụng tạo thông báo lỗi với snprintf rồi kiểm tra duy nhất giá trị trả về âm; thông báo vượt chiều dài bộ đệm nhưng vẫn được xem là đầy đủ.
Một thư viện ghi log cần định dạng thông điệp có độ dài thay đổi bằng snprintf; nhóm cấp phát đúng bằng giá trị đếm trả về nên thiếu chỗ cho ký tự kết thúc chuỗi.
Một trình phân tích CSV dùng strtok tách các dòng có hai dấu phẩy liền nhau; các trường rỗng biến mất và các cột tiếp theo bị gán nhầm dữ liệu.
Một bộ xử lý cấu hình gọi strtok cho hai chuỗi ở hai hàm đan xen; trạng thái tách token của lời gọi đầu tiên bị thay đổi khi hàm thứ hai chạy.
Một chương trình sửa trực tiếp chuỗi ký tự cố định bằng strtok; bản chạy tối ưu hóa gặp lỗi truy cập bộ nhớ khi thư viện cố chèn byte null vào chuỗi.
Một công cụ so khớp mật khẩu kiểm tra một số ký tự đầu bằng strncmp với độ dài do người dùng nhập; các chuỗi chỉ cùng tiền tố vẫn có thể được xem là khớp.
Một ứng dụng danh bạ dùng strcmp để sắp xếp tên tiếng Việt theo thứ tự ngôn ngữ của người dùng; thứ tự thực tế lại phụ thuộc mã byte chứ không theo quy tắc từ điển mong muốn.
Một chương trình tìm chuỗi con bằng strstr trong vùng dữ liệu đọc từ socket; buffer là mảng byte có độ dài rõ ràng nhưng không bảo đảm kết thúc bằng null.
Một bộ nạp tệp ghi lại giá trị trả về của strchr thành vị trí ký tự mà không kiểm tra khả năng không tìm thấy dấu phân cách; tệp thiếu dấu chấm gây lỗi truy cập con trỏ null.
Một trình tách đường dẫn dùng strrchr để lấy phần đuôi tệp; tên tệp không có dấu chấm hoặc bắt đầu bằng dấu chấm dẫn đến kết quả phân loại không như quy tắc nghiệp vụ.
Một công cụ làm sạch dữ liệu sử dụng memchr để tìm byte xuống dòng trong khối dữ liệu nhị phân, nhưng truyền kích thước lớn hơn số byte thực sự đã đọc vào vùng nhớ.
Một bộ so sánh checksum dùng memcmp trên hai khối dữ liệu có chiều dài khác nhau và chỉ truyền độ dài của khối dài hơn; phép so sánh có thể đọc ra ngoài bộ đệm ngắn.
Một dịch vụ xác thực dùng memcmp để kiểm tra hai chuỗi bí mật với thời gian chạy phụ thuộc điểm khác đầu tiên; nhóm chưa đánh giá việc suy đoán thông tin qua thời gian phản hồi.
Một chương trình cần dịch chuyển 20 byte về phía trước trong cùng một buffer nhưng dùng memcpy trên hai vùng chồng nhau; dữ liệu ở cuối bản ghi bị hỏng không ổn định.
Một ứng dụng dùng memmove để xóa một phần tử khỏi mảng nhưng tính nhầm số byte cần chuyển từ số lượng phần tử; kết quả khác nhau giữa kiểu dữ liệu nhỏ và lớn.
Một công cụ xóa thông tin nhạy cảm dùng memset trước khi giải phóng bộ nhớ; nhóm nhận thấy bản tối ưu hóa có thể không giữ thao tác xóa khi nội dung không còn được đọc.
Một hàm nhận con trỏ char đến chuỗi UTF-8 rồi dùng strlen làm số ký tự hiển thị; tên có dấu hoặc emoji khiến giới hạn độ dài giao diện bị tính sai.
Một tiện ích cắt 10 byte đầu từ chuỗi UTF-8 để làm mã ngắn; kết quả đôi khi cắt giữa chuỗi byte của một ký tự và trình hiển thị báo dữ liệu mã hóa lỗi.
Một chương trình chuyển chữ thành chữ thường dùng tolower trực tiếp với giá trị char âm trên nền tảng char có dấu; dữ liệu có byte lớn hơn 127 gây hành vi không xác định.
Một bộ kiểm tra mã sản phẩm dùng isdigit với dữ liệu char lấy từ tệp nhị phân; nhóm chưa bảo đảm giá trị truyền vào hợp lệ cho hàm thuộc ctype.h.
Một trình đọc cấu hình dùng isalpha để xác nhận chữ cái trong mã khách quốc tế nhưng không thống nhất locale; cùng tệp đầu vào có kết quả phân loại khác nhau giữa máy người dùng.
Một bộ tách trường bỏ khoảng trắng bằng isspace rồi đối chiếu chuỗi khóa; một số ký tự xuống dòng được bỏ nhưng dấu phân cách theo Unicode vẫn không được nhận diện.
Một chương trình xử lý văn bản chuyển toàn bộ chuỗi bằng toupper và giả định mỗi ký tự luôn là một byte; tên riêng bằng UTF-8 biến thành dữ liệu không như mong đợi.
Một bộ so sánh tên khách theo vùng sử dụng strcoll sau khi thiết lập locale; các máy có cấu hình vùng khác nhau sắp xếp báo cáo theo thứ tự khác nhau.
Một hệ thống ghi dữ liệu số sử dụng setlocale để hiển thị dấu phẩy thập phân nhưng đồng thời gọi strtod để đọc tệp cấu hình dùng dấu chấm; cùng dữ liệu được diễn giải khác nhau theo phiên chạy.
Một chương trình đa luồng thay đổi locale dùng chung khi hai báo cáo đang định dạng số và đối chiếu chuỗi; kết quả phụ thuộc thời điểm thay đổi môi trường cục bộ.
Một tiện ích sử dụng mbstowcs với văn bản UTF-8 nhưng chưa thiết lập locale tương ứng; trên một số máy, quá trình chuyển đổi trả lỗi hoặc ký tự không đúng.
Một bộ giải mã văn bản gọi mbrtowc theo từng khối mạng nhưng không giữ mbstate_t giữa các khối; ký tự nhiều byte bị chia tại ranh giới dữ liệu không được ghép lại.
Một ứng dụng đếm độ dài tên bằng wcslen rồi coi kết quả là số ký tự nhìn thấy trên màn hình; chuỗi chứa ký tự ghép dấu hoặc emoji có nhiều đơn vị biểu diễn gây sai số.
Một công cụ chuyển mã dùng wcstombs để ghi tên dài vào mảng char nhưng đặt giới hạn theo số phần tử wchar_t, không theo số byte đầu ra có thể cần.
Một hàm chuẩn hóa chuỗi tự xây sử dụng sizeof trên tham số con trỏ để đo dung lượng buffer do hàm gọi truyền vào; kích thước tính được chỉ là kích thước con trỏ.
Một ứng dụng duyệt mảng bytes theo giả định CHAR_BIT luôn là 8, trong khi mục tiêu mới yêu cầu tuân thủ tính khả chuyển của C trên nhiều kiến trúc.
Một chương trình diễn giải trực tiếp bốn byte nhận từ mạng thành số nguyên bằng sao chép vào int; giá trị không nhất quán giữa các máy có thứ tự byte và kích thước int khác nhau.
Một bộ đọc định dạng nhị phân dùng kiểu long để lưu trường 64 bit của giao thức; bản chạy trên các môi trường dữ liệu khác nhau có kích thước long không giống nhau.
Một chương trình cần in biến size_t bằng %d trong printf; kết quả sai hoặc hành vi không xác định khi kích thước tệp vượt phạm vi số nguyên thường.
Một tiện ích ghi số nguyên uint64_t dùng %lu trong printf rồi triển khai sang hệ có kiểu unsigned long không đủ 64 bit; giá trị log bị sai hoặc định dạng không hợp lệ.
Một module tính số byte cần cấp phát bằng phép nhân số phần tử với kích thước cấu trúc trước khi gọi malloc; số lượng lớn làm phép nhân size_t bị tràn rồi cấp phát buffer quá nhỏ.
Một công cụ kiểm kê gọi malloc rồi ghi dữ liệu ngay mà không kiểm tra con trỏ trả về; khi chạy với tệp rất lớn, việc cấp phát thất bại dẫn đến lỗi truy cập.
Một chương trình đọc ảnh dùng realloc để mở rộng buffer và gán kết quả trực tiếp vào biến con trỏ gốc; khi mở rộng thất bại, địa chỉ vùng nhớ ban đầu bị mất.
Một bộ đọc dữ liệu được thiết kế để dùng realloc với kích thước bằng 0 khi hết dữ liệu; nhóm phát hiện giả định về giải phóng bộ nhớ không khả chuyển giữa các phiên bản C.
Một ứng dụng tạo mảng số bằng calloc và sau đó áp dụng giá trị mặc định của cấu trúc phức tạp; nhóm đang giả định byte toàn 0 luôn đại diện cho mọi giá trị khởi tạo hợp lệ của từng trường.
Một trình xử lý ảnh tính toán kích thước buffer rất lớn và dùng aligned_alloc với số byte không phải bội số phù hợp của alignment; kết quả khác với dự kiến trên một số triển khai.
Một tiện ích xóa danh sách dùng free hai lần trên cùng địa chỉ do hai nhánh cleanup không kiểm tra quyền sở hữu vùng nhớ; lỗi chỉ xuất hiện ở bản chạy release.
Một chương trình lưu con trỏ đến phần tử trong mảng động, sau đó realloc mảng và tiếp tục dùng con trỏ cũ; phần tử có thể đã được chuyển sang địa chỉ khác.
Một bộ cấp phát mô hình dữ liệu trả con trỏ malloc cho phía gọi nhưng không ghi rõ ai phải free; màn tải lại nhiều lần làm bộ nhớ tăng dần.
Một hàm sắp xếp dùng qsort với comparator trả về hiệu hai số nguyên; khi so hai giá trị gần giới hạn int, phép trừ bị tràn và thứ tự kết quả không đáng tin.
Một ứng dụng dùng qsort để sắp xếp các đối tượng theo hai trường, nhưng comparator không xử lý trường hợp trường chính bằng nhau; kết quả sắp xếp bị lệch giữa các lần chạy.
Một bộ tìm kiếm dùng bsearch trên mảng chưa được sắp xếp theo cùng quy tắc so sánh; những ID có tồn tại đôi khi không tìm thấy trong dữ liệu đầu vào.
Một bộ tìm kiếm lưu con trỏ trả về từ bsearch, rồi cập nhật mảng nguồn bằng realloc trước khi đọc kết quả; con trỏ tới phần tử tìm thấy không còn an toàn.
Một ứng dụng tạo mã đặt hàng bằng rand và lấy phần dư theo số lượng mã; mã xuất hiện với phân bố không như kỳ vọng và nhóm đang dùng đầu ra này cho mục đích bảo mật.
Một chương trình gọi srand bằng thời gian hiện tại trước mỗi lần lấy số ngẫu nhiên; nhiều lời gọi sát nhau tạo cùng chuỗi kết quả thay vì tăng tính đa dạng.
Một biểu mẫu nhập số người dùng gọi atoi rồi coi giá trị 0 là số hợp lệ; các chuỗi không phải số hoặc số vượt phạm vi không được phân biệt rõ với giá trị không.
Một trình nhập mã hàng dùng strtol nhưng không kiểm tra endptr; chuỗi có phần hậu tố chữ vẫn được chấp nhận như một số nguyên hoàn chỉnh.
Một tiện ích cho phép nhập số ở các cơ số khác nhau bằng strtol với base bằng 0; đầu vào có số 0 đứng đầu tạo cách diễn giải khác với kỳ vọng thập phân.
Một chương trình chuyển số rất lớn bằng strtoll rồi chỉ so sánh kết quả với ngưỡng nghiệp vụ; trường hợp ERANGE không được kiểm tra nên số tràn bị xử lý như số thật.
Một bộ đọc tham số đặt errno bằng 0 trước strtol, nhưng hàm xử lý ở bước sau ghi đè errno trước khi kiểm tra; thông tin lỗi chuyển đổi ban đầu bị thất lạc.
Một parser đọc tỷ lệ phần trăm bằng strtod và nhận kết quả dạng NaN hoặc Infinity; kiểm tra chỉ dựa trên so sánh với khoảng từ 0 đến 100 không bao phủ mọi giá trị.
Một chương trình đọc số dấu phẩy động từ tệp chuẩn dùng strtod trong môi trường locale thập phân dấu phẩy; dữ liệu có dấu chấm dừng chuyển đổi sớm hoặc bị bác bỏ.
Một công cụ đọc tiền tệ dùng double và pow để tính số tiền sau nhiều lần chiết khấu; giá trị làm tròn khác con số tài chính được đối chiếu bằng đơn vị tiền nhỏ nhất.
Một ứng dụng lấy trị tuyệt đối của số nguyên nhỏ nhất bằng abs; đầu ra không biểu diễn được bằng int trên hệ máy mục tiêu và chương trình gặp hành vi không xác định.
Một chương trình tính căn bậc hai bằng sqrt trên giá trị đầu vào âm nhưng không kiểm tra điều kiện đầu vào hoặc trạng thái lỗi toán học; màn báo cáo nhận kết quả không hữu hạn.
Một bộ lọc đo lường dùng so sánh số thực trực tiếp với NaN; các điều kiện nhỏ hơn, lớn hơn và bằng nhau đều không hoạt động theo logic lọc thông thường.
Một tiện ích làm tròn số dùng floor, ceil, trunc và round thay thế lẫn nhau; kết quả của số âm và số nằm giữa hai số nguyên không khớp quy tắc nghiệp vụ.
Một bộ xử lý tín hiệu gọi exp với số đầu vào rất lớn rồi tiếp tục dùng kết quả trong thống kê; chương trình không phân biệt tràn phạm vi với kết quả hữu hạn hợp lệ.
Một ứng dụng kiểm tra tính gần bằng của số thực bằng phép so sánh tuyệt đối với một ngưỡng cố định; dữ liệu ở các thang độ lớn khác nhau cho quyết định sai.
Một hệ thống cộng bộ đếm kiểu signed int cho dữ liệu tăng liên tục; chương trình hoạt động ở test nhỏ nhưng bị tràn số nguyên có dấu khi chạy thời gian dài.
Một công cụ tính chỉ số dùng unsigned int rồi trừ số lượng đã xử lý lớn hơn tổng hiện có; giá trị chạy vòng thành số rất lớn mà không được phát hiện.
Một ứng dụng giả định kiểu int, long và long long có kích thước cố định theo máy phát triển; tệp số nhị phân đọc sang nền tảng khác bị lệch định dạng.
Một chương trình dùng scanf với %s để nhập mã nhân viên vào mảng char có kích thước hạn chế; dữ liệu dài làm tràn bộ đệm vì không có giới hạn chiều rộng trường.
Một tiện ích dùng scanf để đọc số rồi ngay lập tức fgets đọc tên; byte xuống dòng chưa được xử lý khiến tên được đọc thành chuỗi rỗng.
Một chương trình nhập hai số bằng scanf nhưng không kiểm tra số trường đã chuyển đổi; đầu vào chứa chữ khiến biến kết quả giữ giá trị cũ và phép tính vẫn tiếp tục.
Một công cụ đọc các dòng cấu hình bằng fgets với bộ đệm nhỏ; dòng quá dài bị chia nhiều lần và chương trình nhầm các đoạn tiếp theo thành cấu hình mới.
Một chương trình lấy dữ liệu bằng fgets rồi bỏ ký tự cuối của chuỗi vì giả định đó luôn là xuống dòng; dòng cuối tệp không kết thúc newline bị mất ký tự thực.
Một ứng dụng đọc byte bằng fgetc nhưng lưu kết quả vào char; khi gặp EOF hoặc byte có giá trị lớn, không còn phân biệt rõ byte dữ liệu với tín hiệu kết thúc.
Một trình đọc từ stdin dùng getchar trong vòng lặp và coi mọi kết quả EOF là hết tệp bình thường; lỗi đọc từ pipe không được phát hiện.
Một tiện ích đọc hồ sơ nhị phân bằng fread với kích thước một cấu trúc và số phần tử cần đọc; giá trị trả về bị hiểu là số byte nên cảnh báo thiếu dữ liệu không đúng.
Một hệ thống ghi báo cáo bằng fwrite rồi chỉ kiểm tra số byte mong đợi chứ không kiểm tra số phần tử được ghi; việc ghi từng cấu trúc có thể thất bại một phần.
Một bộ đọc dữ liệu sử dụng fread rồi gọi feof ngay cả khi chưa có thao tác đọc thất bại; chương trình không phân biệt việc đang đúng cuối tệp với cờ EOF đã được đặt.
Một trình ghi log bỏ qua ferror sau khi fread trả về ít phần tử; lỗi I/O giữa tệp được xem như tệp đã kết thúc hợp lệ và báo cáo thiếu dữ liệu.
Một chương trình chuyển đổi tệp theo từng khối rồi ghi kết quả ra FILE đích nhưng bỏ qua giá trị trả về của fclose; lỗi ghi dữ liệu đệm cuối có thể không được thông báo.
Một công cụ xuất dữ liệu gọi fflush rồi giả định dữ liệu đã bền vững trên thiết bị lưu trữ trong mọi trường hợp; yêu cầu bảo đảm lưu trữ vượt quá điều mà API này cam kết.
Một chương trình mở báo cáo bằng fopen với chế độ w dù yêu cầu chỉ đọc bổ sung; nội dung tệp cũ bị xóa ngay khi lệnh mở thành công.
Một ứng dụng sao chép ảnh dùng fopen ở chế độ văn bản thay vì nhị phân trên môi trường có chuyển đổi dòng; một số byte ảnh bị biến đổi trong quá trình đọc ghi.
Một tiện ích tạo đường dẫn lưu tệp bằng sprintf không giới hạn số ký tự; tên thư mục dài làm tràn buffer trước khi fopen được gọi.
Một chương trình mở nhiều tệp cấu hình theo thứ tự nhưng không kiểm tra fopen trả NULL; khi thiếu một tệp, lần đọc đầu tiên khiến tiến trình dừng đột ngột.
Một bộ nhập dữ liệu gọi fopen nhưng khi nhận NULL không phân biệt thiếu tệp với lỗi quyền truy cập; người dùng luôn nhận thông báo tệp rỗng thay vì nguyên nhân mở thất bại.
Một tiện ích di chuyển con trỏ tệp bằng fseek với offset do người dùng nhập; offset âm hoặc vượt phạm vi khiến vị trí đọc không như dự kiến nhưng mã bỏ qua kết quả trả về.
Một trình đọc tệp rất lớn dùng ftell lưu kích thước vào int; khi tệp vượt phạm vi int hoặc không phù hợp với biểu diễn long, kích thước bị cắt và việc cấp phát sai.
Một ứng dụng sử dụng offset byte tùy ý để fseek trong tệp văn bản trên nhiều nền tảng; phần mềm giả định vị trí trong tệp văn bản có thể di chuyển như tệp nhị phân.
Một chương trình nhận stdin có thể là pipe rồi gọi rewind để đọc dữ liệu lần hai; nguồn không hỗ trợ tìm lại vị trí và hàm rewind không trả mã lỗi trực tiếp để xử lý.
Một trình đọc ký tự dùng ungetc để trả lại hai byte đã xem; mã giả định có thể đẩy lùi nhiều ký tự mà không kiểm tra kết quả của từng lời gọi.
Một công cụ dùng setvbuf sau khi đã đọc một phần tệp để điều chỉnh hiệu năng; cách sử dụng không đáp ứng điều kiện thời điểm thiết lập buffer của stream.
Một ứng dụng kết hợp ghi rồi đọc cùng FILE stream ở chế độ cập nhật mà không thực hiện chuyển trạng thái thích hợp; dữ liệu quan sát khác nhau giữa các nền tảng.
Một bộ xử lý đổi tên tệp gọi rename và luôn báo thành công mà không kiểm tra giá trị trả về; quyền truy cập hoặc tên đích có sẵn khiến dữ liệu vẫn nằm ở đường dẫn cũ.
Một tiện ích dọn file dùng remove nhưng bỏ qua lỗi và vẫn xóa bản ghi chỉ mục; khi tệp không xóa được, hệ thống để lại dữ liệu mồ côi trên đĩa.
Một chương trình tạo tệp tạm bằng tmpnam rồi mở tệp sau một khoảng chờ; tên có thể bị tiến trình khác chiếm trước khi thao tác ghi bắt đầu.
Một bộ xử lý tạm dùng tmpfile nhưng không kiểm tra trả về NULL và giả định tệp tạm luôn hoạt động khi thư mục tạm không còn chỗ trống.
Một chương trình in dữ liệu bằng printf với định dạng %s nhưng đối số thực là một con trỏ không trỏ tới chuỗi kết thúc null; lỗi chỉ xảy ra với một số bản ghi.
Một hàm logging có số lượng tham số thay đổi gọi vsnprintf với va_list đã dùng cho lần đo độ dài trước đó; thông điệp ghi ra bị hỏng vì trạng thái danh sách đối số không được xử lý đúng.
Một tiện ích dùng perror để mô tả lỗi fopen nhưng chạy nhiều thao tác thư viện khác trước khi in; thông tin errno không còn chắc liên quan đến lần mở tệp thất bại.
Một chương trình kiểm tra errno sau một lời gọi thư viện thành công rồi hiển thị lỗi tồn tại từ thao tác cũ; người dùng nhận thông báo thất bại dù hành động hiện tại đã hoàn tất.
Một hệ thống chuyển lỗi thành thông báo với strerror rồi giữ con trỏ kết quả qua nhiều lời gọi khác; nội dung thông báo có nguy cơ thay đổi hoặc phụ thuộc triển khai.
Một ứng dụng dùng assert để kiểm tra đầu vào từ người dùng; bản build định nghĩa NDEBUG bỏ toàn bộ kiểm tra và dữ liệu không hợp lệ được xử lý tiếp.
Một hàm đặt việc tăng bộ đếm vào biểu thức assert; khi build release tắt assert, số lượng bước xử lý thay đổi dù dữ liệu đầu vào không đổi.
Một tiện ích nhận giá trị múi giờ từ biến môi trường getenv rồi sửa trực tiếp chuỗi trả về; chương trình phụ thuộc vào vùng nhớ không thuộc quyền chỉnh sửa của mình.
Một ứng dụng nối dữ liệu đầu vào từ người dùng thành câu lệnh truyền cho system; tham số chứa ký tự điều khiển shell có thể thực thi thao tác ngoài chức năng dự kiến.
Một chương trình gọi exit ngay sau khi ghi báo cáo nhưng bỏ qua kiểm tra lỗi trước đó; các bước cleanup và trạng thái thành công được hiểu không rõ trong quá trình thoát.
Một tiện ích dùng atexit để ghi trạng thái dọn dẹp nhưng giả định handler vẫn luôn chạy sau abort hoặc khi tiến trình bị hệ điều hành kết thúc; tệp khôi phục đôi lúc bị thiếu.
Một chương trình nhận tín hiệu rồi trực tiếp gọi hàng loạt hàm thư viện phức tạp trong signal handler; kết quả phụ thuộc môi trường và tính an toàn của các thao tác bất đồng bộ.
Một ứng dụng đo thời gian chạy báo cáo bằng clock và gọi đó là thời gian thực tế người dùng chờ; kết quả thấp hơn nhiều khi chương trình dành phần lớn thời gian đợi I/O.
Một chương trình lấy hiệu của hai giá trị time_t bằng phép trừ trực tiếp rồi ép sang double; trên một số hệ, phép tính không giữ đúng khoảng thời gian cần đo.
Một hệ thống nhật ký dùng time để lấy thời điểm nhưng không kiểm tra tín hiệu thất bại có thể có của hàm; báo cáo tiếp tục ghi mốc thời gian không hợp lệ.
Một bộ lưu log dùng localtime rồi giữ lại con trỏ struct tm cho nhiều bản ghi; lời gọi chuyển đổi giờ tiếp theo có thể ghi đè vùng dữ liệu tĩnh trước đó.
Một chương trình ghi timestamp dùng gmtime ở một bước và localtime ở bước khác nhưng không ghi rõ múi giờ; cùng sự kiện xuất hiện ở những ngày khác nhau trong báo cáo.
Một ứng dụng đặt lịch tạo struct tm từ ngày người dùng nhập rồi gọi mktime; các giá trị ngày không hợp lệ bị chuẩn hóa thay vì từ chối theo quy tắc nhập liệu.
Một tiện ích đổi giờ theo lịch mùa hè đặt tm_isdst bằng 0 cho tất cả ngày; các sự kiện gần lúc chuyển DST bị tính lệch một giờ ở vùng có điều chỉnh.
Một chương trình đặt lịch công việc cho giờ địa phương không tồn tại khi đổi DST; mktime trả kết quả đã điều chỉnh nhưng ứng dụng vẫn coi đây là thời điểm chính xác người dùng yêu cầu.
Một bộ xử lý lấy mktime trả về giá trị -1 rồi luôn coi đó là lỗi; trên một hệ, giá trị thời gian hợp lệ vẫn có thể được biểu diễn bằng số âm này.
Một trang báo cáo dùng strftime để định dạng ngày nhưng buffer nhỏ; hàm trả 0 và nội dung chuỗi đích không được xử lý trước khi hiển thị.
Một chương trình gọi strftime theo locale của hệ điều hành cho báo cáo máy đọc tự động; tên tháng và thứ thay đổi theo cấu hình máy khiến parser downstream thất bại.
Một ứng dụng đo thời gian xử lý dùng CLOCKS_PER_SEC như số tick một giây của đồng hồ thực; thuật toán so thời gian CPU với thời gian trôi qua cho kết luận sai.
Một bộ dự báo thời hạn tự cộng số giây vào time_t để lấy ngày làm việc tiếp theo; các lần chuyển giờ mùa hè và ngày nghỉ không tuân theo giả định cộng thời lượng cố định.
Một chương trình đọc tệp nhật ký có các mốc thời gian dạng chuỗi nhưng không kiểm tra kết quả chuyển đổi và giới hạn năm; bản ghi lỗi định dạng bị sắp vào giữa dữ liệu hợp lệ.
Một công cụ đo thời gian CPU bằng clock trên tác vụ chạy cực lâu; giá trị clock_t vượt khả năng biểu diễn hoặc phép tính không còn phù hợp cho phép đo dài hạn.
Một ứng dụng in thời gian bằng ctime và tiếp tục dùng con trỏ trả về sau lần gọi ctime khác; nội dung thời điểm cũ bất ngờ bị thay đổi.
Một chương trình dùng strftime để ghi ngày vào tệp giao tiếp giữa hệ thống nhưng không cố định vùng và định dạng; phiên bản triển khai ở quốc gia khác đọc sai mốc sự kiện.
