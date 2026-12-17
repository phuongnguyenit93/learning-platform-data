Khi một yêu cầu HTTP đến trang danh sách trong ASP.NET Core MVC, bạn sẽ giải thích đường đi từ định tuyến tới action, lựa chọn view và kết xuất HTML trên máy chủ như thế nào?
Một nhóm đang cân nhắc dùng MVC Controller hay Razor Pages cho màn hình chỉnh sửa hồ sơ có một cặp GET và POST, bạn sẽ so sánh cách tổ chức trách nhiệm và khả năng bảo trì ra sao?
Controller trả về View với tên mặc định nhưng hệ thống báo không tìm thấy tệp Razor, bạn sẽ kiểm tra quy ước tìm view, cấu trúc thư mục và trường hợp chỉ định đường dẫn như thế nào?
Hai action cùng có mẫu định tuyến phù hợp cho URL chi tiết sản phẩm, gây kết quả không rõ ràng khi truy cập, bạn sẽ xác định nguyên nhân và thiết kế lại route ra sao?
Một URL có mã sản phẩm chứa ký tự đặc biệt nhưng action nhận tham số bị cắt hoặc không khớp, bạn sẽ kiểm tra cách tạo URL, mã hóa giá trị và ràng buộc route như thế nào?
Màn hình chi tiết có tham số id tùy chọn nhưng khi thiếu id lại hiển thị dữ liệu nhầm bản ghi, bạn sẽ xác định điều kiện đầu vào và phản hồi thích hợp của action như thế nào?
Ứng dụng có hai khu vực Quản trị và Khách hàng cùng có Controller tên Orders, bạn sẽ tổ chức Area và tạo liên kết để tránh điều hướng nhầm như thế nào?
Một link trên menu bị chuyển tới action trùng tên ở Controller hiện tại thay vì Controller đích, bạn sẽ kiểm tra Tag Helper tạo đường dẫn và các route value ngầm định ra sao?
Khi thay đổi đường dẫn trang Razor Pages, nhiều liên kết tạo bằng chuỗi cố định bị lỗi, bạn sẽ tổ chức liên kết theo trang và dữ liệu định tuyến để giảm phụ thuộc URL tĩnh như thế nào?
Một trang Razor Pages nằm trong thư mục quản trị nhưng liên kết từ trang chủ bỏ qua Area, bạn sẽ kiểm tra cách chỉ định khu vực, đường dẫn trang và tham số route ra sao?
Người dùng thay đổi bộ lọc và số trang của danh sách bằng form GET, nhưng sau khi bấm Tìm kiếm thì các tiêu chí khác biến mất, bạn sẽ thiết kế tên tham số và trạng thái URL thế nào?
Một form tạo sản phẩm dùng POST trả ngay trang thành công; người dùng làm mới trình duyệt và vô tình tạo thêm bản ghi, bạn sẽ tổ chức luồng chuyển trang sau ghi dữ liệu ra sao?
Khi submit biểu mẫu chỉnh sửa không hợp lệ, Controller chuyển hướng sang một action GET và mọi lỗi cùng dữ liệu người dùng vừa nhập biến mất, bạn sẽ xử lý phản hồi form thế nào?
Một action nhận tham số ProductId nhưng input của biểu mẫu lại gửi tên Id, khiến model binder tạo giá trị mặc định, bạn sẽ kiểm tra quy tắc khớp tên và nguồn dữ liệu như thế nào?
Trong Razor Pages, thuộc tính PageModel được hiển thị trên form nhưng luôn nhận null ở OnPostAsync, bạn sẽ kiểm tra cách khai báo binding và tên trường sinh ra từ template ra sao?
Bộ lọc tìm kiếm của Razor Pages cần được lấy từ query string trong yêu cầu GET, bạn sẽ quyết định dùng handler parameter hay thuộc tính bind có hỗ trợ GET như thế nào?
Một trang Razor Pages có thao tác Lưu nháp và Gửi duyệt, nhưng hai nút đều gọi nhầm cùng handler, bạn sẽ thiết kế named handler và liên kết từ form thế nào?
Trang tài khoản chứa hai form POST đổi mật khẩu và cập nhật hồ sơ, nhưng kết quả validation của một form lại hiển thị ở form kia, bạn sẽ phân tách handler và model đầu vào ra sao?
Sau khi đổi tên handler Razor Pages, một nút vẫn trả về trang nhưng không chạy logic dự kiến, bạn sẽ kiểm tra tên phương thức xử lý và thuộc tính chọn handler trên nút thế nào?
Biểu mẫu đặt hàng có danh sách nhiều dòng sản phẩm, nhưng sau submit Controller chỉ nhận dòng đầu tiên, bạn sẽ giải thích quy ước đặt tên input cho collection và cách binder dựng danh sách ra sao?
Người dùng xóa dòng giữa trong biểu mẫu động rồi thêm dòng mới, khiến binder bỏ qua một số phần tử có chỉ số bị hở, bạn sẽ thiết kế chiến lược định danh hoặc index cho collection thế nào?
Một checkbox xác nhận điều khoản xuất hiện đúng trên form nhưng phía máy chủ luôn nhận false trong một số trường hợp, bạn sẽ kiểm tra tên trường, dữ liệu gửi và phần input phụ của Tag Helper ra sao?
Form nhập ngày sinh dùng định dạng ngày địa phương nhưng máy chủ chạy với culture khác nên ModelState báo sai định dạng, bạn sẽ kiểm tra chuyển đổi giá trị và cấu hình culture ra sao?
Người dùng nhập số tiền có dấu phẩy phân cách thập phân nhưng action nhận lỗi chuyển kiểu, bạn sẽ kiểm tra định dạng HTML, culture phía máy chủ và cách chuẩn hóa số như thế nào?
Controller dùng trực tiếp entity có thuộc tính quản trị để binding dữ liệu POST công khai, bạn sẽ thiết kế input ViewModel để giảm nguy cơ ghi nhầm những trường không được phép sửa ra sao?
Một người sửa giá trị của hidden input OwnerId trước khi gửi form, làm dữ liệu được cập nhật cho tài khoản khác, bạn sẽ phân biệt dữ liệu người dùng gửi và quyền sở hữu xác minh ở máy chủ như thế nào?
Action chỉnh sửa nhận cả id trên URL lẫn id trong body và hai giá trị khác nhau, bạn sẽ quy định nguồn danh tính bản ghi và kiểm tra bất nhất thế nào trước khi lưu?
Một trường email có Data Annotation nhưng giá trị không hợp lệ vẫn được lưu khi POST, bạn sẽ tìm chỗ kiểm tra ModelState và tổ chức nhánh xử lý lỗi trong action ra sao?
Ứng dụng có validation phía trình duyệt nhưng người dùng tắt JavaScript vẫn gửi được dữ liệu không hợp lệ, bạn sẽ phân vai validation phía client và phía server như thế nào?
Biểu mẫu hiển thị thông báo tổng quan lỗi nhưng người dùng không biết trường nào phải sửa, bạn sẽ kết hợp validation summary, thông báo theo trường và nhãn input ra sao?
Dịch vụ nghiệp vụ từ chối đơn hàng vì tồn kho không đủ mặc dù mọi thuộc tính đều hợp lệ, bạn sẽ đưa lỗi vào ModelState và hiển thị thông báo phù hợp với form như thế nào?
Một action trả lại view sau validation lỗi nhưng danh sách tỉnh thành trong dropdown biến mất, bạn sẽ thiết kế việc nạp lại dữ liệu lựa chọn cho nhánh phản hồi không hợp lệ ra sao?
Người dùng sửa một giá trị đầu vào không hợp lệ, Controller chuẩn hóa giá trị trên model rồi trả view nhưng ô input vẫn hiển thị giá trị cũ, bạn sẽ kiểm tra thứ tự ưu tiên ModelState ra sao?
Biểu mẫu đặt lịch cần bảo đảm ngày kết thúc lớn hơn ngày bắt đầu, bạn sẽ tổ chức quy tắc validation liên quan nhiều trường và cung cấp lỗi đúng vị trí như thế nào?
Khi kiểm tra tên người dùng phải gọi dịch vụ bên ngoài, bạn sẽ thiết kế validation bất đồng bộ và nhánh phản hồi lỗi để tránh phụ thuộc hoàn toàn vào script trình duyệt ra sao?
Một trường bắt buộc nằm bên trong đối tượng con nhưng thông báo lỗi lại hiển thị ở đường dẫn khác tên input, bạn sẽ kiểm tra prefix của model binding và khóa ModelState như thế nào?
Ứng dụng hỗ trợ nhiều ngôn ngữ nhưng thông báo validation tự sinh vẫn chỉ có tiếng Anh, bạn sẽ quản lý nội dung lỗi và tên hiển thị trường theo culture như thế nào?
Form đăng ký có nhiều trường tùy điều kiện, nhưng validation áp quy tắc bắt buộc cho cả những trường không được hiển thị, bạn sẽ thiết kế model và quy tắc theo trạng thái nghiệp vụ ra sao?
Một action POST gặp lỗi chuyển kiểu dữ liệu và model binder dùng giá trị mặc định, nhưng nhóm phát triển chỉ kiểm tra model khác null, bạn sẽ giải thích vai trò của ModelState trong quyết định xử lý thế nào?
Trang tạo hồ sơ tải ảnh đại diện, nhưng action luôn nhận file null mặc dù người dùng đã chọn tệp, bạn sẽ kiểm tra enctype, tên trường và IFormFile trong model binding như thế nào?
Một form cho phép tải nhiều tệp đính kèm nhưng người dùng gửi tệp lớn bất thường, bạn sẽ kiểm tra giới hạn kích thước, xác thực nội dung và thông báo lỗi khi quá hạn mức ra sao?
Khi lưu tệp tải lên, nhóm dùng trực tiếp tên tệp do người dùng gửi vào đường dẫn trên máy chủ, bạn sẽ thiết kế đặt tên an toàn và cách kiểm tra loại tệp để tránh rủi ro như thế nào?
Người dùng mở lại trang sau một lần POST thành công và thấy thông báo tạo đơn biến mất, bạn sẽ cân nhắc TempData và Post/Redirect/Get để hiển thị thông báo sau chuyển hướng ra sao?
Một thông báo lưu thành công phải tồn tại qua hai lần chuyển hướng nhưng biến mất trước khi tới trang cuối, bạn sẽ đánh giá vòng đời đọc, giữ và xóa dữ liệu TempData như thế nào?
Nhóm đưa danh sách sản phẩm lớn vào ViewBag rồi chuyển hướng tới action khác, khiến dữ liệu không còn, bạn sẽ phân biệt phạm vi của ViewData, ViewBag, TempData và dữ liệu bền vững ra sao?
Sau khi chỉnh sửa dữ liệu thành công, action trả View chi tiết ngay nhưng URL trình duyệt vẫn là đường dẫn POST; bạn sẽ thiết kế chuyển hướng và URL kết quả theo Post/Redirect/Get như thế nào?
Một trang danh sách giữ bộ lọc trong query string, nhưng sau khi sửa một dòng rồi quay lại thì người dùng mất bộ lọc và vị trí trang, bạn sẽ bảo toàn ngữ cảnh điều hướng như thế nào?
Người dùng quay lại bằng nút Back sau khi gửi form và trình duyệt yêu cầu xác nhận gửi lại dữ liệu, bạn sẽ giải thích nguyên nhân và cách thiết kế luồng GET/POST để giảm tình trạng này ra sao?
Một Razor view hiển thị dữ liệu người dùng dưới dạng HTML thô để giữ định dạng, nhưng dữ liệu chứa script lạ, bạn sẽ phân tích mã hóa đầu ra mặc định và rủi ro khi bỏ qua nó như thế nào?
Ứng dụng cần hiển thị phần văn bản có định dạng do người dùng nhập, bạn sẽ phân biệt nhu cầu lưu nội dung, làm sạch HTML và cách hiển thị an toàn trong Razor như thế nào?
Trang quản trị có form POST thay đổi vai trò nhưng thiếu cơ chế bảo vệ chống yêu cầu giả mạo từ trang khác, bạn sẽ áp dụng anti-forgery và kiểm tra token ở đâu như thế nào?
Một form AJAX gửi dữ liệu tới action có kiểm tra anti-forgery nhưng nhận lỗi từ chối dù người dùng đăng nhập hợp lệ, bạn sẽ tìm nguyên nhân và cách truyền token thích hợp ra sao?
Trang có nhiều form POST độc lập trong các card, nhưng token và action đích bị gán nhầm giữa các form sau refactor, bạn sẽ kiểm tra cấu trúc HTML và cách sinh Tag Helper như thế nào?
Một nhóm đặt form tạo bình luận bên trong form chỉnh sửa bài viết, khiến trình duyệt gửi sai trường và nút submit kích hoạt không đúng, bạn sẽ phân tích hạn chế của HTML form lồng nhau ra sao?
Hai trường input khác nhau vô tình có cùng thuộc tính name sau khi tách partial view, làm dữ liệu binder nhận không đúng, bạn sẽ kiểm tra tên, prefix và hợp đồng đầu vào thế nào?
Trang chi tiết dùng các input readonly và disabled, nhưng khi POST phía máy chủ không nhận được một số giá trị, bạn sẽ giải thích khác biệt dữ liệu được gửi và cách xác minh giá trị đáng tin cậy ra sao?
Một nút xóa dữ liệu được triển khai bằng liên kết GET vì thuận tiện, khiến trình duyệt hoặc bot có thể kích hoạt ngoài ý muốn, bạn sẽ thiết kế phương thức HTTP và xác nhận thao tác thế nào?
Người dùng gửi liên tục form đặt hàng khi mạng chậm và phát sinh hai đơn trùng, bạn sẽ phối hợp trạng thái gửi ở UI với biện pháp chống thực thi trùng phía máy chủ như thế nào?
Một URL chuyển hướng được lấy trực tiếp từ returnUrl do người dùng gửi, khiến ứng dụng có thể điều hướng ra website lạ, bạn sẽ xác thực đích và chọn cách chuyển hướng an toàn như thế nào?
Một action kiểm tra vai trò chỉ để ẩn nút Sửa trong Razor nhưng người dùng vẫn gọi URL POST bằng tay, bạn sẽ xác định lớp nào phải thực thi kiểm soát quyền ra sao?
Hai người dùng cùng truy cập đường dẫn sửa hồ sơ, nhưng một người không có quyền đọc dữ liệu, bạn sẽ thiết kế phản hồi và kiểm tra quyền trước khi kết xuất view như thế nào?
Một trang Razor Pages kiểm tra quyền trong handler GET nhưng bỏ kiểm tra ở handler POST cập nhật, bạn sẽ thiết kế kiểm soát quyền xuyên suốt các điểm vào như thế nào?
Một ứng dụng cache HTML của trang hồ sơ cá nhân để tăng tốc, nhưng người dùng sau nhìn thấy tên của người trước, bạn sẽ đánh giá phạm vi cache và dữ liệu phụ thuộc tài khoản ra sao?
Khi dữ liệu đơn hàng được lấy theo mã trên query string, bạn sẽ xác định các ràng buộc quyền truy cập theo tài khoản để tránh lộ dữ liệu của người khác như thế nào?
Một form sửa giá trị đơn hàng cho phép người dùng gửi những trường ngoài dự kiến bằng công cụ trình duyệt, bạn sẽ phòng tránh overposting bằng model và quy tắc cập nhật từng thuộc tính như thế nào?
Nhóm muốn tạo layout chung cho mọi trang nhưng một số màn hình cần menu phụ hoặc script đặc thù, bạn sẽ thiết kế _Layout, section và cơ chế tùy biến phù hợp thế nào?
Một view con không tìm thấy Tag Helper mặc dù view chính sử dụng bình thường, bạn sẽ kiểm tra phạm vi áp dụng của _ViewImports và các chỉ thị Razor ra sao?
Một trang Razor bị kết xuất với layout khác sau khi chuyển tệp sang thư mục mới, bạn sẽ kiểm tra quy tắc _ViewStart và cách chọn layout của trang như thế nào?
Nhóm tái sử dụng khối HTML hiển thị thông tin khách trong nhiều màn hình, bạn sẽ quyết định khi nào dùng partial view và dữ liệu đầu vào rõ ràng thay vì sao chép markup ra sao?
Một partial hiển thị bộ lọc sản phẩm cần thêm dữ liệu riêng lấy từ cơ sở dữ liệu, bạn sẽ so sánh trách nhiệm của partial và View Component khi thiết kế thành phần chung như thế nào?
Một View Component hiển thị giỏ hàng được gọi trên nhiều trang nhưng mỗi lần kết xuất lại truy vấn dữ liệu riêng, bạn sẽ phân tích vòng đời dịch vụ và chi phí truy vấn của thành phần ra sao?
Một trang sử dụng editor template cho đối tượng con nhưng các trường nhập không nhận đúng dữ liệu sau POST, bạn sẽ kiểm tra cách tạo tên trường và prefix cho mô hình lồng nhau như thế nào?
Khi dùng Tag Helper asp-for cho trường nhập, bạn sẽ giải thích cách liên kết giữa name, id, nhãn và thông báo validation để tránh sai lệch so với model như thế nào?
Một dropdown dùng asp-for và asp-items nhưng sau khi ModelState không hợp lệ, mục được chọn biến mất hoặc thành mặc định, bạn sẽ kiểm tra danh sách lựa chọn và giá trị binding ra sao?
Một liên kết chi tiết được tạo bằng asp-controller, asp-action và asp-route-id nhưng mã đơn thực tế nằm trong query string thay vì segment dự kiến, bạn sẽ kiểm tra mẫu route như thế nào?
Một Razor Page có đường dẫn tùy biến nhận mã sản phẩm ở segment, nhưng form chuyển trang chỉ gửi mã trong body POST, bạn sẽ thiết kế hợp đồng route và handler nhận dữ liệu thế nào?
Khi dùng anchor Tag Helper để tạo liên kết phân trang, bạn sẽ giữ lại các tham số tìm kiếm và sắp xếp hiện tại mà không nối chuỗi URL thủ công như thế nào?
Một giao diện danh sách dùng partial để hiển thị mỗi hàng, nhưng việc chuẩn bị dữ liệu và gọi helper lặp lại làm trang tải chậm, bạn sẽ kiểm tra ranh giới render và hiệu năng phía máy chủ ra sao?
Một bảng có định dạng tiền tệ theo vùng nhưng người dùng ở hai locale thấy dấu phân cách không nhất quán, bạn sẽ áp dụng culture cho dữ liệu hiển thị và nhập liệu như thế nào?
Một nhóm muốn mọi thông báo lỗi validation có liên kết tới ô nhập và được đọc bằng trình hỗ trợ truy cập, bạn sẽ kiểm tra cấu trúc nhãn, id và thông báo lỗi trong HTML được kết xuất ra sao?
Một trang có hai nút submit Lưu và Lưu rồi tiếp tục trên cùng form MVC, nhưng action không biết nút nào được bấm, bạn sẽ thiết kế giá trị gửi đi và phân nhánh xử lý thế nào?
Khi một action GET tải quá nhiều dữ liệu vào view và người dùng chỉ xem trang đầu, bạn sẽ lựa chọn phân trang và truy vấn theo nhu cầu để giảm thời gian kết xuất HTML như thế nào?
Một Controller inject dịch vụ dữ liệu và gọi truy vấn đồng bộ lâu trong mỗi yêu cầu, khiến nhiều người dùng thấy trang chậm, bạn sẽ phân biệt tối ưu truy vấn và bất đồng bộ ở tầng action ra sao?
Một action trả view với ModelState không hợp lệ nhưng HTTP status vẫn thành công, khiến công cụ giám sát chỉ báo 200; bạn sẽ thiết kế chỉ số quan sát nghiệp vụ và log phù hợp thế nào?
Một bài unit test gọi trực tiếp action tạo sản phẩm nhưng không tái hiện lỗi model binding thực tế, bạn sẽ phân biệt kiểm thử logic action với kiểm thử tích hợp HTTP như thế nào?
Khi kiểm thử form POST bằng WebApplicationFactory, bạn sẽ xác nhận tên trường, dữ liệu anti-forgery và kết quả chuyển hướng mà không phụ thuộc vào máy chủ bên ngoài ra sao?
Một bài integration test mong nhận trang kèm lỗi validation nhưng kết quả lại là redirect, bạn sẽ xác định cách kiểm tra ModelState và nội dung HTML trả về như thế nào?
Một bài test kiểm tra thành công form tạo đơn nhưng tự động theo redirect nên không thấy mã 302 ban đầu, bạn sẽ điều chỉnh phạm vi theo dõi chuyển hướng và kiểm tra URL đích ra sao?
Khi kiểm thử Razor Pages có hai named handler trên cùng trang, bạn sẽ thiết kế request riêng cho từng handler và xác minh rằng dữ liệu chỉ được cập nhật ở nhánh phù hợp như thế nào?
Một màn hình quản trị chỉ lỗi khi URL có Area cụ thể, bạn sẽ thiết kế test định tuyến và phân quyền cho cùng tên Controller ở nhiều Area khác nhau như thế nào?
Một giao diện sau refactor hiển thị đúng trên desktop nhưng thông báo lỗi input không nhìn thấy trên điện thoại, bạn sẽ lập kiểm thử trình duyệt cho các nhánh validation và bố cục ra sao?
Khi một lần submit thất bại vì dịch vụ lưu không khả dụng, bạn sẽ phân biệt lỗi hệ thống và lỗi nhập liệu, bảo toàn dữ liệu form và cho phép thử lại an toàn như thế nào?
Một bản phát hành thay đổi điều kiện bắt buộc của form nhưng tài liệu và thông báo lỗi ở các Razor Pages chưa đồng nhất, bạn sẽ thiết kế phép kiểm tra hồi quy cho các luồng nhập và chuyển trang ra sao?