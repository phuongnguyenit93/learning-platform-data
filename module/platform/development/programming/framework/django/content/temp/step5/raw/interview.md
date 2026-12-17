Một nhóm phát triển Django chuyển từ ứng dụng thử nghiệm sang hệ thống quản lý học viên có nhiều phân hệ; bạn sẽ phân chia project và các app theo ranh giới nghiệp vụ như thế nào?
Bạn xác định nơi đặt quy tắc nghiệp vụ dùng chung giữa model, view và service để tránh các view phình lớn và khó kiểm thử ra sao?
Một ứng dụng Django có nhiều app tham chiếu model của nhau dẫn đến phụ thuộc vòng; bạn sẽ thiết kế lại quan hệ và giao diện tích hợp như thế nào?
Bạn tổ chức tệp settings cho môi trường phát triển, kiểm thử và production để tránh cấu hình sai và không lộ bí mật ra sao?
Bạn đánh giá vai trò của INSTALLED_APPS và thứ tự cấu hình khi một app cần mở rộng khả năng của app khác như thế nào?
Bạn phân biệt trách nhiệm của settings, cấu hình môi trường và hệ thống quản lý secret khi triển khai cùng mã nguồn tại nhiều nơi ra sao?
Bạn thiết kế cấu trúc đường dẫn và tên namespace cho hệ thống có cả trang quản trị nội bộ, trang công khai và API như thế nào?
Bạn giải thích vòng đời một HTTP request từ web server qua middleware, URL resolver, view và response trong Django bằng một tình huống thực tế như thế nào?
Bạn xác định điểm nên khởi tạo một kết nối hoặc tài nguyên dùng chung thay vì thực hiện công việc nặng trong AppConfig.ready như thế nào?
Bạn lựa chọn chạy Django qua WSGI hay ASGI khi ứng dụng có trang web thông thường và một số chức năng cần kết nối dài ra sao?
Bạn xử lý khác biệt giữa dữ liệu tĩnh của ứng dụng và tệp do người dùng tải lên từ góc độ cấu hình, lưu trữ và phân quyền như thế nào?
Bạn tổ chức thiết lập múi giờ và ngôn ngữ mặc định để lịch hẹn được lưu nhất quán nhưng hiển thị đúng theo người sử dụng ra sao?
Một nhóm dùng biến môi trường sai tên dẫn tới ứng dụng kết nối nhầm database thử nghiệm; bạn sẽ xây dựng quy trình phát hiện cấu hình không hợp lệ trước khi nhận request như thế nào?
Bạn thiết kế cách ghi nhận phiên bản ứng dụng và cấu hình không nhạy cảm để truy vết lỗi sau mỗi lần phát hành Django ra sao?
Bạn xác định những phần có thể tái sử dụng giữa nhiều project Django và kiểm soát phụ thuộc của chúng khi đóng gói nội bộ như thế nào?
Một hệ thống bán hàng có đơn, dòng đơn, sản phẩm và khách hàng; bạn thiết kế model và quan hệ khóa ngoại để bảo đảm dữ liệu lịch sử chính xác ra sao?
Bạn chọn on_delete cho quan hệ giữa đơn hàng và khách hàng khi doanh nghiệp cần lưu hóa đơn dù tài khoản khách bị vô hiệu hóa như thế nào?
Bạn phân biệt null và blank của một trường Django khi cho phép bỏ trống thông tin giao hàng nhưng vẫn phải xác thực đầu vào ra sao?
Bạn tổ chức choices và các trạng thái nghiệp vụ của đơn hàng để giá trị lưu trong database không phụ thuộc trực tiếp vào nhãn hiển thị như thế nào?
Bạn xây dựng quan hệ nhiều-nhiều có model trung gian khi một khóa học có nhiều giáo viên và mỗi phân công cần ngày bắt đầu, vai trò riêng ra sao?
Bạn thiết kế ràng buộc duy nhất theo nhiều cột để một học viên không được ghi danh hai lần vào cùng một lớp như thế nào?
Bạn lựa chọn CheckConstraint và validation ứng dụng khi số lượng sản phẩm không được âm, đồng thời cần thông báo lỗi dễ hiểu cho người dùng ra sao?
Bạn so sánh sự khác biệt giữa validator, phương thức clean của model và constraint cơ sở dữ liệu khi ngăn giá trị không hợp lệ như thế nào?
Một bảng giao dịch cần lưu số tiền có độ chính xác cao; bạn chọn kiểu trường và quy tắc làm tròn để tránh sai lệch tích lũy ra sao?
Bạn quyết định dùng JSONField hay tách thành model quan hệ khi một trường cấu hình cần lọc, thống kê và có schema tiến hóa theo thời gian như thế nào?
Một hệ thống đặt phòng có khoảng thời gian bắt đầu và kết thúc; bạn thiết kế quy tắc chống đặt trùng trong bối cảnh request đồng thời như thế nào?
Bạn mô hình hóa dữ liệu xóa mềm và xác định cách ngăn bản ghi đã xóa xuất hiện trong các quan hệ hoặc thống kê bình thường ra sao?
Bạn thiết kế manager và QuerySet tùy chỉnh để các quy tắc lọc dữ liệu đang hoạt động được dùng nhất quán mà không che mất dữ liệu kiểm toán như thế nào?
Một dự án dùng cùng một tên trường qua nhiều model nhưng ý nghĩa và quy tắc khác nhau; bạn xây dựng abstract model hay mixin theo tiêu chí nào?
Bạn tổ chức thời điểm tạo, sửa và người thực hiện thay đổi khi dữ liệu phải truy vết lịch sử nhưng không muốn đặt logic audit trong mọi view như thế nào?
Bạn xây dựng quan hệ cha con đệ quy cho danh mục sản phẩm và giới hạn vòng lặp khi người dùng thay đổi cấu trúc phân cấp ra sao?
Một hệ thống có người dùng thuộc nhiều tổ chức; bạn mô hình hóa quyền và bản ghi theo tenant để tránh lẫn dữ liệu giữa tổ chức như thế nào?
Bạn kiểm tra khác biệt giữa SQLite khi phát triển và PostgreSQL khi production có thể ảnh hưởng đến constraint, kiểu dữ liệu và truy vấn như thế nào?
Bạn chọn chỉ mục phù hợp cho truy vấn lọc theo trạng thái, chi nhánh và ngày tạo thay vì thêm index lên mọi trường ra sao?
Bạn xác định những trường hợp cần giữ dữ liệu lịch sử bất biến thay vì luôn sửa trực tiếp model hiện tại khi trạng thái sản phẩm đổi như thế nào?
Bạn phân biệt QuerySet lazy evaluation và thời điểm truy vấn thực sự chạy khi một danh sách được dùng ở nhiều bước xử lý như thế nào?
Một trang chi tiết đơn hàng phát sinh hàng chục truy vấn vì đọc khóa ngoại cho mỗi dòng đơn; bạn phát hiện và xử lý N+1 bằng select_related ra sao?
Một trang khóa học hiển thị danh sách học viên và các kỹ năng của từng người; bạn lựa chọn prefetch_related và kiểm tra số truy vấn như thế nào?
Bạn xây dựng truy vấn lọc với các điều kiện AND, OR và NOT phức tạp bằng Q object mà vẫn bảo đảm đúng thứ tự ưu tiên logic ra sao?
Một API cần tính tổng tiền và số dòng đơn cho từng khách; bạn sử dụng annotate và aggregate rồi kiểm tra lỗi nhân bản do join như thế nào?
Bạn xử lý truy vấn qua quan hệ nhiều-nhiều khiến một bản ghi xuất hiện nhiều lần và việc dùng distinct có thể ảnh hưởng hiệu năng ra sao?
Một báo cáo phải lọc bản ghi theo giá trị tổng hợp và điều kiện ngày; bạn phân biệt lọc trước và sau annotate để bảo toàn ý nghĩa thống kê như thế nào?
Bạn lựa chọn Subquery, Exists hoặc truy vấn hai bước khi tìm những học viên có bài nộp mới nhất mà không tạo truy vấn lặp theo từng dòng ra sao?
Bạn kiểm tra nguy cơ QuerySet quá lớn bị chuyển toàn bộ thành list và làm tăng bộ nhớ trong một tác vụ xuất báo cáo như thế nào?
Bạn sử dụng iterator và xử lý theo lô để quét hàng triệu bản ghi nhưng vẫn cân nhắc giới hạn kết nối và tải cơ sở dữ liệu ra sao?
Một thao tác cập nhật số dư thường bị mất lần tăng khi hai request đồng thời đọc cùng giá trị; bạn thiết kế cập nhật bằng F expression và transaction như thế nào?
Bạn dùng transaction.atomic để bảo đảm việc tạo đơn hàng, trừ tồn kho và ghi thanh toán cùng thành công hoặc cùng được hoàn tác ra sao?
Bạn kiểm tra điều kiện dùng select_for_update và mức cô lập của cơ sở dữ liệu khi hai nhân viên phê duyệt cùng một yêu cầu như thế nào?
Một thao tác bulk_update cập nhật nhiều bản ghi nhưng signal và phương thức save không chạy như mong đợi; bạn điều chỉnh thiết kế nghiệp vụ và kiểm thử ra sao?
Bạn phân biệt select_related và prefetch_related khi kết hợp nhiều khóa ngoại và quan hệ nhiều-nhiều để tránh tải thừa dữ liệu như thế nào?
Bạn sử dụng QuerySet.explain hoặc công cụ database để đánh giá một truy vấn Django chậm dù số dòng trả về rất ít ra sao?
Bạn tổ chức phân trang ở tầng ORM để tránh tải hết bản ghi và bảo đảm thứ tự kết quả ổn định khi dữ liệu liên tục được thêm như thế nào?
Một hệ thống đặt lịch lưu datetime theo UTC nhưng báo cáo theo ngày địa phương lệch kết quả gần nửa đêm; bạn thiết kế quy tắc lọc khoảng thời gian như thế nào?
Bạn phân biệt lưu dữ liệu nhiều bước trong một transaction với xử lý tác vụ ngoài như gửi email để tránh thông báo về bản ghi đã rollback ra sao?
Bạn quyết định khi nào nên dùng truy vấn SQL riêng hoặc chức năng database chuyên biệt thay vì cố biểu diễn mọi phép toán bằng ORM như thế nào?
Một tính năng mới cần thêm trường bắt buộc vào bảng có hàng triệu dòng đang phục vụ request; bạn lập kế hoạch migration không gián đoạn như thế nào?
Bạn phân biệt vai trò của makemigrations và migrate trong quy trình phát triển nhóm và triển khai nhiều môi trường ra sao?
Bạn kiểm tra file migration đã được tạo từ thay đổi model để bảo đảm không xóa nhầm cột hoặc đổi kiểu gây mất dữ liệu như thế nào?
Một migration dữ liệu cần gán giá trị ban đầu dựa trên model cũ; bạn sử dụng historical models để tránh lỗi khi code hiện tại đã thay đổi ra sao?
Bạn thiết kế lộ trình thêm một cột mới, chuyển dữ liệu và thay code đọc cột khi hai phiên bản ứng dụng cùng chạy trong rolling deployment như thế nào?
Bạn xử lý migration phụ thuộc vòng giữa hai app có khóa ngoại sang nhau mà vẫn duy trì thứ tự áp dụng rõ ràng ra sao?
Một migration thêm unique constraint thất bại do dữ liệu cũ có bản ghi trùng; bạn thiết kế bước làm sạch và kiểm tra trước khi áp constraint như thế nào?
Bạn đánh giá nguy cơ migration tạo index khóa bảng lâu trong giờ cao điểm và lựa chọn phương án vận hành theo cơ sở dữ liệu mục tiêu ra sao?
Bạn quyết định khi nào có thể squash migrations và những điều kiện nào cần kiểm tra trước khi xóa file migration cũ đã được áp dụng ra sao?
Một thành viên chỉnh sửa migration đã được triển khai ở production, khiến môi trường mới và cũ có lịch sử không giống nhau; bạn phục hồi tính nhất quán như thế nào?
Bạn phân biệt rollback code với rollback schema khi bản phát hành Django phải quay lại nhưng migration đã thay đổi dữ liệu như thế nào?
Bạn thiết kế bước kiểm tra migration còn chờ và trạng thái schema trước khi cho instance ứng dụng mới nhận lưu lượng ra sao?
Một migration chạy dữ liệu từng bản ghi khiến deploy kéo dài nhiều giờ; bạn phân tách xử lý theo lô và kiểm soát khả năng chạy lại như thế nào?
Bạn đánh giá cách thay đổi một trường khóa ngoại từ nullable sang bắt buộc khi vẫn có request từ phiên bản cũ chưa ghi trường đó ra sao?
Bạn lập kế hoạch thử migration trên dữ liệu gần giống production và đối chiếu thời gian chạy, dung lượng, khóa bảng như thế nào?
Một ứng dụng Django có URL sản phẩm theo slug nhưng slug có thể đổi; bạn thiết kế định tuyến và liên kết cũ để tránh trả 404 ngoài ý muốn như thế nào?
Bạn tổ chức include và namespace cho các app có cùng tên route detail hoặc create để phép reverse tạo URL không bị nhầm như thế nào?
Bạn chọn function-based view hay class-based view cho màn chỉnh sửa phức tạp nhiều bước dựa trên khả năng tái sử dụng và kiểm thử ra sao?
Bạn phân tích vòng đời get_queryset, get_context_data và form_valid trong generic class-based view để đặt logic đúng nơi như thế nào?
Một trang hiển thị dữ liệu theo tổ chức nhưng DetailView mặc định vẫn truy cập được bản ghi của tổ chức khác qua URL; bạn thiết kế get_queryset an toàn như thế nào?
Bạn phân biệt trả HTTP 404, 403 và 400 khi người dùng truy cập đối tượng không tồn tại, thiếu quyền hoặc gửi tham số sai như thế nào?
Một view cập nhật dữ liệu khi nhận GET qua đường dẫn cũ, khiến trình duyệt hoặc crawler vô tình kích hoạt thay đổi; bạn tổ chức lại phương thức HTTP ra sao?
Bạn xây dựng phân trang và tìm kiếm cho danh sách có hàng trăm nghìn bản ghi sao cho URL có thể chia sẻ và truy vấn không tốn tài nguyên quá mức như thế nào?
Bạn thiết kế chuyển hướng sau khi POST thành công theo mô hình Post/Redirect/Get để người dùng refresh không vô tình gửi lại biểu mẫu như thế nào?
Một view gọi API bên thứ ba lâu và người dùng đóng trình duyệt, nhưng request vẫn giữ tài nguyên database; bạn xác định cách dùng timeout và công việc nền như thế nào?
Bạn xây dựng luồng xử lý file upload lớn bằng Django để tránh nạp hết vào bộ nhớ và vẫn xác thực nội dung, kích thước, tên file ra sao?
Bạn phân biệt dữ liệu trả bằng HttpResponse, JsonResponse và StreamingHttpResponse trong các tình huống API, HTML và xuất file như thế nào?
Một view async gọi thư viện đồng bộ trong lúc lưu lượng tăng làm các request bị chậm; bạn phân tích ranh giới async và sync của Django như thế nào?
Bạn thiết kế xử lý lỗi thống nhất cho website và API mà không làm một client mong đợi JSON nhận nhầm trang HTML ra sao?
Bạn xác định vị trí đặt cache cho view công khai và quy tắc làm mất hiệu lực khi đối tượng liên quan thay đổi như thế nào?
Một trang template lặp qua đơn hàng rồi truy vấn chi tiết từng dòng để hiển thị; bạn chuyển logic chuẩn bị dữ liệu về view để tránh N+1 như thế nào?
Bạn áp dụng kế thừa template và các khối nội dung để nhiều trang dùng chung layout mà vẫn cho phép mỗi trang có cấu trúc riêng ra sao?
Bạn phân tích cơ chế escape mặc định của Django template khi hiển thị nội dung người dùng nhập và nguy cơ khi dùng bộ lọc safe như thế nào?
Một ứng dụng cho phép nhập nội dung HTML giới hạn trong bài viết, nhưng template đang hiển thị raw HTML không qua kiểm soát; bạn tổ chức bước làm sạch và hiển thị như thế nào?
Bạn chọn custom template filter hoặc inclusion tag khi một thành phần hiển thị lặp lại nhưng không nên chứa truy vấn database bên trong ra sao?
Bạn truyền dữ liệu trạng thái đăng nhập và các tùy chọn site qua context processor mà không tạo truy vấn tốn kém trên mọi trang như thế nào?
Một template hiển thị ngày giờ theo vùng của người dùng nhưng database lưu UTC; bạn tổ chức localization và timezone trong luồng render như thế nào?
Bạn sử dụng static template tag và cấu hình lưu trữ static files để asset vẫn được phục vụ đúng sau khi collectstatic ra sao?
Một lỗi template chỉ phát sinh với chuỗi Unicode dài hoặc giá trị None trong bản dịch; bạn xây dựng ca kiểm thử render và fallback như thế nào?
Bạn thiết kế trang lỗi 403, 404, 500 thân thiện mà không đưa thông tin exception nhạy cảm ra màn hình khi DEBUG tắt như thế nào?
Bạn lựa chọn Form và ModelForm khi biểu mẫu nhập thông tin không tương ứng một-một với các cột model như thế nào?
Bạn chỉ định các trường được phép sửa trong ModelForm để tránh người dùng gửi thêm trường như is_staff hoặc owner_id nhằm nâng quyền như thế nào?
Một form đặt lịch yêu cầu ngày kết thúc sau ngày bắt đầu; bạn xây dựng validation liên trường và gắn lỗi vào vị trí phù hợp ra sao?
Bạn phân biệt clean_<field>, clean toàn form và validation model khi cùng một quy tắc cần áp dụng từ form lẫn API như thế nào?
Bạn xử lý form được gửi lên với một trường choice đã bị thay đổi bên client sao cho lựa chọn ngoài danh sách không được chấp nhận ra sao?
Bạn thiết kế ModelForm dùng commit=False để gắn người tạo từ request mà không tin tưởng trường user do trình duyệt gửi như thế nào?
Một trang chỉnh sửa đơn chứa nhiều dòng sản phẩm có thể thêm và xóa động; bạn dùng formset hoặc inline formset và xác minh dữ liệu quản lý như thế nào?
Bạn bảo đảm thao tác lưu form chính và các formset liên quan diễn ra trong cùng transaction để không tạo bản ghi dở dang ra sao?
Bạn phân biệt form không hợp lệ do lỗi dữ liệu người dùng với lỗi database khi thiết kế phản hồi và giữ lại giá trị người dùng đã nhập như thế nào?
Một biểu mẫu đính kèm tệp hoạt động khi kiểm thử thủ công nhưng file không xuất hiện sau POST; bạn kiểm tra request.FILES và mã hóa multipart như thế nào?
Bạn kiểm tra ranh giới giữa validation của form ở server và kiểm tra HTML ở trình duyệt khi người dùng cố gửi request trực tiếp như thế nào?
Bạn thiết kế thông báo lỗi form dễ tiếp cận với người dùng bàn phím và screen reader trong màn tạo tài khoản như thế nào?
Một khách hàng bấm nút gửi đơn hai lần vì phản hồi chậm và tạo hai bản ghi; bạn thiết kế chống gửi trùng ở UI lẫn ràng buộc dữ liệu như thế nào?
Bạn xây dựng luồng điền biểu mẫu nhiều bước và lưu tạm khi người dùng rời trang, nhưng vẫn tránh giữ thông tin nhạy cảm quá lâu như thế nào?
Bạn tổ chức form đăng ký sử dụng email làm định danh đăng nhập và kiểm tra trùng trong bối cảnh nhiều request đến đồng thời ra sao?
Bạn cấu hình ModelAdmin để một nhân viên lọc đơn theo trạng thái, ngày và chi nhánh nhưng không tải toàn bộ bảng lớn như thế nào?
Bạn chọn list_display, list_filter và search_fields cho model có hàng triệu dòng, đồng thời kiểm tra truy vấn SQL được tạo ra sao?
Một trang changelist trong Django Admin bị chậm vì mỗi dòng hiển thị tên khách và nhiều quan hệ; bạn tối ưu queryset của ModelAdmin như thế nào?
Bạn thiết kế inline admin cho các dòng đơn hàng và giới hạn quyền xóa của người dùng không có vai trò quản lý ra sao?
Một nhân viên được xem bản ghi thuộc chi nhánh mình nhưng URL Admin trực tiếp vẫn mở được chi nhánh khác; bạn áp dụng lọc queryset và object permission như thế nào?
Bạn phân biệt readonly_fields trong Admin với kiểm soát quyền thật khi người dùng cố gửi POST sửa trường bị khóa như thế nào?
Một Admin action thay trạng thái hàng nghìn đơn nhưng có thể bỏ qua logic validation trong model; bạn thiết kế hành động an toàn và ghi audit như thế nào?
Bạn cấu hình autocomplete_fields cho quan hệ chứa hàng trăm nghìn khách hàng và bảo đảm endpoint gợi ý không tiết lộ dữ liệu ngoài phạm vi quyền ra sao?
Bạn quyết định khi nào cần xây dựng UI nghiệp vụ riêng thay vì mở rộng Django Admin thành giao diện chính cho tất cả người dùng như thế nào?
Một nhân viên xóa nhầm bản ghi trong Admin, dữ liệu liên quan bị cascade; bạn thiết kế quyền hạn, xác nhận và chiến lược khôi phục như thế nào?
Bạn thiết kế custom user model từ giai đoạn đầu để hỗ trợ đăng nhập theo email và mở rộng thuộc tính người dùng ra sao?
Một project đã triển khai với User mặc định và nay muốn đổi sang custom user model; bạn đánh giá rủi ro migration, khóa ngoại và dữ liệu hiện có như thế nào?
Bạn phân biệt xác thực danh tính, phân quyền theo nhóm và quyền trên từng đối tượng khi xây dựng ứng dụng quản lý hồ sơ nhân viên ra sao?
Bạn tổ chức login, logout và redirect sau đăng nhập để tránh redirect tới domain không đáng tin cậy như thế nào?
Một ứng dụng dùng session authentication trên trình duyệt nhưng form thay đổi dữ liệu gặp lỗi CSRF; bạn xác định bước kiểm tra cookie, token và middleware như thế nào?
Bạn phân tích rủi ro lưu thông tin phiên trong cookie và cách cấu hình Secure, HttpOnly, SameSite cùng thời hạn session ra sao?
Một người dùng được xóa khỏi nhóm quản trị trong khi phiên vẫn còn hiệu lực; bạn kiểm tra thời điểm cập nhật quyền và các cache liên quan như thế nào?
Bạn xây dựng luồng đặt lại mật khẩu bảo vệ token, thời hạn, giới hạn thử và không tiết lộ sự tồn tại của tài khoản ra sao?
Một hệ thống cho phép đăng nhập bằng tài khoản ngoài nhưng cần liên kết an toàn với tài khoản nội bộ đã tồn tại; bạn xác định tiêu chí xác minh sở hữu như thế nào?
Bạn thiết kế kiểm tra quyền xem và sửa bản ghi của từng tổ chức ngay trong QuerySet hoặc service thay vì chỉ ẩn nút trên template ra sao?
Một endpoint yêu cầu đăng nhập trả redirect HTML trong khi client API mong đợi status 401; bạn phân biệt giao thức xác thực giữa website và API như thế nào?
Bạn tổ chức audit của hành động nhạy cảm như đổi quyền hoặc xóa hồ sơ để lưu đủ dấu vết nhưng không ghi mật khẩu và token ra sao?
Bạn xử lý tình huống ứng dụng có nhiều máy chủ nhưng cookie session bị vô hiệu do mỗi máy dùng secret key khác nhau như thế nào?
Bạn xây dựng serializer của Django REST Framework để công khai đúng trường cần thiết và không cho client ghi trường owner hoặc status nội bộ ra sao?
Một API nhận dữ liệu nested để tạo đơn và nhiều dòng đơn cùng lúc; bạn thiết kế validation và transaction trong serializer như thế nào?
Bạn phân biệt Serializer và ModelSerializer khi API cần biểu diễn dữ liệu không khớp trực tiếp với model lưu trữ như thế nào?
Bạn lựa chọn APIView, generic views và ViewSet cho một tài nguyên có CRUD cùng hành động phê duyệt đặc thù ra sao?
Bạn tổ chức router và tên URL của ViewSet để API có đường dẫn nhất quán và không xung đột action tùy chỉnh như thế nào?
Một ListAPIView trả hàng nghìn hồ sơ liên quan tới nhiều model và xuất hiện N+1 ở serializer; bạn tối ưu get_queryset và đo số truy vấn như thế nào?
Bạn thiết kế pagination, filtering, ordering trên DRF khi trường sắp xếp có giá trị nhạy cảm hoặc chi phí truy vấn lớn ra sao?
Bạn phân biệt quyền truy cập endpoint với quyền xem một object cụ thể trong DRF và xác định chỗ phải áp dụng từng loại như thế nào?
Một người dùng gửi URL chi tiết bản ghi thuộc tenant khác và API vẫn trả dữ liệu vì queryset quá rộng; bạn thiết kế lọc queryset và permission như thế nào?
Bạn xử lý chênh lệch giữa SessionAuthentication và token authentication trong DRF đối với CSRF, trình duyệt và client di động ra sao?
Bạn phân biệt throttling của DRF với rate limiting ở gateway và những giới hạn của cả hai khi ngăn tấn công ra sao?
Bạn xây dựng quy ước lỗi validation của serializer để frontend có thể hiển thị lỗi theo từng trường mà không đọc chuỗi exception không ổn định như thế nào?
Một endpoint tạo tài nguyên thành công nhưng response vô tình chứa mật khẩu băm và dữ liệu nội bộ; bạn thiết kế serializer đầu vào và đầu ra ra sao?
Bạn thiết kế hỗ trợ phiên bản API khi có client cũ vẫn gửi tên trường trước đây nhưng ứng dụng mới cần kiểu dữ liệu khác như thế nào?
Một người dùng tải ảnh đại diện lên API với phần mở rộng hợp lệ nhưng nội dung file không đúng loại; bạn thiết kế kiểm tra và lưu trữ tệp an toàn ra sao?
Bạn tạo API documentation từ serializer và view nhưng action nghiệp vụ tùy chỉnh không xuất hiện trong schema; bạn xây dựng bước rà soát hợp đồng API như thế nào?
Bạn xử lý cập nhật một phần bằng PATCH với các trường null và trường vắng mặt để không vô tình xóa dữ liệu cũ ra sao?
Một client gửi lại POST tạo thanh toán sau timeout nhưng server có thể đã xử lý thành công; bạn thiết kế khóa idempotency và phản hồi khi retry như thế nào?
Bạn quyết định dùng nested serializer chỉ để đọc hay hỗ trợ ghi khi dữ liệu quan hệ có nhiều ràng buộc và quyền riêng ra sao?
Một API danh sách dùng cache chia sẻ và vô tình trả thông tin người dùng khác; bạn thiết kế key, phạm vi và invalidation cache như thế nào?
Bạn thiết kế kiểm thử quyền DRF theo ma trận người dùng ẩn danh, chủ sở hữu, nhân viên và quản trị viên với cùng tài nguyên như thế nào?
Bạn xây dựng test cho model và manager có constraint để xác minh hành vi thực tế của database chứ không chỉ gọi clean thủ công ra sao?
Bạn phân biệt TestCase và TransactionTestCase khi cần thử hành vi khóa dòng và giao dịch đồng thời trong Django như thế nào?
Bạn tổ chức fixture hoặc factory để tạo dữ liệu có quan hệ nhưng tránh test bị phụ thuộc vào khóa chính cố định như thế nào?
Một bài test view qua Django test client trả 200 dù template hiển thị sai quyền; bạn xây dựng các assert về nội dung, redirect và dữ liệu context như thế nào?
Bạn phân biệt RequestFactory với test client khi cần kiểm tra riêng logic view hay toàn bộ chuỗi middleware và session ra sao?
Bạn xây dựng bài test API DRF bao phủ authentication, permissions, serializer validation và mã status theo từng tình huống như thế nào?
Bạn kiểm tra truy vấn N+1 bằng assertNumQueries và thiết kế giới hạn truy vấn khi số lượng bản ghi tăng ra sao?
Một bài test chỉ chạy đúng với SQLite nhưng fail với PostgreSQL ở CI; bạn xác định cơ sở dữ liệu kiểm thử phù hợp với production như thế nào?
Bạn mock dịch vụ gửi email bên ngoài trong test tạo tài khoản để vẫn xác minh tác động mà không thực hiện kết nối thật như thế nào?
Một test migration dữ liệu cần xác minh chuyển từ schema cũ sang mới mà không phụ thuộc trực tiếp vào định nghĩa model mới nhất; bạn xây dựng trường hợp thử như thế nào?
Bạn kiểm thử trường hợp hai request đồng thời đăng ký cùng một tài nguyên để xác nhận constraint và transaction không cho phép dữ liệu trùng ra sao?
Bạn tổ chức test upload file để kiểm tra loại file, kích thước và quyền truy cập nhưng không để lại tệp trong storage sau khi kết thúc như thế nào?
Bạn kiểm tra hành vi một view khi settings thay đổi theo môi trường bằng kỹ thuật override settings và bảo đảm test không làm rò cấu hình sang bài khác ra sao?
Một test bị lỗi ngẫu nhiên do thời gian hiện tại và múi giờ máy CI khác máy local; bạn thiết kế dữ liệu thời gian và kiểm soát đồng hồ trong test như thế nào?
Bạn xây dựng pipeline kiểm thử theo các mức unit, database integration và smoke test để phát hiện lỗi sớm mà không làm CI quá chậm ra sao?
Bạn xác định tiêu chí coverage cho các nhánh quyền và xử lý lỗi thay vì chỉ đo tỷ lệ dòng code đã chạy trong hệ thống Django như thế nào?
Bạn cấu hình DEBUG, ALLOWED_HOSTS và SECRET_KEY cho production để vừa phục vụ domain hợp lệ vừa không làm lộ chi tiết lỗi ra sao?
Bạn lựa chọn web server, WSGI hoặc ASGI process manager và reverse proxy khi triển khai Django trên Linux theo lưu lượng dự kiến như thế nào?
Một ứng dụng chạy với runserver khi phát triển nhưng chịu tải kém và mất request trong production; bạn thiết kế cấu hình tiến trình phục vụ và giới hạn tài nguyên như thế nào?
Bạn tổ chức collectstatic và kho chứa static files để CSS, JavaScript và ảnh build có thể được cache lâu mà không sai phiên bản ra sao?
Bạn phân biệt nơi lưu media của người dùng với static assets của ứng dụng khi nhiều instance Django cùng nhận upload như thế nào?
Một bản phát hành thay đổi model và code đồng thời trong môi trường rolling deployment; bạn thiết kế thứ tự migration, phát hành và rollback như thế nào?
Một ứng dụng đứng sau HTTPS reverse proxy nhưng Django nghĩ request là HTTP và tạo redirect lặp; bạn kiểm tra nguồn header tin cậy và cấu hình proxy như thế nào?
Bạn cấu hình cookie bảo mật, HSTS, CSRF trusted origins và chính sách HTTPS trong nhiều môi trường để tránh nới lỏng production ra sao?
Một hệ thống Django mở rộng lên nhiều container, nhưng cache cục bộ và session làm người dùng nhận trạng thái không nhất quán; bạn thiết kế lưu trữ dùng chung như thế nào?
Bạn thiết kế health checks cho ứng dụng Django để phân biệt tiến trình còn sống với khả năng phục vụ khi database hoặc cache chưa sẵn sàng ra sao?
Một công việc gửi email được kích hoạt sau request nhưng bị mất khi worker web restart; bạn thiết kế tác vụ nền và cơ chế giao nhận đáng tin cậy như thế nào?
Bạn đánh giá cách quản lý database connections khi tăng số web worker có thể làm vượt giới hạn kết nối của PostgreSQL ra sao?
Bạn xây dựng structured logging và correlation ID để theo dõi lỗi từ request qua ORM và hàng đợi tác vụ mà vẫn không ghi dữ liệu nhạy cảm như thế nào?
Một endpoint Django phản hồi chậm khi số đơn tăng nhưng CPU vẫn thấp; bạn thiết kế phương pháp đo query, index, template và thời gian mạng ra sao?
Bạn lựa chọn mức cache ở template, view hoặc dữ liệu truy vấn khi các kết quả chứa thông tin riêng theo người dùng như thế nào?
Bạn thiết kế kế hoạch đo tải và kiểm soát độ trễ p95, tỷ lệ lỗi, sử dụng bộ nhớ trước khi mở hệ thống Django cho người dùng thật như thế nào?
Một ứng dụng Django nhận SIGTERM khi deploy nhưng request ghi dữ liệu đang xử lý dở; bạn tổ chức graceful shutdown và timeout với proxy như thế nào?
Bạn xác định cách phát hiện và sửa lỗi 404 của static files chỉ xuất hiện sau collectstatic trong image container như thế nào?
Bạn thiết kế cơ chế cung cấp secret database cho container mà không ghi giá trị vào Dockerfile, source code hoặc log khởi động ra sao?
Một migration production gặp lỗi và chỉ một nửa instance mới đã nhận traffic; bạn tổ chức dừng phát hành, kiểm tra tình trạng schema và phục hồi an toàn như thế nào?
Một ứng dụng Django cần phát hành trên hai môi trường có phiên bản Python và package khác nhau; bạn kiểm soát dependency và tính tái lập build như thế nào?
Bạn lựa chọn canary release, smoke tests và tiêu chí rollback cho một bản Django mới có thay đổi xác thực và API nhạy cảm như thế nào?
Bạn xây dựng tài liệu bàn giao triển khai Django gồm settings cần thiết, migration, backup, static/media, monitoring và quy trình khôi phục sự cố như thế nào?
