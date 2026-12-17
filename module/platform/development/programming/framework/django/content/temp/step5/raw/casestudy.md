Một sàn bán sách xây bằng Django cần lưu sách, tác giả và nhà xuất bản; bản thiết kế Model hiện lưu tên tác giả bằng văn bản trong từng sách nên cùng một tác giả xuất hiện với nhiều cách viết khác nhau.
Một nền tảng đào tạo có khóa học, bài học và học viên; đội phát triển chưa thống nhất quan hệ ForeignKey và ManyToMany khiến việc thống kê học viên của từng khóa trở nên khó kiểm soát.
Một ứng dụng quản lý cửa hàng có sản phẩm thuộc nhiều danh mục; thay đổi danh mục chính đang vô tình xóa quan hệ với các danh mục phụ vì thiết kế dữ liệu chỉ cho phép một khóa ngoại.
Một hệ thống đặt phòng cho phép mỗi khách có nhiều địa chỉ liên hệ, nhưng nhóm đã thêm năm cột địa chỉ trực tiếp vào Model khách hàng và gặp khó khi số địa chỉ tăng.
Một trang thương mại điện tử dùng FloatField để lưu đơn giá và chiết khấu; các phép cộng qua nhiều dòng hóa đơn tạo chênh lệch vài đồng với số tiền thanh toán.
Ứng dụng bảo trì thiết bị lưu thời gian xảy ra sự cố theo giờ địa phương nhưng máy chủ chạy UTC; các báo cáo khi đổi múi giờ hiển thị cùng sự cố ở hai ngày khác nhau.
Một hệ thống nhiều tổ chức dùng chung bảng dữ liệu; bản ghi hợp đồng mới có mã hợp đồng duy nhất trong mỗi tổ chức nhưng ràng buộc hiện tại lại bắt mã phải duy nhất trên toàn hệ thống.
Một ứng dụng giao hàng cho phép hai khách cùng số điện thoại dự phòng nhưng Model lại đặt unique trên trường này, khiến bản ghi hợp lệ bị từ chối.
Một kho hàng cần quản lý các trạng thái nhập, đang bán và ngừng bán; dữ liệu cũ lưu trạng thái bằng các chuỗi tùy ý nên truy vấn lọc bỏ sót nhiều sản phẩm.
Một trang tin có chuyên mục lồng nhau; nhân viên tạo ra một chuyên mục tự tham chiếu dẫn tới vòng lặp vô hạn khi dựng cây chuyên mục trên giao diện.
Một trang tuyển dụng dùng slug để tạo URL tin tuyển, nhưng hai tin ở hai thành phố có tiêu đề giống nhau khiến tạo slug trùng và không thể lưu bài mới.
Một hệ thống CRM muốn lưu tùy chọn bổ sung của khách dưới dạng JSONField; bộ lọc báo cáo theo thuộc tính trong JSON trở nên chậm và dữ liệu nhập có cấu trúc không đồng nhất.
Một ứng dụng bán vé phải lưu lịch sử giá tại thời điểm mua; trang hóa đơn hiện đọc trực tiếp giá của sự kiện nên hóa đơn cũ thay đổi khi người quản trị sửa giá bán.
Một trang khảo sát cần xóa câu trả lời sau thời hạn nhưng vẫn giữ bản khảo sát và các thống kê tổng hợp; quan hệ xóa giữa các Model chưa được thống nhất.
Một trang công việc cho phép nhân viên đổi trạng thái nhiệm vụ; bảng hiện chỉ lưu trạng thái cuối cùng nên người quản lý không biết ai đã đổi hoặc đổi vào lúc nào.
Một ứng dụng đặt lịch định thêm custom user model khi đã có hàng trăm migration và dữ liệu tài khoản; nhóm chưa đánh giá tác động lên khóa ngoại, đăng nhập và lịch sử triển khai.
Một hệ thống bán hàng có người mua và người nhận hàng khác nhau; thiết kế hiện tái sử dụng cùng một trường người dùng khiến đơn quà tặng bị ghi nhầm chủ sở hữu.
Một sản phẩm có ảnh đại diện và nhiều ảnh minh họa lưu qua ImageField; khi xóa sản phẩm, bản ghi cơ sở dữ liệu đã mất nhưng tệp cũ còn nguyên trong bộ lưu trữ media.
Ứng dụng phòng khám có lịch hẹn và bác sĩ; hai lịch hẹn trùng khung giờ vẫn được lưu vì chỉ có kiểm tra ở giao diện mà thiếu ràng buộc dữ liệu phù hợp.
Một hệ thống trường học đưa trường điểm trung bình vào Model học sinh; dữ liệu điểm từng môn thay đổi nhưng trường tổng hợp không được tính lại nhất quán.
Một dự án Django đã triển khai cần đổi tên trường customer_name thành display_name; bản migration hiện xóa trường cũ và tạo trường mới khiến dữ liệu hiện hữu có nguy cơ mất.
Một bảng đơn hàng có hàng triệu dòng cần thêm cột bắt buộc không có giá trị mặc định; migration chạy trên môi trường staging báo lỗi vì dữ liệu cũ chưa được điền.
Một đội triển khai liên tục tạo migration từ hai nhánh Git; khi gộp nhánh xuất hiện hai migration cùng cha và lệnh cập nhật cơ sở dữ liệu không có đường đi thống nhất.
Một ứng dụng thêm trạng thái mới cho đơn hàng nhưng mã cũ vẫn chạy trong quá trình triển khai cuốn chiếu; migration và phiên bản ứng dụng mới không tương thích ngược với nhau.
Một nhóm thay ForeignKey của đặt lịch từ người dùng sang hồ sơ khách hàng; dữ liệu lịch hẹn cũ chưa có khóa hồ sơ mới nên cần chuyển đổi dữ liệu có kiểm soát.
Một bảng lịch sử có trường ngày lập dạng văn bản; migration dữ liệu cần chuyển về DateTimeField nhưng nhiều bản ghi chứa ngày sai định dạng và không thể chuyển tự động.
Một ứng dụng đặt lịch đổi unique constraint từ email toàn cục sang email trong từng tổ chức; dữ liệu cũ có các trường hợp trùng mà nhóm chưa phát hiện trước khi áp ràng buộc.
Một đội phát triển sửa Model nhưng quên tạo migration; cơ sở dữ liệu local đã được chỉnh schema thủ công nên vẫn chạy, trong khi database dựng mới từ migration thiếu cột và gây lỗi.
Một hệ thống dùng PostgreSQL sản xuất và SQLite khi phát triển; migration chứa thao tác phụ thuộc cơ sở dữ liệu khiến bộ kiểm thử local qua nhưng triển khai thật thất bại.
Một migration dữ liệu nạp hàng trăm nghìn bản ghi bằng vòng lặp lưu từng đối tượng; thời gian nâng cấp kéo dài bất thường và khóa bảng ảnh hưởng người dùng đang làm việc.
Một nhóm muốn đổi kiểu khóa chính của bảng có nhiều bảng khác tham chiếu; kế hoạch triển khai chưa tính đến khóa ngoại, dữ liệu lớn và thời gian dừng dịch vụ.
Một ứng dụng nhiều phiên bản cần xóa cột đã ngừng sử dụng; nhóm dự kiến xóa ngay khi phiên bản mới ra mắt dù một số worker chạy mã cũ vẫn còn đọc cột đó.
Một báo cáo Django ORM hiển thị 100 đơn hàng và tên khách; log cơ sở dữ liệu có thêm một truy vấn cho mỗi hàng vì template đi qua quan hệ khách hàng lặp lại.
Trang chi tiết sản phẩm hiển thị 40 đánh giá và tác giả; view chỉ dùng select_related cho nhà cung cấp nhưng không prefetch_related các đánh giá, khiến template phát sinh nhiều truy vấn.
Một hệ thống khóa học cần hiển thị giáo viên và danh sách bài học trên cùng trang; nhóm không phân biệt nơi cần select_related và nơi cần prefetch_related nên tải dữ liệu chậm.
Ứng dụng bán lẻ cần tổng doanh thu theo cửa hàng và tháng; mã hiện tải mọi hóa đơn vào Python rồi cộng tay, gây hết bộ nhớ khi số bản ghi tăng.
Một trang dashboard sử dụng annotate để đếm số đơn và số phản hồi của từng khách; kết quả bị nhân số lượng khi join hai quan hệ nhiều bản ghi cùng lúc.
Một báo cáo quản lý muốn hiển thị khách hàng có tổng chi tiêu cao hơn mức ngưỡng; nhóm đang lẫn điều kiện lọc trước aggregate với điều kiện lọc sau annotate.
Một bộ lọc sản phẩm có nhiều điều kiện tùy chọn như giá, nhãn, kho và thành phố; nhóm xây QuerySet bằng cách lắp chuỗi SQL từ tham số người dùng.
Một trang tìm kiếm có nhiều bộ lọc OR và AND; kết quả trả khác yêu cầu do điều kiện Q của Django ORM không được nhóm ngoặc đúng theo quy tắc nghiệp vụ.
Một API thống kê trạng thái hóa đơn dùng timezone-naive datetime để lọc ngày; các hóa đơn sát nửa đêm bị thiếu trong báo cáo theo múi giờ người dùng.
Một danh sách đơn hàng cần phân trang theo ngày tạo; nhiều đơn có cùng timestamp nên người dùng gặp bản ghi lặp hoặc bị bỏ sót khi sang trang.
Một worker cập nhật số lượng tồn kho bằng cách đọc, trừ trong Python rồi save; hai yêu cầu mua cuối cùng cùng chạy khiến tồn kho trở thành số không chính xác.
Hai yêu cầu giữ chỗ cuối cùng của một sự kiện chạy đồng thời; cả hai đều kiểm tra còn vé trước khi tạo đơn vì giao dịch chưa khóa hoặc bảo vệ tài nguyên dùng chung.
Một chức năng chuyển điểm thưởng giữa hai tài khoản cập nhật bên gửi rồi lỗi khi cập nhật bên nhận; dữ liệu sau đó còn một khoản trừ mà không có khoản cộng tương ứng.
Một trang thanh toán dùng transaction.atomic quanh nhiều thao tác lưu nhưng gửi email thông báo ngay trước khi transaction commit; thư có thể được gửi dù giao dịch bị rollback.
Một chức năng giữ vé đọc số chỗ còn lại trước khi vào transaction.atomic rồi mới dùng select_for_update lúc ghi đơn; hai yêu cầu đồng thời có thể dựa vào số vé đã đọc cũ.
Một lệnh nhập dữ liệu tạo 200 nghìn Model instance với bulk_create; tín hiệu save và các bước kiểm tra nghiệp vụ trước đây dựa vào mỗi lần gọi save không còn được kích hoạt.
Một trang quản trị dùng defer để tránh tải trường nội dung dài, nhưng template sau đó lại truy cập trường bị hoãn của từng bản ghi và phát sinh hàng trăm truy vấn bổ sung.
Một hệ thống đặt lịch cần tìm những lịch hẹn còn hiệu lực nhưng có điều kiện liên quan tới lịch sử đổi giờ; truy vấn lọc quan hệ một-nhiều trả trùng các lịch hẹn.
Một báo cáo chạy lâu trong request HTTP và tạo QuerySet lớn giữ hàng triệu Model trong bộ nhớ; máy chủ bị chậm đồng loạt khi nhiều người dùng bấm tải báo cáo.
Một website có URL dành cho cửa hàng theo slug và URL dành cho đơn theo UUID; hai mẫu định tuyến chồng lấn khiến truy cập một số địa chỉ đi vào view sai.
Một nhóm đổi namespace các đường dẫn từ shop sang store nhưng template vẫn dùng tên URL cũ; người dùng gặp lỗi đảo URL khi mở một số trang ít dùng.
Một view nhận tham số số trang từ query string và chuyển thẳng sang phép cắt QuerySet; nhập ký tự bất thường khiến trang trả lỗi 500 thay vì thông báo hợp lệ.
Một trang chi tiết hồ sơ dùng URL chứa ID có thể đoán được; người dùng đổi ID trên thanh địa chỉ và nhìn thấy hồ sơ của tổ chức khác vì view chưa kiểm tra quyền trên đối tượng.
Một hệ thống cần hiển thị trang lỗi 404 có thiết kế riêng; lúc chạy chế độ production, người dùng lại nhận thông báo lỗi chung vì nhóm chỉ kiểm tra trang lỗi ở chế độ DEBUG.
Một view đăng bài cho phép GET và POST nhưng đang thay đổi dữ liệu khi nhận GET, khiến robot thu thập liên kết có thể kích hoạt thao tác không mong muốn.
Một ứng dụng dùng class-based view cho sửa bài viết; form được render đúng nhưng người dùng có thể cập nhật bài của người khác do QuerySet chưa giới hạn theo chủ sở hữu.
Một trang danh mục kết hợp dữ liệu từ database và từ dịch vụ bên ngoài; khi API bên ngoài chậm, view giữ request mở quá lâu và chiếm worker xử lý.
Một dự án có middleware kiểm tra quyền cho mọi request; các đường dẫn tệp tĩnh và health check bị chuyển về trang đăng nhập làm bộ giám sát báo lỗi sai.
Một middleware ghi log thời gian xử lý nhưng che mất lỗi từ view và luôn trả HTTP 200; hệ thống theo dõi không thấy sự cố mặc dù người dùng nhận trang trắng.
Một form tìm kiếm GET truyền từ khóa có dấu tiếng Việt; sau khi phân trang, bộ lọc bị mất do liên kết sang trang tiếp theo không mang theo query parameter.
Một view tạo đơn bằng POST rồi trả thẳng template xác nhận thay vì redirect; khi người dùng tải lại trang, trình duyệt đề nghị gửi lại biểu mẫu và có thể tạo đơn trùng.
Một trang bảng điều khiển dùng template inheritance nhưng các template con ghi đè nhầm block nên menu biến mất chỉ ở những trang tải theo một nhánh cụ thể.
Một template Django dùng safe cho nội dung do người dùng nhập để giữ thẻ HTML; bình luận độc hại có thể chèn mã vào trình duyệt của người đọc.
Một hệ thống gửi email HTML dùng lại template của trang web với dữ liệu khác, nhưng đường dẫn ảnh tương đối và liên kết điều hướng không hoạt động trong hộp thư.
Một trang liệt kê bài viết tải thêm các thẻ tag trong template bằng vòng lặp; request truy vấn database lặp nhiều lần dù view đã lấy danh sách bài viết.
Một trang hiển thị nội dung phụ thuộc vai trò người dùng; cache toàn bộ HTML mà không phân biệt người dùng làm thông tin quản trị xuất hiện với tài khoản thường.
Một ModelForm cho tạo sản phẩm cho phép chọn tất cả field của Model; người dùng tự thêm tham số owner và is_approved để ghi dữ liệu mà đáng ra chỉ người quản trị được sửa.
Một biểu mẫu đăng ký tài khoản kiểm tra email không trùng ở bước validation; hai request đồng thời vẫn lưu được email trùng do không có ràng buộc phù hợp tại database.
Một form cập nhật lịch hẹn có ngày bắt đầu sau ngày kết thúc; kiểm tra ở giao diện JavaScript bị bỏ qua khi request được gửi trực tiếp lên máy chủ.
Một form tải lên tệp ảnh kiểm tra chỉ phần đuôi tên tệp; người dùng tải dữ liệu không đúng loại khiến bước xử lý ảnh phía máy chủ thất bại và để lại tệp rác.
Một trang nhiều form trên cùng một URL gồm đăng nhận xét và cập nhật thông tin; dữ liệu POST của form này vô tình đi vào validation của form kia vì thiếu cách phân biệt.
Một FormSet cho nhập nhiều dòng hóa đơn có thể thêm xóa dòng; dữ liệu total form và các dòng đã đánh dấu xóa không được xử lý đúng gây lưu sai tổng tiền.
Một form cho phép chọn danh mục sản phẩm nhưng toàn bộ danh mục của các tổ chức hiện trong dropdown; khi gửi POST, kiểm tra phía server vẫn cho chọn mục ngoài tổ chức.
Một biểu mẫu chỉnh sửa hồ sơ báo thành công trước khi lưu liên kết tệp đính kèm; khi tệp tải thất bại, người dùng thấy một phần dữ liệu đã thay đổi.
Một trang nhập dữ liệu nhiều bước cần giữ các giá trị đã xác thực giữa các bước; người dùng bấm Back khiến các dữ liệu ở bước trước biến mất hoặc bị ghi đè.
Một trang form nhận giá tiền theo dấu phẩy thập phân của locale nhưng chuyển chuỗi bằng quy ước dấu chấm cố định, khiến số tiền nhập hợp lệ bị hiểu sai.
Một hệ thống dùng Django admin cho hàng nghìn sản phẩm; danh sách admin mở rất chậm vì mỗi hàng hiển thị tên nhà cung cấp qua một truy vấn quan hệ riêng.
Một trang Django admin cần cho nhân viên chi nhánh xem đơn của mình, nhưng ModelAdmin hiện trả tất cả đơn trong hệ thống dù nhân viên chỉ có quyền xem cơ bản.
Một trường trạng thái phê duyệt trong admin chỉ được phép chỉnh bởi quản lý; quyền thay đổi Model hiện cho phép mọi nhân viên có quyền sửa tự cập nhật trạng thái.
Một ModelAdmin hiển thị nhiều trường có giá trị cần tính từ quan hệ; dữ liệu đang tải cả bảng khi dùng bộ lọc và phân trang trong một trang quản trị lớn.
Một nhân viên dùng thao tác admin action để duyệt hàng loạt hồ sơ; lỗi ở giữa danh sách khiến một phần hồ sơ đã duyệt và phần còn lại chưa được ghi nhận rõ.
Một trang quản trị đăng ký inline của các dòng hóa đơn nhưng không giới hạn người chỉnh sửa; nhân viên có thể thay giá các dòng đã chốt thanh toán.
Một trang admin cần tìm kiếm khách hàng có tên tiếng Việt và số điện thoại, nhưng search_fields chưa tối ưu khiến cả truy vấn tìm kiếm lẫn giao diện bị chậm.
Một màn admin có các trường thuộc tính nhạy cảm được đưa vào list_display; nhân viên chỉ có quyền xem danh sách cũng nhìn thấy thông tin không cần thiết.
Một ứng dụng sử dụng user model mặc định nhưng sau đó cần thêm vai trò giáo viên và học viên; các kiểm tra quyền rải rác trong view không thống nhất với quyền trên Model.
Một trang đăng nhập hiển thị thông báo khác nhau khi sai mật khẩu và khi email không tồn tại; kẻ tấn công có thể suy đoán tài khoản hợp lệ từ phản hồi.
Một ứng dụng có đăng xuất bằng liên kết GET; người dùng nhấp vào liên kết được gửi từ nguồn ngoài và phiên đăng nhập kết thúc mà không có hành động xác nhận.
Một trang thao tác thay đổi mật khẩu chưa kiểm tra CSRF token và hiện chấp nhận request POST từ nguồn khác trong khi trình duyệt vẫn giữ session hợp lệ.
Một ứng dụng có nhiều vai trò dùng chung một ViewSet; kiểm tra quyền chỉ xác minh đã đăng nhập nên khách hàng có thể cập nhật đơn của khách khác nếu biết ID.
Một trang quản trị có người dùng thuộc nhiều group; nhóm triển khai phân quyền dựa trên tên hiển thị của group và đổi tên nhóm làm thay đổi quyền truy cập không mong muốn.
Một ứng dụng lưu thông tin cá nhân vào session rồi tăng dung lượng session theo từng thao tác; kho session tăng nhanh và dữ liệu sau đăng xuất chưa được kiểm tra vòng đời.
Một liên kết đặt lại mật khẩu được gửi qua email nhưng tiếp tục hoạt động sau khi người dùng đổi mật khẩu; nhóm chưa kiểm thử điều kiện vô hiệu hóa token đã cấp.
Một dự án dùng HTTPS ở proxy nhưng Django không nhận biết request gốc đã dùng HTTPS; logic tạo liên kết tuyệt đối và chính sách cookie hoạt động sai sau triển khai.
Một hệ thống có yêu cầu truy cập từng tổ chức; các view thông thường giới hạn QuerySet theo tổ chức nhưng các lựa chọn trong form và thao tác admin chưa áp cùng quy tắc.
Một API Django REST Framework dùng serializer trả cả các trường nội bộ của tài khoản vì nhóm bật tự động tất cả field mà không rà dữ liệu có thể công khai.
Một API tạo đơn dùng ModelSerializer với trường người tạo được chấp nhận từ request body; người dùng chỉnh JSON để tạo đơn dưới tên tài khoản khác.
Một endpoint DRF cho danh sách giao dịch dựa trên ModelViewSet; người dùng đăng nhập hợp lệ nhưng lọc theo ID chủ tài khoản qua query string vẫn truy xuất được dữ liệu người khác.
Một API danh sách có hàng trăm nghìn bản ghi, chưa phân trang và trả toàn bộ JSON trong một request khiến thời gian đáp ứng và kích thước phản hồi tăng mạnh.
Một endpoint sử dụng LimitOffsetPagination cho bảng liên tục nhận dữ liệu mới; khi người dùng đi trang tiếp theo, một số dòng xuất hiện hai lần hoặc bị bỏ sót.
Một DRF serializer lồng thông tin mặt hàng và nhà cung cấp; truy vấn list mở rộng quan hệ từng dòng gây N+1 queries dù trang chỉ trả vài chục mục.
Một API ghi trạng thái đơn hàng cho phép các chuyển từ đang xử lý sang hoàn tất hoặc hủy; serializer chỉ kiểm tra kiểu chuỗi nên nhận cả những chuyển trạng thái không hợp lệ.
Một endpoint PUT cập nhật đối tượng nhưng phía client chỉ gửi một vài trường; ứng dụng xử lý như cập nhật toàn phần và vô tình xóa các trường không được gửi.
Một API PATCH cho phép sửa địa chỉ giao hàng sau khi đơn đã giao; nhóm chưa phân biệt quyền trên endpoint với quy tắc trạng thái nghiệp vụ của từng đơn.
Một endpoint DRF dùng SessionAuthentication từ trang web và được gọi qua trình duyệt; một số thao tác POST bị CSRF từ chối nhưng client không giải thích nguyên nhân.
Một API cho ứng dụng di động dùng token nhưng refresh token bị gửi lại cùng mọi request; log truy cập và cơ chế quản lý vòng đời token chưa được đánh giá.
Một endpoint gửi mã xác thực qua SMS không giới hạn tần suất; một tài khoản có thể gọi liên tục gây chi phí và spam dù xác thực chưa hoàn tất.
Một API tìm kiếm người dùng có lọc theo email và số điện thoại; người dùng thường gọi bộ lọc để suy đoán thông tin tài khoản không có quyền xem.
Một API trả lỗi validation từ serializer nhưng client chỉ hiển thị thông báo chung; người dùng không biết trường nào không hợp lệ trong biểu mẫu có nhiều bước.
Một endpoint DRF cho tải ảnh chấp nhận nhiều tệp lớn đồng thời; máy chủ hết dung lượng tạm và vẫn còn các tệp bị tải dở sau request lỗi.
Một endpoint tạo giao dịch có thể được gửi lại sau timeout; người dùng được ghi nhận hai lần do thiếu cơ chế nhận diện request lặp ở cả API và cơ sở dữ liệu.
Một trang API dùng filter backend với nhiều điều kiện phức tạp; quyền truy cập được kiểm tra sau khi trả queryset nên thông tin từ tổ chức khác có thể xuất hiện trong phản hồi.
Một API công khai có nhiều bộ lọc khác nhau nhưng chưa giới hạn ordering; truy vấn sắp xếp theo trường lớn không có chỉ mục làm tải cơ sở dữ liệu tăng đột biến.
Một đội thay đổi cấu trúc JSON của DRF serializer mà không version API; ứng dụng mobile phát hành trước đó bắt đầu lỗi giải mã trong khi web vẫn hoạt động.
Một API có nhiều loại lỗi HTTP nhưng exception handler trả mã 200 kèm chuỗi thất bại; hệ thống cảnh báo và client không phân biệt thành công với lỗi.
Một nhóm chuyển từ view đồng bộ sang async view để chờ dịch vụ bên ngoài; mã bên trong vẫn gọi ORM đồng bộ trực tiếp trong ngữ cảnh async và phát sinh lỗi thực thi.
Một quy trình nhập dữ liệu chạy trong request HTTP mất hơn một phút; reverse proxy trả timeout dù tác vụ vẫn tiếp tục và người dùng gửi lại tạo dữ liệu trùng.
Một trang Django cần tải dữ liệu chậm từ API ngoài; nhóm chạy tác vụ nền qua hàng đợi nhưng chưa có cơ chế hiển thị tiến độ và trạng thái thất bại cho người dùng.
Một hệ thống cần gửi thông báo khi đơn hoàn tất; tín hiệu post_save và một tác vụ nền cùng phát thông báo khiến khách nhận hai email cho cùng một thay đổi.
Một lớp Django TestCase nạp fixture sản phẩm có mã cố định; sau khi thêm fixture từ ứng dụng khác vào cùng bài test, unique constraint bị vi phạm dù từng fixture độc lập đều hợp lệ.
Một kiểm thử endpoint tạo đơn dùng APIClient và xác thực người dùng; test chỉ kiểm tra mã HTTP mà không xác minh đơn đã được lưu đúng chủ tài khoản.
Một test quyền cập nhật hồ sơ chỉ thử tài khoản có quyền; khi sửa Object Permission, trường hợp người đăng nhập nhưng không sở hữu bản ghi không được kiểm thử.
Một kiểm thử QuerySet dự kiến chỉ có hai truy vấn; sau khi thêm tên nhà cung cấp vào template, số truy vấn tăng theo số hàng mà bộ test chức năng không phát hiện.
Một test cho form nhập lịch hẹn dùng ngày hệ thống thật nên lúc qua nửa đêm hoặc chạy CI ở múi giờ khác, kết quả lúc đạt lúc thất bại.
Một nhóm thử migration dữ liệu trên database trống nhưng chưa có kiểm thử nâng cấp từ bản chứa dữ liệu cũ, khiến migration phát hành thật lỗi do bản ghi không hợp lệ.
Một bộ kiểm thử dùng SQLite in-memory trong khi sản xuất dùng PostgreSQL; các trường hợp khóa hàng và ràng buộc đặc thù không được thể hiện đúng trong test.
Một testcase giả lập hai request trừ kho nhưng chạy tuần tự; lỗi race condition của giao dịch đồng thời không được phát hiện cho đến lúc có nhiều khách đặt hàng thật.
Một bộ kiểm thử DRF dùng APIRequestFactory gọi thẳng view và bỏ qua một số middleware thực tế; khác biệt về session và cookie chỉ xuất hiện khi chạy thử end-to-end.
Một ứng dụng dùng giả lập dịch vụ gửi email nhưng test không kiểm tra số thư gửi sau transaction rollback, nên người dùng đôi khi nhận thông báo cho đơn không tồn tại.
Một bài kiểm tra đăng nhập thử tài khoản hợp lệ nhưng không xác nhận cơ chế giới hạn quyền theo tổ chức; lỗ hổng truy cập chéo dữ liệu lọt qua toàn bộ suite.
Một trang dùng nhiều tệp media để xử lý hồ sơ; test chạy thật tạo ra tệp rác trong thư mục làm việc vì chưa cô lập vị trí lưu và dọn dữ liệu sau thử nghiệm.
Một ứng dụng muốn kiểm thử lệnh quản trị nhập dữ liệu; các lần chạy thử liên tiếp cho kết quả khác nhau do lệnh không đảm bảo tính lặp lại an toàn.
Một dự án Django được triển khai với DEBUG bật trên máy chủ công khai; trang báo lỗi để lộ đường dẫn, cấu hình và thông tin môi trường không dành cho người dùng.
Một đội phát hành đưa SECRET_KEY và mật khẩu database vào tệp settings được commit; sau đó nhiều môi trường dùng chung bí mật và nhóm chưa có quy trình đổi khóa.
Một site chạy sau Nginx và Gunicorn nhưng file CSS chỉ hoạt động khi DEBUG bật; quá trình collectstatic và cấu hình phục vụ static chưa khớp đường dẫn.
Một trang cho tải lên hợp đồng dùng thư mục media chung với static; tệp người dùng có thể được truy cập công khai qua cùng chính sách cache và quyền đọc như tài nguyên giao diện.
Một bản triển khai chạy nhiều process Gunicorn; dữ liệu trạng thái tạm lưu trong biến toàn cục Python khác nhau giữa các process và người dùng thấy kết quả không nhất quán.
Một ứng dụng triển khai tính năng WebSocket bằng Django Channels và ASGI, nhưng môi trường production vẫn chạy worker WSGI nên các kết nối WebSocket không được phục vụ.
Một bản phát hành tự chạy migrate khi khởi động từng container; nhiều instance cùng thực thi migration và có lúc khóa schema trong khi request đang đến.
Một ứng dụng đọc dữ liệu qua PostgreSQL nhưng toàn bộ request tập trung vào vài truy vấn thiếu index; sau khi tăng lượng khách, CPU database cao dù số worker web còn rảnh.
Một trang báo cáo dùng cache lưu kết quả theo ngày nhưng bỏ qua ID tổ chức trong cache key; hai khách ở hai tổ chức khác nhau nhìn thấy cùng dữ liệu báo cáo.
Một hệ thống dùng cache bên ngoài để giảm truy vấn nhưng không làm mới sau khi quản trị sửa dữ liệu; người dùng tiếp tục thấy thông tin sản phẩm cũ nhiều giờ.
Một đội sử dụng các biến môi trường khác nhau giữa local, staging và production; cấu hình email, endpoint API và domain thay đổi không nhất quán khi deploy phiên bản mới.
Một site Django chạy HTTPS nhưng cookie session thiếu cấu hình bảo vệ phù hợp; nhóm chưa kiểm tra cookie trên trình duyệt thật, ở nhiều miền và sau các bước redirect.
Một API đã chạy nhiều tháng nhưng không có log có cấu trúc và trace request; lỗi 500 của khách chỉ được biết qua thông báo mà không đối chiếu được request hoặc truy vấn gây lỗi.
Một công việc gửi email nền có tỷ lệ thất bại cao; nhóm chưa có thông tin retry, dead-letter và mã định danh tác vụ để phân biệt lỗi tạm thời với yêu cầu đã xử lý.
Một ứng dụng công bố bản mới nhưng chức năng tạo đơn lỗi; quy trình rollback chỉ quay mã nguồn về bản trước mà không xét migration schema đã chạy trên dữ liệu sản xuất.
Một đợt triển khai kéo dài khiến người dùng đang gửi form bằng phiên bản cũ gặp lỗi validation trên phiên bản mới; nhóm chưa cân nhắc tương thích giữa release trong lúc chuyển đổi.
Một site tăng thời gian phản hồi sau khi bật truy vấn dashboard mới; nhóm chưa gắn chỉ số latency, database query count và tỷ lệ lỗi vào quy trình kiểm thử trước phát hành.
