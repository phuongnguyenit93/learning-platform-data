Một trang bán hàng dùng component thẻ sản phẩm ở ba khu vực, nhưng chỉnh sửa cách hiển thị giá trong một bản sao không xuất hiện ở hai nơi còn lại; nhóm cần đánh giá lại ranh giới tái sử dụng component.
Component cha truyền sản phẩm đã chọn xuống bảng chi tiết, nhưng bảng vẫn hiển thị dữ liệu cũ sau khi người dùng chọn sản phẩm khác; nhóm cần kiểm tra luồng dữ liệu đầu vào và thời điểm component nhận thay đổi.
Người dùng bấm nút Xóa trong component dòng giỏ hàng, nhưng tổng tiền ở component cha không cập nhật; nhóm cần xác định cách chuyển sự kiện từ con lên cha mà không để con tự sửa dữ liệu sở hữu bởi cha.
Một component chi tiết đơn hàng cần nhận mã đơn bắt buộc, nhưng nhiều vị trí trong ứng dụng vô tình tạo nó mà không truyền mã; nhóm cần thiết kế hợp đồng đầu vào và xử lý trạng thái thiếu dữ liệu rõ ràng.
Trang danh sách phân loại sản phẩm theo một bộ lọc chung, nhưng mỗi thẻ sản phẩm lại tự giữ bản sao bộ lọc khiến các thẻ phản ứng khác nhau; nhóm cần định rõ component nào sở hữu trạng thái lọc.
Một giao diện hiển thị số lượng giỏ hàng bằng phép nội suy, nhưng giá trị hiển thị khác tổng số phần tử do dữ liệu đang được cập nhật bất đồng bộ; người học cần kiểm tra nguồn dữ liệu và điều kiện làm mới template.
Người lập trình dùng thuộc tính HTML để đặt trạng thái disabled cho nút, nhưng nút không thay đổi khi biểu thức Boolean của component đổi; nhóm cần phân biệt thuộc tính DOM và property binding.
Người dùng nhập tên khách vào ô văn bản và thấy dữ liệu model thay đổi, nhưng một ô hiển thị khác không phản ánh nội dung mới; nhóm cần rà cách nối dữ liệu hai chiều và trách nhiệm cập nhật trạng thái.
Một nút trong danh sách đơn hàng luôn mở chi tiết của đơn cuối thay vì đơn được bấm, dù tên từng dòng hiển thị đúng; nhóm cần kiểm tra ngữ cảnh biến cục bộ và tham số truyền vào event handler.
Component con xử lý sự kiện click trong vùng bấm của component cha, khiến một lần thao tác mở hai hộp thoại; nhóm cần phân tích cơ chế lan truyền sự kiện và quyền xử lý tại từng cấp giao diện.
Mẫu biểu có biểu thức template gọi một hàm lọc danh sách phức tạp, khiến thao tác rê chuột cũng tạo nhiều lượt tính lại; nhóm cần xem cách tránh phép tính nặng lặp lại khi giao diện được kiểm tra thay đổi.
Template truy cập trực tiếp thuộc tính của đối tượng hồ sơ trước khi yêu cầu tải dữ liệu hoàn tất, khiến lần mở đầu xuất hiện lỗi runtime; nhóm cần xác định trạng thái loading và cách hiển thị an toàn khi dữ liệu chưa có.
Một số tên sản phẩm được trả về là chuỗi rỗng hoặc null, nhưng template hiển thị thông báo thiếu dữ liệu không nhất quán; nhóm cần làm rõ biểu thức điều kiện và giá trị mặc định dùng trong giao diện.
Component tự dựng đường dẫn ảnh theo mã sản phẩm và vô tình sinh URL sai ở bản ghi thiếu mã, làm trình duyệt phát nhiều request lỗi; nhóm cần thiết kế nguồn ảnh dự phòng và điều kiện hiển thị phù hợp.
Một bản thay đổi refactor dùng component độc lập làm màn hình chính, nhưng template không nhận ra component con từng dùng được ở nơi khác; nhóm cần rà khai báo phụ thuộc và phạm vi import khi biên dịch.
Hai component có cùng selector do sao chép mã mẫu, khiến một template nhận diện mơ hồ và ứng dụng không build được; nhóm cần đánh giá quy ước đặt tên và tổ chức danh tính component.
Một trang chia cột bằng CSS của component nhưng các quy tắc từ stylesheet toàn cục vẫn ghi đè khiến bố cục khác giữa hai ứng dụng; nhóm cần tìm ranh giới phong cách và độ ưu tiên CSS.
Nhóm dùng kiểu CSS có phạm vi toàn cục cho một bảng báo cáo, rồi phát hiện màu nút ở màn hình đăng nhập cũng đổi; người học cần phân tích hệ quả của chế độ đóng gói style giữa các component.
Component khung thẻ dùng vùng chèn nội dung để nhóm khác đặt tiêu đề và nút tùy chọn, nhưng khi dùng trong màn hình mới cả hai bị hiển thị cùng một vị trí; nhóm cần rà thiết kế vị trí chiếu nội dung.
Một component bảng nhận mẫu hiển thị ô từ component cha nhưng mỗi hàng đều sử dụng dữ liệu của hàng đầu; nhóm cần xác định ngữ cảnh dữ liệu được cung cấp cho template tùy biến.
Component cha truy cập phần tử của con ngay trong giai đoạn khởi tạo và nhận giá trị chưa có, dù sau khi render giao diện hoạt động; nhóm cần kiểm tra thời điểm các tham chiếu view sẵn sàng.
Trang bảng điều khiển dùng truy vấn tới component con nhưng một số component chỉ được tạo khi người dùng bật bộ lọc, khiến truy vấn lúc đầu và sau thao tác cho kết quả khác; nhóm cần phân tích vòng đời và điều kiện tạo view.
Màn hình quản lý đơn hàng ẩn panel chỉnh sửa bằng điều kiện, mỗi lần mở lại thì dữ liệu nhập dở biến mất; nhóm cần phân biệt hủy rồi tạo lại component với chỉ thay đổi trạng thái hiển thị.
Trong danh sách lặp có hàng trăm phần tử, sau khi sắp xếp thì trạng thái checkbox của vài hàng gắn nhầm sang đơn khác; nhóm cần đánh giá định danh phần tử ổn định khi template cập nhật tập dữ liệu.
Khi thêm mục mới vào giữa danh sách, toàn bộ component hàng bị tạo lại và mất trạng thái mở rộng dù dữ liệu cũ không đổi; nhóm cần kiểm tra cơ chế theo dõi danh tính trong cấu trúc lặp.
Trang danh sách có bộ lọc rỗng và bộ lọc đang tải, nhưng cả hai đều hiển thị cùng thông báo Không có dữ liệu; nhóm cần tách các nhánh điều kiện trong template để người dùng hiểu trạng thái thật.
Một nhóm dùng cú pháp vòng lặp và điều kiện mới trong template, nhưng một phần tài liệu nội bộ vẫn dựa vào directive cấu trúc kiểu cũ; nhóm cần kiểm tra khả năng tương thích và quy ước cú pháp của dự án.
Một nút hiển thị trạng thái cảnh báo bằng class theo dữ liệu, nhưng class tĩnh bị mất sau khi thêm điều kiện; nhóm cần phân biệt class có sẵn với class binding và cách kết hợp các trạng thái.
Thẻ tiến độ đổi chiều rộng theo tỷ lệ hoàn thành, nhưng giá trị phần trăm đôi khi âm hoặc vượt 100 làm vỡ bố cục; nhóm cần xác định ranh giới dữ liệu và cách liên kết thuộc tính style an toàn.
Nhóm viết directive đổi màu nền khi di chuột, nhưng sau khi rời phần tử màu không trở lại như ban đầu; nhóm cần xem cách quản lý trạng thái và sự kiện tại host của directive.
Một directive dùng để vô hiệu hóa tương tác khi chưa có quyền bị áp dụng lên nhiều loại phần tử, nhưng chỉ chặn click chuột mà vẫn cho phép kích hoạt bằng bàn phím; nhóm cần đánh giá hành vi và khả năng truy cập.
Ứng dụng gắn một directive theo dõi kích thước cửa sổ lên nhiều widget, nhưng sau khi chuyển màn hình vẫn còn nhiều listener đang chạy; nhóm cần phân tích vòng đời directive và giải phóng đăng ký.
Trong bảng dài, directive tooltip tạo một hộp nội dung mới mỗi lần người dùng rê qua, làm số node DOM tăng liên tục; nhóm cần kiểm tra vòng đời đối tượng hiển thị và thời điểm dọn dẹp.
Directive định dạng tiền được áp trực tiếp lên input và tự đổi giá trị lúc người dùng gõ, khiến vị trí con trỏ nhảy liên tục; nhóm cần xem quan hệ giữa event nhập, dữ liệu điều khiển và hiển thị.
Một directive điều kiện ẩn nút Quản trị khi người dùng thiếu quyền, nhưng API vẫn cho phép thao tác nếu gọi trực tiếp; nhóm cần phân biệt kiểm soát hiển thị giao diện với kiểm soát quyền thực sự.
Trang danh sách dùng pipe hiển thị ngày theo ngôn ngữ người dùng, nhưng thời gian gần nửa đêm lại thành ngày hôm sau trên một số thiết bị; nhóm cần rà múi giờ, locale và kiểu dữ liệu ngày.
Ứng dụng hiển thị cùng giá trị tiền ở các màn hình theo định dạng khác nhau vì mỗi nơi truyền locale riêng cho pipe; nhóm cần xây quy ước hiển thị nhất quán giữa các component.
Một custom pipe lọc danh sách không chạy lại sau khi code chỉ thêm phần tử vào chính mảng hiện có, dù số phần tử đã đổi; nhóm cần tìm quan hệ giữa tính thuần của pipe và thay đổi tham chiếu.
Nhóm biến pipe tính toán thống kê thành pipe không thuần để nó luôn thấy thay đổi, nhưng bảng lớn bắt đầu chậm rõ rệt; nhóm cần đánh giá chi phí thực thi và cách chuẩn bị dữ liệu trước render.
Pipe định dạng tên khách được tái sử dụng ở nhiều component nhưng khi nhận đầu vào null lại tạo chuỗi không mong muốn; nhóm cần xác định hợp đồng đầu vào và trường hợp biên trong kiểm thử pipe.
Một custom pipe chỉ xử lý đầu vào dạng số và báo lỗi khi API chuyển một số giá trị sang chuỗi số; nhóm cần đánh giá ranh giới chuẩn hóa dữ liệu với chức năng định dạng tại view.
Component dashboard cập nhật biến trạng thái sau một callback không đồng bộ nhưng view không phản ánh thay đổi, trong khi giá trị log đã đúng; nhóm cần kiểm tra cơ chế phát hiện thay đổi và ngữ cảnh cập nhật.
Component danh sách dùng chiến lược phát hiện thay đổi có tối ưu, nhưng khi mã cập nhật sâu trong một đối tượng giữ nguyên tham chiếu, hàng hiển thị không được làm mới; nhóm cần phân tích hợp đồng bất biến dữ liệu.
Một màn hình cập nhật computed value từ signal đầu vào nhưng giá trị đầu ra lại được giữ thủ công ở biến thứ hai, gây bất nhất sau khi người dùng đổi bộ lọc; nhóm cần xác định nguồn trạng thái dẫn xuất duy nhất.
Hệ thống kết nối signal trạng thái với một tác vụ phát side effect trong quá trình cập nhật, rồi xuất hiện vòng thay đổi liên tục; nhóm cần tách giá trị dẫn xuất khỏi hành động có tác động ngoài.
Component con nhận đầu vào dạng signal và ghi đè trực tiếp dữ liệu do cha cung cấp, làm component khác nhận trạng thái trái ngược; nhóm cần xác định chủ sở hữu và chiều truyền dữ liệu hợp lệ.
Một ứng dụng dùng cả observable từ service và signal trong component, nhưng khi chuyển dữ liệu qua lại lại tạo hai subscription không được giải phóng; nhóm cần xác định luồng trạng thái và vòng đời chuyển đổi.
Một service giỏ hàng được đăng ký ở phạm vi toàn ứng dụng, nhưng một component lại khai báo provider riêng khiến số lượng hàng khác nhau giữa trang sản phẩm và thanh đầu trang; nhóm cần rà phạm vi injector.
Hai vùng làm việc cần trạng thái lựa chọn độc lập, nhưng service đang là singleton dùng chung nên đổi tab này ảnh hưởng tab kia; nhóm cần chọn phạm vi cung cấp dịch vụ tương ứng với từng cây component.
Component đang tạo service bằng cách gọi constructor trực tiếp nên bản kiểm thử khó thay bằng fake và các phụ thuộc khác không được cấp; nhóm cần tổ chức trách nhiệm tạo service bằng cơ chế tiêm phụ thuộc.
Một service cần URL môi trường cấu hình và cờ tính năng, nhưng nhóm đang hard-code trong nhiều lớp nên đổi môi trường rất dễ sót; nhóm cần thiết kế token cấu hình và phạm vi giá trị cung cấp.
Ứng dụng báo lỗi không tìm thấy provider khi component con yêu cầu một service chỉ được đăng ký trong nhánh UI khác; nhóm cần truy vết cây injector và vị trí khai báo provider.
Hai service xác thực và hồ sơ người dùng tham chiếu lẫn nhau khiến ứng dụng lỗi khởi tạo vòng phụ thuộc; nhóm cần đánh giá ranh giới trách nhiệm và sơ đồ phụ thuộc giữa các service.
Ứng dụng dùng cùng một service dữ liệu cho nhiều trang nhưng mỗi lần đi tới trang khác lại tải lại các giá trị cấu hình vốn ít đổi; nhóm cần phân tích vị trí lưu cache và vòng đời dữ liệu dùng chung.
Một service chia sẻ observable trạng thái đăng nhập nhưng phát nhiều bản cập nhật giống nhau, làm nhiều component cùng thực hiện logic lặp; nhóm cần đo nguyên nhân và cách hợp nhất luồng trạng thái.
Component tìm kiếm gửi yêu cầu sau mỗi lần gõ, và kết quả của từ khóa cũ xuất hiện sau kết quả mới; nhóm cần xác định cách điều phối sự kiện đầu vào và phản hồi bất đồng bộ qua service.
Service tải dữ liệu trả lỗi mạng nhưng component con tự bắt lỗi và thay bằng danh sách rỗng, khiến người dùng hiểu nhầm không có kết quả; nhóm cần chuẩn hóa trạng thái lỗi khi giao tiếp giữa các lớp.
Một service lưu cờ đang tải theo toàn ứng dụng, khiến đồng hồ tải ở màn hình A xuất hiện khi màn hình B gửi yêu cầu; nhóm cần xem phạm vi và hạt dữ liệu của trạng thái tiến độ.
Component khởi tạo dữ liệu trong constructor, nhưng lúc đó input từ cha chưa được thiết lập nên request dùng tham số trống; nhóm cần chọn thời điểm phù hợp trong vòng đời component.
Một component có input mã khách thay đổi nhiều lần trong khi bản thân component vẫn sống; dữ liệu chỉ được tải ở lần đầu nên chuyển khách không cập nhật; nhóm cần xác định cách phản ứng với thay đổi đầu vào.
Trang chi tiết đọc kích thước một phần tử trước khi view hoàn thành dựng DOM, nhận chiều rộng bằng không, nhưng đo sau khi tương tác thì đúng; nhóm cần rà thời điểm truy cập phần tử trong vòng đời.
Một biểu đồ đăng ký sự kiện resize ở ngữ cảnh toàn cục nhưng khi người dùng rời màn hình đối tượng biểu đồ không được thu hồi; nhóm cần kiểm tra việc đăng ký và hủy khi component bị phá hủy.
Component timer được tạo và hủy nhiều lần trong danh sách động, nhưng timer cũ vẫn tiếp tục gọi cập nhật sau khi hàng biến mất; nhóm cần tìm điểm bắt đầu và điểm dọn tài nguyên theo vòng đời.
Một subscription nằm trong service singleton được component tạo thêm mỗi lần mở trang, khiến thông báo xuất hiện nhiều bản; nhóm cần phân biệt vòng đời service và vòng đời của các subscription ở component.
Người viết component gọi thay đổi trạng thái trong một hook sau khi giao diện đã được kiểm tra khiến môi trường phát triển báo lỗi biểu thức bị đổi; nhóm cần rà thời điểm phát sinh thay đổi trạng thái.
Một bảng dùng ng-content để nhận ô tác vụ từ màn hình cha, nhưng component bảng cố chỉnh sửa DOM của nội dung được chiếu và làm mất handler của cha; nhóm cần xác định ranh giới sở hữu nội dung.
Component bộ chọn có thể được dùng bằng chuột nhưng các phím điều hướng không hoạt động, còn trạng thái chọn không phản ánh với trình đọc màn hình; nhóm cần kiểm tra hành vi truy cập theo hợp đồng component.
Nhóm viết wrapper cho một input tùy biến rồi tích hợp vào biểu mẫu, nhưng giá trị từ form không chảy tới wrapper và trạng thái touched không cập nhật; nhóm cần đánh giá cơ chế giao tiếp giữa control và form.
Hai form con trên trang đăng ký phát sự kiện xác nhận cùng lúc, khiến trạng thái tổng của component cha bị ghi đè; nhóm cần thiết kế giao ước sự kiện và trình tự xác nhận dữ liệu.
Một component bảng được dùng trong ba sản phẩm khác nhau và mỗi nơi tự định nghĩa trạng thái loading, empty, error khác biệt; nhóm cần xây bộ input và output nhất quán mà vẫn giữ khả năng tùy biến.
Khi người dùng nhấn nút lưu nhiều lần, component phát cùng sự kiện đầu ra tới cha, dẫn tới tạo ba bản ghi; nhóm cần rà trạng thái đang xử lý và nơi chịu trách nhiệm bảo vệ thao tác trùng.
Trong một danh sách nhiều cấp, component cháu phát sự kiện chỉnh sửa nhưng cha trên cùng không nhận được, còn nhóm đang truyền callback qua bốn tầng; nhóm cần đánh giá luồng tương tác giữa nhiều component.
Màn hình quản trị có hai panel dùng chung service lọc, một panel đổi bộ lọc khiến panel kia tự làm mới ngoài ý muốn; nhóm cần xác định khi nào nên dùng input từ cha và khi nào nên dùng trạng thái service.
Component cha hiển thị tổng đơn, còn con phát sự kiện xóa đơn nhưng vẫn giữ bản sao danh sách cũ khiến UI chớp lại mục vừa xóa; nhóm cần phân biệt dữ liệu nguồn và dữ liệu dẫn xuất ở hai cấp.
Một dialog tái sử dụng bị đóng bằng cách hủy component trước khi lưu kết quả thao tác cho cha, khiến thông tin người dùng chọn bị mất; nhóm cần xác định thứ tự phát kết quả và quản lý vòng đời hộp thoại.
Bản kiểm thử component gọi sự kiện click ngay sau khi tạo fixture, nhưng màn hình chưa phản ánh input nên assertion thất bại; nhóm cần phân biệt thiết lập dữ liệu, kích hoạt phát hiện thay đổi và tương tác DOM.
Người kiểm thử mock service dữ liệu trả về một tập cố định, nhưng một thay đổi mới làm component gửi hai request và nhận kết quả sai thứ tự; nhóm cần thiết kế test kiểm tra tương tác, không chỉ dữ liệu hiển thị.
Một component cha truyền danh sách vào component con, rồi nhận lại output khi người dùng chọn hàng; nhóm cần viết test xác nhận cả dữ liệu được render lẫn sự kiện gửi đúng mã của hàng được chọn.
Test cho một directive tooltip chỉ kiểm tra class CSS nhưng không xác nhận listener được dọn sau khi fixture bị hủy, khiến lỗi rò rỉ chỉ xuất hiện trong chạy nhiều test; nhóm cần bổ sung góc nhìn vòng đời.
Một pipe ngày tháng cho kết quả khác giữa máy lập trình viên và CI do locale mặc định khác nhau; nhóm cần kiểm soát môi trường test và các giả định về định dạng đầu ra.
Nhóm dùng service thật trong unit test component, khiến mỗi lần test lại thay đổi trạng thái tài khoản dùng chung và gây phụ thuộc thứ tự chạy; nhóm cần cô lập provider và dữ liệu giả cho từng ca.
Một test thất bại ngẫu nhiên vì tác vụ bất đồng bộ chưa hoàn tất khi assertion được chạy, dù component hoạt động đúng trên màn hình; nhóm cần xác định cách đồng bộ kiểm thử với promise hoặc observable.
Trong bộ test tích hợp, đổi input sau khi component được dựng không kích hoạt hành vi tương tự khi cha thật thay input; nhóm cần tái tạo đúng vòng đời cập nhật để kiểm chứng ngOnChanges hoặc tín hiệu đầu vào.
Một component mới dùng thư viện UI bên ngoài và phát sinh lỗi khi chạy TestBed vì provider hoặc directive phụ thuộc thiếu, dù màn hình thật chạy; nhóm cần cấu hình môi trường kiểm thử sát với phụ thuộc thực tế.
Khi component con đổi nội dung template nhưng vẫn giữ cùng API input/output, nhiều test dùng snapshot lỗi dù chức năng không đổi; nhóm cần cân nhắc kiểm tra hành vi thay vì phụ thuộc cấu trúc DOM mong manh.
Ứng dụng chỉ kiểm thử component độc lập nên không phát hiện lỗi khi nhiều component cùng dùng một service trạng thái trong màn hình thật; nhóm cần xây phép thử tương tác phù hợp với phạm vi chia sẻ.
Một màn hình sử dụng biểu thức template đọc trường quyền truy cập từ dữ liệu chưa kiểm chứng, khiến liên kết thao tác nhạy cảm hiện sai khi tải chậm; nhóm cần làm rõ trách nhiệm hiển thị và trạng thái chưa xác nhận.
Khi dự án bật kiểm tra type chặt chẽ cho template, nhiều màn hình phát hiện khả năng null của input từng bị bỏ qua; nhóm cần ưu tiên phân loại lỗi dữ liệu, hợp đồng component và sửa template an toàn.
Một bản cập nhật thư viện component làm sự kiện đầu ra đổi tên, khiến component cha không nhận được thao tác dù con vẫn hiển thị; nhóm cần kiểm tra tính tương thích hợp đồng và các phép thử tích hợp.