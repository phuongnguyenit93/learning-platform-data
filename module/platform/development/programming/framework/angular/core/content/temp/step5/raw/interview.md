Một ứng dụng Angular có màn hình sản phẩm dài hơn một nghìn dòng và xử lý cả lấy dữ liệu, hiển thị lẫn mở hộp thoại, bạn phân chia trách nhiệm thành các component và service như thế nào để dễ kiểm thử?
Khi chuyển một giao diện Angular cũ sang kiến trúc standalone component, bạn xác định các dependency của template và phạm vi import cần khai báo để tránh phụ thuộc ngầm như thế nào?
Hai component thẻ sản phẩm trông giống nhau nhưng có hành vi đặt hàng khác biệt theo ngữ cảnh, bạn quyết định tái sử dụng component chung hay tách thành các biến thể dựa trên tiêu chí nào?
Một component cha đang tự sửa dữ liệu hiển thị bên trong component con thông qua tham chiếu đối tượng, bạn thiết kế hợp đồng input và output để dữ liệu chảy rõ ràng hơn như thế nào?
Danh sách đơn hàng chứa một component con cho mỗi dòng, nhưng một thay đổi bộ lọc khiến trạng thái mở rộng của các dòng bị đặt sai, bạn kiểm tra nhận diện phần tử và vòng đời component như thế nào?
Khi xây bộ khung thẻ dùng cho nhiều màn hình nhưng phần tiêu đề, nội dung và nút thao tác phải do bên sử dụng cung cấp, bạn ứng dụng content projection và xác định quyền sở hữu hành vi ra sao?
Một component hộp thoại tự tải dữ liệu và tự quyết định đóng, khiến màn hình gọi không biết thao tác đã lưu thành công, bạn thiết kế giao tiếp giữa component cha và con như thế nào?
Một component dùng cùng một bộ dữ liệu nhưng cần hiển thị khác nhau trên màn hình lớn và nhỏ, bạn phân biệt trách nhiệm của layout, template và logic trạng thái như thế nào?
Khi một component Angular được dùng trong nhiều tính năng, bạn quyết định dữ liệu nào thuộc input công khai và trạng thái nào phải được giữ riêng bên trong như thế nào?
Trang quản trị có nhiều component cùng dùng một nút hành động nhưng mỗi nơi cần tooltip và trạng thái disabled khác nhau, bạn thiết kế API của component để tránh nhân bản điều kiện trong template ra sao?
Trong template Angular, tên người dùng thay đổi nhưng một biểu thức nội suy vẫn hiển thị dữ liệu cũ do được tính từ bản sao ban đầu, bạn truy tìm nguồn trạng thái và cơ chế cập nhật giá trị như thế nào?
Một nút trong template cần vô hiệu hóa khi biểu mẫu không hợp lệ, nhưng tác giả dùng nội suy chuỗi cho thuộc tính disabled, bạn phân biệt interpolation, property binding và attribute binding trong tình huống này ra sao?
Khi người dùng nhấn nhiều lần vào nút Gửi và ứng dụng tạo các yêu cầu trùng nhau, bạn tổ chức event binding cùng trạng thái đang xử lý ở component như thế nào?
Một ô nhập liệu cập nhật dữ liệu ở component nhưng thay đổi từ component không được phản chiếu trở lại ô nhập, bạn kiểm tra hợp đồng của two-way binding và luồng cập nhật hai chiều ra sao?
Một component nhập số lượng cần hỗ trợ cách dùng tương tự two-way binding trong component cha, bạn thiết kế input và sự kiện thay đổi để tránh vòng phản hồi cập nhật lặp như thế nào?
Template sản phẩm truy cập trường giá của đối tượng chưa được tải và phát sinh lỗi khi render lần đầu, bạn thiết kế trạng thái loading và truy cập giá trị chưa có trong template ra sao?
Một template gọi hàm định dạng phức tạp cho mỗi ô trong bảng và giao diện chậm khi người dùng gõ tìm kiếm, bạn kiểm tra chi phí biểu thức template và lựa chọn xử lý thay thế thế nào?
Khi template chứa nhiều toán tử điều kiện lồng nhau để hiển thị thông báo, bạn chuyển trách nhiệm sang trạng thái có tên rõ ràng ở component mà vẫn giữ template dễ đọc như thế nào?
Một nút bên trong thẻ có sự kiện click khiến đồng thời mở chi tiết thẻ và thực hiện thao tác của nút, bạn kiểm tra cơ chế lan truyền sự kiện DOM và thiết kế xử lý nào?
Người dùng nhập văn bản chứa thẻ HTML vào trường ghi chú, và màn hình muốn hiển thị nội dung có định dạng mà không mở đường cho mã không tin cậy, bạn đánh giá cách binding và xử lý nội dung ra sao?
Một template lặp qua danh sách lớn và các phần tử bị tái tạo khi chỉ thay đổi thứ tự, bạn lựa chọn khóa theo định danh ổn định khi dùng cú pháp lặp Angular như thế nào?
Trong danh sách có phần tử chưa được server cấp ID nhưng người dùng vẫn có thể sửa và sắp xếp, bạn thiết kế định danh tạm để giữ đúng component và trạng thái cục bộ ra sao?
Màn hình phân nhánh giữa đang tải, lỗi, dữ liệu rỗng và dữ liệu thành công nhưng đôi khi hiển thị hai nhánh cùng lúc, bạn tổ chức điều kiện render trong template như thế nào?
Một menu cần điều kiện hiển thị dựa trên quyền của người dùng, nhưng chỉ ẩn nút trong template mà API vẫn cho phép thao tác, bạn phân biệt kiểm soát giao diện và kiểm tra quyền nghiệp vụ như thế nào?
Khi phần tử form được tạo hoặc hủy theo điều kiện hiển thị, việc giữ giá trị input không nhất quán, bạn xác định điểm lưu trạng thái bên ngoài nhánh template như thế nào?
Một ứng dụng hiển thị tập dữ liệu dưới dạng danh sách và lưới với cùng các nút thao tác, bạn tổ chức template, component con và dữ liệu trình bày để tránh lặp logic ra sao?
Component cha truyền đối tượng cấu hình cho con nhưng chỉ thay đổi thuộc tính bên trong đối tượng đó, khiến cập nhật dưới chiến lược OnPush không đúng kỳ vọng, bạn giải thích nguyên nhân và cách cập nhật trạng thái ra sao?
Một component theo dõi trạng thái bằng signal nhưng lại sao chép giá trị vào một trường thường khi khởi tạo, dẫn đến một phần giao diện không phản ứng, bạn xác định nguồn chân lý và cách dẫn xuất trạng thái như thế nào?
Ba bộ lọc độc lập kết hợp thành danh sách sản phẩm hiển thị, nhưng bộ lọc tổng được tính lại thủ công ở nhiều sự kiện, bạn tổ chức trạng thái dẫn xuất để luôn đồng bộ như thế nào?
Khi cần lấy giá trị của phần tử DOM trong template, bạn cân nhắc template reference variable và component state để hạn chế truy cập DOM trực tiếp bằng cách nào?
Một component cần đổi lớp CSS theo trạng thái hoạt động và lỗi, nhưng template chứa biểu thức nối chuỗi khó bảo trì, bạn lựa chọn class binding và mô hình trạng thái ra sao?
Một phần tử cần thay đổi style chiều rộng theo phần trăm tiến độ, nhưng giá trị đầu vào có thể vượt phạm vi 0–100, bạn thiết kế ràng buộc dữ liệu và xác thực giá trị trước khi render như thế nào?
Ứng dụng có nhiều ô nhập chỉ khác cấu hình nhãn và bộ kiểm tra hợp lệ, bạn xác định khi nào nên viết component nhập chung và khi nào nên dùng directive trên phần tử có sẵn như thế nào?
Nhóm phát triển cần một directive tự động làm nổi bật trường nhập sai khi người dùng chạm vào, bạn thiết kế đầu vào, cập nhật host element và thu dọn listener trong vòng đời directive ra sao?
Một directive phân quyền được dùng ở hàng chục vị trí và kết quả quyền có thể đổi trong lúc ứng dụng chạy, bạn quản lý việc tạo hoặc bỏ view động cùng cập nhật trạng thái như thế nào?
Hai directive gắn lên cùng phần tử đều cố sửa lớp CSS và thuộc tính aria, khiến kết quả không nhất quán, bạn phân chia trách nhiệm và xử lý xung đột tại host như thế nào?
Một directive viết để bắt sự kiện cuộn cửa sổ vẫn giữ listener khi màn hình chứa nó bị hủy, bạn xác định cơ chế dọn dẹp tài nguyên và kiểm thử lỗi rò rỉ như thế nào?
Khi cần hiển thị nhiều vùng nội dung dựa trên điều kiện và tái sử dụng cùng mẫu trình bày, bạn cân nhắc structural directive, template và component theo các tiêu chí nào?
Một directive thay đổi màu nền bằng thao tác DOM trực tiếp và bị lỗi ở môi trường dựng hình không có trình duyệt, bạn đánh giá cách tương tác host an toàn và khả năng kiểm thử ra sao?
Một pipe chuyển số tiền theo ngôn ngữ người dùng nhưng kết quả không đúng dấu phân cách và đơn vị tiền tệ, bạn xác định cấu hình locale và nguồn dữ liệu cần cung cấp cho pipe như thế nào?
Danh sách có hàng nghìn phần tử sử dụng pipe lọc mảng, nhưng danh sách không cập nhật khi chỉ sửa phần tử trong mảng cũ, bạn phân biệt pipe thuần và thay đổi tham chiếu đầu vào ra sao?
Một pipe có tác dụng phụ là gọi dịch vụ mạng mỗi lần được sử dụng trong template, khiến số yêu cầu tăng khó đoán, bạn đánh giá ranh giới trách nhiệm giữa pipe, service và component như thế nào?
Component hiển thị thời điểm giao dịch bằng pipe định dạng ngày, nhưng người dùng ở các múi giờ khác nhau nhìn thấy ngày khác nhau, bạn xác định quy tắc múi giờ và định dạng cần kiểm thử ra sao?
Một template dùng async pipe với luồng trạng thái có thể phát loading, data và error, nhưng màn hình chỉ xử lý trường hợp có data, bạn thiết kế biểu diễn các trạng thái bất đồng bộ như thế nào?
Nhiều component con cùng áp dụng pipe định dạng cho dữ liệu giống nhau, nhưng mỗi nơi tự cài đặt quy tắc làm tròn khác nhau, bạn tổ chức pipe có thể tái sử dụng và bộ kiểm thử tính nhất quán ra sao?
Một pipe nhận đối tượng cấu hình có nhiều thuộc tính thay đổi trong khi tham chiếu giữ nguyên, bạn đánh giá ảnh hưởng lên tính toán và lựa chọn cách cập nhật đầu vào như thế nào?
Một service giỏ hàng được cung cấp ở cấp ứng dụng nhưng một component tính năng lại khai báo provider mới, dẫn đến hai phiên giỏ hàng riêng, bạn truy vết injector hierarchy và phạm vi instance ra sao?
Hai màn hình cần chia sẻ dữ liệu bộ lọc trong suốt phiên làm việc, nhưng mỗi màn tự tạo service tại component, bạn xác định cấp cung cấp dependency để chia sẻ đúng thời gian sống như thế nào?
Một component có thể xuất hiện nhiều lần trên trang và mỗi bản cần một bộ đếm độc lập, bạn lựa chọn cung cấp service ở cấp component hay cấp ứng dụng dựa trên vòng đời nào?
Một thư viện Angular cần nhận cấu hình API base URL mà không phụ thuộc trực tiếp vào biến môi trường, bạn thiết kế injection token và ranh giới cấu hình cho ứng dụng sử dụng ra sao?
Service A phụ thuộc B và service B lại phụ thuộc A làm injector báo vòng tham chiếu, bạn phân tích trách nhiệm và tái cấu trúc mối quan hệ phụ thuộc như thế nào?
Một service lấy dữ liệu dùng HttpClient nhưng unit test component phải dựng nhiều phụ thuộc mạng không liên quan, bạn tổ chức abstraction và thay thế dependency trong test như thế nào?
Ứng dụng cần nhiều bộ xử lý sự kiện cùng tham gia một quy trình, bạn đánh giá trường hợp sử dụng multi-provider và cách kiểm soát thứ tự hoặc lỗi của từng bộ xử lý ra sao?
Một component con cần sử dụng service chuyên biệt do component cha cung cấp, nhưng đôi lúc được dùng độc lập trong màn hình khác, bạn xác định quy tắc tìm provider và phương án dự phòng như thế nào?
Khi một component bị hủy nhưng service cấp ứng dụng vẫn giữ subscription phát sự kiện định kỳ, bạn xác định quyền sở hữu vòng đời tài nguyên và nơi phải hủy đăng ký như thế nào?
Một nhóm phát triển đặt toàn bộ logic gọi API, kiểm tra dữ liệu và hiển thị lỗi trong component, khiến component khó tái sử dụng, bạn phân tách lớp service và phần trạng thái giao diện ra sao?
Service được dùng bởi ba component trong một trang nhưng yêu cầu dữ liệu bị gọi lại ba lần và phản hồi khác nhau, bạn xác định chiến lược chia sẻ dữ liệu, cache và hủy yêu cầu như thế nào?
Một service trả về Observable phát nhiều kết quả theo thời gian, nhưng component chỉ đọc lần đầu và không phản ứng khi dữ liệu thay đổi, bạn thiết kế hợp đồng luồng dữ liệu và cập nhật UI ra sao?
Một service có trạng thái toàn cục để lưu lựa chọn người dùng, nhưng khi đăng xuất rồi đăng nhập tài khoản khác vẫn còn dữ liệu cũ, bạn tổ chức phạm vi trạng thái và quy trình đặt lại như thế nào?
Khi cần kiểm thử hai instance của cùng component với cấu hình service khác nhau, bạn thay thế provider theo phạm vi fixture hoặc component để tránh rò trạng thái giữa các bài test như thế nào?
Một component nhận input bất đồng bộ từ cha và thực hiện khởi tạo dữ liệu dựa trên input đó, nhưng logic chỉ chạy lúc constructor, bạn phân biệt thời điểm tạo instance, gán input và lifecycle hook phù hợp ra sao?
Một component có input thay đổi nhiều lần nhưng chỉ lấy dữ liệu ở ngOnInit, khiến màn hình vẫn hiển thị nội dung của input cũ, bạn xác định cách phản ứng với thay đổi input mà không tạo yêu cầu trùng như thế nào?
Một component đăng ký sự kiện trình duyệt khi khởi tạo nhưng vẫn phản hồi khi đã chuyển khỏi màn hình, bạn dùng cơ chế hủy theo vòng đời component và xác minh bằng kiểm thử ra sao?
Màn hình có đoạn mã truy cập ViewChild trước khi phần tử con xuất hiện theo điều kiện hiển thị, gây lỗi tùy lần render, bạn xác định thời điểm view sẵn sàng và cách xử lý truy vấn phần tử như thế nào?
Một component dùng content projection cần tìm các phần tử được đưa từ component cha vào, nhưng lại truy vấn như các phần tử trong view của chính nó, bạn phân biệt content query và view query ra sao?
Một component cần đo kích thước phần tử sau khi giao diện được render, nhưng việc đo trong constructor trả về kích thước bằng không, bạn lựa chọn thời điểm và cơ chế đo phù hợp như thế nào?
Một component thay đổi giá trị được binding trong quá trình kiểm tra view và xuất hiện lỗi liên quan đến giá trị đổi sau khi kiểm tra, bạn lần theo thứ tự lifecycle và loại bỏ cập nhật không đúng thời điểm như thế nào?
Khi chuyển qua lại giữa hai màn hình, số lần gọi API tăng dần vì mỗi lần khởi tạo thêm một subscription không được hủy, bạn thiết kế phép kiểm tra vòng đời và xác nhận dọn dẹp ra sao?
Một bảng dữ liệu nhiều component con dùng OnPush nhưng một event trong component cha vẫn khiến nhiều nhánh cần kiểm tra cập nhật, bạn đo phạm vi change detection và tối ưu theo dữ liệu nào?
Khi ứng dụng xử lý một tác vụ ngoài Angular rồi cập nhật biến nhưng giao diện không thay đổi, bạn đánh giá cơ chế báo hiệu thay đổi trạng thái và điểm tích hợp với Angular như thế nào?
Một hiệu ứng tự động đồng bộ dữ liệu phát lại liên tục vì vừa đọc vừa ghi vào trạng thái làm đầu vào của chính nó, bạn phân biệt tác dụng phụ với dữ liệu dẫn xuất và chặn vòng lặp ra sao?
Một màn hình lấy dữ liệu theo ID thay đổi nhanh, nhưng mỗi lần đổi ID lại tạo subscription mới không hủy subscription cũ, bạn phối hợp vòng đời và toán tử luồng để tránh kết quả quá hạn như thế nào?
Sau khi component nhận dữ liệu từ Observable, template tự thu thập cùng luồng và mã component lại subscribe riêng, gây hai lần thực thi tác vụ không mong muốn, bạn xác định nguồn phát và chiến lược chia sẻ như thế nào?
Trong unit test một component nút bấm, bạn kiểm chứng input disabled và sự kiện output khi nhấn mà không phụ thuộc vào triển khai riêng của phương thức nội bộ bằng cách nào?
Một component con được dùng trong form cha nhưng khi chọn giá trị ở con, form cha không cập nhật, bạn thiết kế phép kiểm thử tích hợp cho luồng dữ liệu và sự kiện giữa hai component ra sao?
Khi một component cha truyền dữ liệu mới xuống con theo OnPush, bài test thay đổi trực tiếp thuộc tính con rồi kết luận cơ chế hoạt động sai, bạn thiết lập fixture và quá trình cập nhật input sát thực tế như thế nào?
Một directive tự gắn lớp CSS khi con trỏ đi vào vùng nhập, bạn xây host component thử nghiệm và xác minh cả việc thay đổi lớp lẫn việc dọn listener khi bị hủy ra sao?
Một pipe định dạng tiền phải xử lý số âm, giá trị rỗng và nhiều locale, bạn thiết kế ma trận dữ liệu biên cùng kỳ vọng đầu ra để kiểm thử như thế nào?
Trong TestBed, một service giả trả về dữ liệu đồng bộ trong khi service thật trả về Observable bất đồng bộ, khiến test chạy xanh nhưng giao diện thực lỗi, bạn tổ chức test double tương thích hành vi như thế nào?
Một bài kiểm thử component gọi detectChanges một lần rồi kiểm tra DOM ngay trong khi template còn chờ dữ liệu bất đồng bộ, bạn đồng bộ thời điểm phát luồng và thời điểm kiểm tra DOM ra sao?
Một test dùng bộ đếm thời gian và Promise bị thất bại ngẫu nhiên theo tốc độ máy CI, bạn lựa chọn cơ chế điều khiển thời gian hoặc chờ ổn định để làm bài test tất định như thế nào?
Một component render danh sách có thể lọc và sắp xếp, bạn kiểm tra thứ tự, số phần tử và khả năng giữ trạng thái con qua thay đổi dữ liệu mà không dựa vào cấu trúc DOM mong manh như thế nào?
Component dùng service giỏ hàng được provider tại cấp cha, nhưng test component con vô tình dùng instance giả ở cấp root, bạn thiết kế test host và cấu hình injector để kiểm tra đúng phạm vi thế nào?
Khi component hiển thị lỗi tải dữ liệu và nút Thử lại, bạn xây bài kiểm thử mô phỏng lỗi, thao tác người dùng và trạng thái thành công sau retry như thế nào?
Một component chi tiết có nút xóa phát sự kiện cho cha, nhưng test chỉ gọi trực tiếp phương thức xóa và không phát hiện sai tên output, bạn kiểm tra đường đi thực từ click template đến callback của cha bằng cách nào?
Một test giao diện dựa trên văn bản tiếng Việt cụ thể nên thất bại khi đổi locale, bạn lựa chọn semantic role, test identifier và hành vi quan sát được thay cho chuỗi trình bày như thế nào?
Một service cấp component giữ dữ liệu tạm của biểu mẫu trong khi service cấp root giữ dữ liệu người dùng, bạn kiểm thử tình huống hủy và tạo lại component để xác định ranh giới thời gian sống ra sao?
Một màn hình quản trị phát hiện chậm khi thêm nhiều directive kiểm tra quyền và pipe định dạng, bạn lập kế hoạch profiling, cô lập nguồn tính toán đắt và xác minh tối ưu không đổi hành vi như thế nào?
Ứng dụng cần hỗ trợ nhập liệu từ bàn phím và trình đọc màn hình, nhưng một component nút chỉ bắt sự kiện click trên phần tử không tương tác, bạn kiểm tra ngữ nghĩa phần tử, tiêu điểm và cách xử lý tương tác ra sao?
Một component có thể được dùng độc lập lẫn lồng trong màn hình danh sách, nhưng việc thay đổi kích thước gây tràn nội dung khi CSS được định nghĩa ở cấp toàn trang, bạn lựa chọn phạm vi style và quy tắc tái sử dụng như thế nào?
Nhóm phát triển cần thay thế thư viện thông báo toàn ứng dụng nhưng không muốn sửa từng component đang gọi cụ thể thư viện cũ, bạn thiết kế hợp đồng service và sử dụng dependency injection để giảm phụ thuộc thế nào?
