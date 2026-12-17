Một ứng dụng bán hàng React có component đơn hàng dài hàng nghìn dòng, vừa gọi API vừa hiển thị biểu mẫu và bảng, bạn phân chia trách nhiệm theo tính năng giữa component, hook và service như thế nào?
Hai nhóm phát triển cùng viết logic tính giỏ hàng trong những thư mục giao diện khác nhau, khiến quy tắc giảm giá không nhất quán, bạn tổ chức module theo tính năng và hợp đồng chia sẻ nghiệp vụ ra sao?
Một thẻ sản phẩm được dùng trên trang chủ và trang tìm kiếm nhưng có hành vi chọn biến thể khác nhau, bạn thiết kế API của component để tái sử dụng mà không cần nhiều cờ boolean như thế nào?
Khi nhóm phát triển tạo barrel export cho mọi module và phát sinh vòng import giữa giỏ hàng và thanh toán, bạn xác định hướng phụ thuộc và ranh giới module như thế nào?
Một thư viện UI chung bị các nhóm sửa trực tiếp mỗi khi tính năng riêng có yêu cầu mới, khiến màn hình khác lỗi ngoài ý muốn, bạn thiết kế cơ chế mở rộng và kiểm thử hồi quy ra sao?
Một component cha truyền cùng cấu hình qua sáu cấp con chỉ để nút cuối cùng sử dụng, bạn chọn truyền props, Context hoặc thay đổi cấu trúc cây dựa trên những tiêu chí nào?
Dữ liệu API được ánh xạ thành props ngay trong JSX tại nhiều màn hình, làm mỗi màn diễn giải trạng thái đơn khác nhau, bạn xác định nơi chuẩn hóa model và xử lý thay đổi schema ra sao?
Danh sách sản phẩm dùng chỉ số mảng làm key, sau khi sắp xếp thì giá trị nhập trong hàng A chuyển sang hàng B, bạn kiểm tra định danh phần tử và trạng thái con như thế nào?
Một custom hook React vừa lấy dữ liệu vừa thao tác trực tiếp DOM và điều hướng, khiến khó kiểm thử độc lập, bạn phân chia phần quản lý dữ liệu, side effect và giao diện theo ranh giới nào?
Một trang dashboard phụ thuộc vào ba tính năng và bắt đầu có import vòng ngược từ module dữ liệu vào module giao diện, bạn thiết kế tầng điều phối ở cấp trang ra sao?
Một ứng dụng có nhiều hộp thoại xác nhận nhưng mỗi nơi xử lý Escape, focus và thông báo khác nhau, bạn xác định hợp đồng của thành phần dùng chung để thống nhất tương tác thế nào?
Nhóm phát triển dùng TypeScript nhưng ép kiểu mọi phản hồi từ server thành model tin cậy, khiến dữ liệu thiếu trường dẫn đến lỗi runtime, bạn đặt bước kiểm tra dữ liệu ở đâu và phản ánh lỗi ra sao?
Một thẻ gợi ý sản phẩm bị lỗi render làm trắng toàn bộ màn hình thanh toán do chỉ có Error Boundary ở root, bạn tổ chức ranh giới lỗi và khả năng phục hồi theo phạm vi nào?
Một trang đơn hàng dùng layout route chung nhưng chuyển tab làm layout bị unmount và mất vị trí cuộn, bạn kiểm tra cấu trúc route và nơi sở hữu trạng thái hiển thị ra sao?
Người dùng mở trực tiếp liên kết chi tiết sản phẩm từ email nhưng trang chỉ hoạt động nếu đã đi qua danh sách, bạn thiết kế việc đọc tham số URL và tải dữ liệu độc lập với trang trước như thế nào?
Trên route chi tiết cùng cấu trúc, người dùng chuyển nhanh từ ID A sang B nhưng vẫn nhìn thấy nội dung A, bạn kiểm tra việc thay đổi tham số và kết quả request đến sai thứ tự ra sao?
Ứng dụng có route lồng nhau cho quản trị, báo cáo và chi tiết, nhưng breadcrumb được ghép chuỗi thủ công ở từng trang, bạn tổ chức metadata và layout route để đồng nhất đường dẫn thế nào?
Người dùng lọc đơn theo trạng thái và khoảng ngày rồi sao chép URL cho đồng nghiệp, nhưng liên kết không giữ bộ lọc, bạn chọn thông tin nào cần được mã hóa vào search params ra sao?
Một trang tìm kiếm thêm lịch sử điều hướng theo mỗi ký tự nhập, khiến người dùng phải bấm Back hàng chục lần, bạn phân biệt thao tác thay thế và thêm history entry theo tình huống như thế nào?
Người dùng bị chuyển về trang chủ sau đăng nhập thay vì tài liệu ban đầu, bạn thiết kế khôi phục đích điều hướng và kiểm tra an toàn của URL chuyển hướng ra sao?
Một route quản trị bị ẩn khỏi menu nhưng người dùng thường vẫn mở được bằng URL trực tiếp, bạn xác định điểm thực thi bảo vệ ở router, API và dữ liệu server như thế nào?
Người dùng truy cập link chỉnh sửa hồ sơ đã bị xóa, ứng dụng chỉ hiển thị spinner vô hạn, bạn thiết kế phản hồi khi tài nguyên không tồn tại và đường thoát phù hợp như thế nào?
Một hộp thoại chỉnh sửa ảnh đại diện được mô hình hóa bằng route nhưng nút Back lại đưa người dùng khỏi trang hồ sơ, bạn xác định cách quản lý lịch sử và route nền ra sao?
Một biểu mẫu đang sửa dở bị mất khi người dùng click liên kết hoặc đóng tab, bạn phân biệt khả năng chặn điều hướng trong SPA với cảnh báo trước khi rời trình duyệt như thế nào?
Ứng dụng triển khai dưới đường dẫn con và tải lại trực tiếp trang chi tiết trả 404 dù click nội bộ thành công, bạn kiểm tra base path cùng cấu hình fallback cho client-side routing ra sao?
Quy trình thanh toán nhiều bước cho phép người dùng bấm Back về bước không hợp lệ sau khi đơn đã hoàn tất, bạn mô hình hóa điều kiện truy cập bước và lịch sử điều hướng như thế nào?
Từ danh sách cuộn sâu, người dùng mở chi tiết rồi quay lại thì bộ lọc và scroll đều mất, bạn thiết kế khôi phục trạng thái từ URL, cache và lịch sử route ra sao?
Ứng dụng tải động trang quản trị để giảm bundle nhưng màn hình trắng khi chunk chưa tải xong trên mạng yếu, bạn tổ chức fallback tải và phục hồi lỗi chunk như thế nào?
Một link cũ được chia sẻ từ phiên bản trước trỏ tới route đã đổi tên, bạn xây quy tắc redirect và kế hoạch kiểm thử tương thích deep link ra sao?
Người dùng đã đăng nhập nhưng thiếu quyền vào trang chi tiết lại bị chuyển tới login, bạn phân biệt trạng thái chưa xác thực với đã xác thực nhưng bị từ chối như thế nào?
Một tab con trong nested routes làm toàn bộ layout cha bị remount và gọi lại các API không liên quan, bạn kiểm tra cấu trúc phần tử route và nhận diện component ra sao?
Từ khóa tìm kiếm tiếng Việt chứa dấu cộng bị mã hóa sai khi ghép URL thủ công, bạn lựa chọn cách tạo và parse query params có thể kiểm thử như thế nào?
Một form đăng ký bị mất focus sau mỗi ký tự gõ dù state vẫn đúng, bạn kiểm tra vị trí định nghĩa component con, key và vòng đời remount ra sao?
Biểu mẫu chỉ dùng thuộc tính disabled để ngăn gửi dữ liệu sai, nhưng người dùng vẫn có thể phát request trực tiếp, bạn tổ chức kiểm tra trước submit và phản hồi validation từ server ra sao?
Hai trường mật khẩu và xác nhận đều được kiểm tra riêng nên vẫn hợp lệ khi không khớp, bạn thiết kế validation giữa nhiều trường và thời điểm hiển thị lỗi ra sao?
Ô email gọi API kiểm tra trùng sau mỗi lần gõ, kết quả email cũ về sau kết quả mới khiến thông báo sai, bạn kết hợp debounce, cancellation và xác thực giá trị hiện hành như thế nào?
Một form có 60 trường và bảng gợi ý nhưng mỗi lần gõ lại render toàn trang, bạn so sánh controlled với uncontrolled input và phân tách phạm vi cập nhật state ra sao?
Người dùng bấm nút Gửi hai lần trên mạng chậm khiến server tạo hai đơn, bạn thiết kế trạng thái khóa thao tác cùng khóa idempotency ở API như thế nào?
Trường tiền tệ cho phép nhập 1.234,50 theo định dạng tiếng Việt nhưng API nhận sai thành 1.2345, bạn xây quy tắc parse, kiểm tra và biểu diễn decimal ra sao?
Sau khi người dùng lưu hồ sơ thành công, nút Reset vẫn khôi phục bản dữ liệu cũ trước khi lưu, bạn xác định mốc dữ liệu gốc của form và cách làm mới baseline như thế nào?
Các trường địa chỉ giao hàng chỉ hiện khi bật một tùy chọn, nhưng giá trị ẩn cũ vẫn được gửi khi tắt tùy chọn, bạn thiết kế chính sách giữ hoặc xóa dữ liệu trường có điều kiện ra sao?
Một form đặt vé có danh sách hành khách thêm xóa động và dùng index làm key, khiến tên bị lệch hàng sau khi xóa người ở giữa, bạn quản lý ID trường lặp và trạng thái validation như thế nào?
Biểu mẫu tự lưu sau khi ngừng gõ nhưng hai lượt autosave hoàn tất đảo thứ tự khiến dữ liệu cũ ghi đè mới, bạn tổ chức phiên bản bản nháp và điều kiện chấp nhận phản hồi ra sao?
Người dùng rời trang khi đang upload tài liệu, giao diện vẫn báo lưu thành công dù file chưa xử lý xong, bạn phân biệt tiến độ truyền và trạng thái hoàn tất nghiệp vụ như thế nào?
Một trường chọn ngày chỉ biểu diễn ngày lịch nhưng frontend chuyển sang UTC rồi gây lệch một ngày, bạn xác định kiểu dữ liệu ngày và quy tắc múi giờ trong hợp đồng API ra sao?
Form lưu thành công nhưng thông báo lỗi validation từ lượt gửi trước vẫn xuất hiện, bạn quản lý vòng đời lỗi cấp trường và lỗi tổng quát sau mỗi thay đổi như thế nào?
Người dùng nhập tên doanh nghiệp có dấu và ký tự quốc tế nhưng validation chỉ chấp nhận ASCII, bạn xác định chính sách kiểm tra theo nghiệp vụ thay vì giả định bảng chữ cái ra sao?
Biểu mẫu nhiều bước mất dữ liệu khi người dùng bấm Back rồi tiến lên, bạn lựa chọn nơi lưu bản nháp, thời điểm kiểm tra và quy trình khôi phục như thế nào?
Khi thay đổi tỉnh, danh sách huyện tải lại nhưng huyện cũ vẫn được submit trước khi tải xong, bạn thiết kế tính phụ thuộc của các trường và trạng thái chờ dữ liệu mới ra sao?
Một biểu mẫu khảo sát dài lưu cả nội dung trả lời trong URL để phục hồi, khiến liên kết lộ dữ liệu nhạy cảm và quá dài, bạn phân loại dữ liệu được giữ trong URL và nơi lưu bản nháp như thế nào?
Một form thanh toán cập nhật trạng thái tổng và nhiều trường độc lập nên đôi khi có spinner đồng thời với thông báo lỗi và thành công, bạn mô hình hóa các trạng thái submit loại trừ lẫn nhau ra sao?
Ứng dụng dùng một Context cho theme, toàn bộ đơn hàng và dữ liệu nhập tạm, khiến nhiều component không liên quan render lại, bạn phân chia context và ranh giới shared state như thế nào?
Một modal chỉ dùng tại trang sản phẩm nhưng toàn bộ trạng thái mở và chọn sản phẩm được đưa vào store toàn ứng dụng, bạn lựa chọn cấp sở hữu state nhỏ nhất phù hợp vòng đời nào?
Hai component giỏ hàng giữ bản sao items riêng và cập nhật khác nhau sau khi đổi số lượng, bạn xác định nguồn chân lý chung và quy tắc cập nhật bất biến như thế nào?
Người dùng bấm thêm sản phẩm ba lần rất nhanh nhưng state chỉ tăng một vì callback dùng giá trị cũ, bạn nhận diện stale closure và thiết kế cập nhật dựa trên state trước đó ra sao?
Một bộ lọc được lưu đồng thời trong local state, Context và URL rồi ba giá trị lệch nhau sau khi đổi route, bạn xác định nguồn chân lý cùng chiều đồng bộ trạng thái như thế nào?
Trang thống kê tính tổng tiền qua useEffect rồi setState, khiến số liệu bị lệch tạm thời so với danh sách đầu vào, bạn phân biệt state dẫn xuất với state cần tồn tại độc lập ra sao?
Sau khi đăng xuất tài khoản A và đăng nhập B, giỏ hàng của A vẫn xuất hiện một lúc vì store chưa reset, bạn thiết kế phạm vi dữ liệu theo danh tính và chính sách xóa cache ra sao?
Vai trò của người dùng thay đổi trong lúc ứng dụng mở nhưng giao diện không cập nhật vì chỉ đọc quyền một lần, bạn thiết kế làm mới principal phía client và kiểm tra quyền thật ở server như thế nào?
Nhiều thao tác thêm, sửa, xóa và giảm giá trong giỏ hàng dùng setState riêng lẻ tạo trạng thái không hợp lệ, bạn cân nhắc reducer và các bất biến nghiệp vụ theo cách nào?
Một selector của store trả về object mới mỗi lần, khiến bảng cập nhật liên tục dù dữ liệu không đổi, bạn kiểm tra tính ổn định tham chiếu và phương án chọn dữ liệu hẹp như thế nào?
Một component đếm thông báo tạo thêm WebSocket listener mỗi lần đổi route khiến sự kiện xử lý nhiều lần, bạn quản lý subscription và cleanup trong hook hoặc service ra sao?
Ứng dụng giữ token truy cập trong localStorage và coi claim đọc ở trình duyệt là bằng chứng quyền quản trị, bạn đánh giá XSS, vòng đời phiên và điểm thực thi phân quyền ở API ra sao?
Giỏ hàng cần đồng bộ giữa hai tab đang mở nhưng tab A cập nhật không hiện ở tab B, bạn lựa chọn cơ chế thông báo liên tab và xử lý xung đột thao tác như thế nào?
Component con sửa trực tiếp một object nhận qua props, làm dữ liệu cha thay đổi nhưng React không render như mong đợi, bạn sửa ranh giới sở hữu dữ liệu và quy tắc immutability ra sao?
Hai bước đặt hàng chia sẻ lựa chọn giao hàng nhưng Refresh làm mất toàn bộ state, bạn xác định dữ liệu cần khôi phục từ server hay bộ nhớ bền và cách bảo vệ dữ liệu nhạy cảm ra sao?
Trang chi tiết bỏ thích sản phẩm nhưng biểu tượng ở danh sách không cập nhật vì mỗi trang tự giữ bản sao dữ liệu server, bạn thiết kế cache key và invalidation như thế nào?
Ứng dụng lắng nghe thay đổi theme hệ điều hành nhưng không gỡ event listener khi hủy component, bạn xác định vòng đời hiệu ứng và phạm vi trạng thái theme ra sao?
Một bộ lọc nâng cao luôn bị reset khi đóng mở modal dù người dùng muốn giữ lựa chọn gần nhất, bạn phân biệt trạng thái phiên modal và trạng thái tính năng như thế nào?
Trang tìm kiếm gọi API ngay trong thân render, khiến mỗi lần nhận dữ liệu lại tạo request mới và vòng lặp vô hạn, bạn xác định nơi thực thi side effect và điều kiện kích hoạt phù hợp ra sao?
Người dùng gõ từ khóa nhanh, request cũ hoàn tất sau request mới làm danh sách hiển thị sai, bạn thiết kế hủy request hoặc xác minh lượt tải hiện hành như thế nào?
Trang tải dữ liệu server chỉ có isLoading nên khi API lỗi lại hiển thị danh sách rỗng như kết quả hợp lệ, bạn thiết kế trạng thái loading, empty, error và success như thế nào?
Màn chi tiết đã có dữ liệu cache nhưng mỗi lần quay lại đều hiển thị spinner rồi fetch lại ngay, bạn xác định độ tươi dữ liệu và chính sách tái xác minh theo nhu cầu như thế nào?
Người dùng sửa một sản phẩm thành công rồi quay lại danh sách vẫn thấy giá cũ từ cache, bạn tổ chức cập nhật dữ liệu liên quan hoặc cache invalidation sau mutation ra sao?
Phân trang theo số trang làm các đơn mới xuất hiện ở cả trang một lẫn trang hai vì dữ liệu bị chèn trong khi duyệt, bạn so sánh offset và cursor với thứ tự ổn định như thế nào?
Trang cuộn vô hạn gọi tải trang kế tiếp nhiều lần khi đứng gần cuối, làm trùng ID và nhiều request song song, bạn thiết kế khóa lượt tải, cursor và ghép kết quả ra sao?
Một dashboard gọi ba API độc lập nhưng khi một API lỗi thì toàn màn hình trắng dù hai khối kia vẫn có dữ liệu, bạn xác định trạng thái lỗi từng phần và khả năng phục hồi như thế nào?
Người dùng bấm Thích và UI thay đổi ngay, nhưng server trả lỗi 403 khiến biểu tượng vẫn ở trạng thái đã thích, bạn thiết kế optimistic update và rollback gắn với phản hồi lỗi như thế nào?
Hai nhân viên cùng sửa hồ sơ, API trả 409 Conflict nhưng ứng dụng chỉ báo Lỗi hệ thống, bạn thiết kế giao diện xem khác biệt và xử lý xung đột theo phiên bản ra sao?
Server tạo đơn thành công nhưng mất kết nối trước khi response về khiến người dùng bấm Gửi lại tạo đơn trùng, bạn phối hợp khóa yêu cầu nghiệp vụ và trạng thái không chắc chắn như thế nào?
API trả 429 vì giới hạn tần suất nhưng frontend retry liên tục ngay lập tức, bạn thiết kế giới hạn thử lại và thông báo thời điểm có thể tiếp tục như thế nào?
Một dịch vụ phụ trợ trả 503 kéo dài mà client tự retry mỗi lần mount làm tăng tải, bạn xây chính sách lỗi tạm thời, backoff và trạng thái chờ cho người dùng ra sao?
Trang đơn hàng cần làm mới khi người dùng quay lại tab sau một giờ nhưng không được xóa bộ lọc đang chọn, bạn phân biệt server state và UI state trong quá trình refetch như thế nào?
Sau khi chuyển tài khoản A sang B cùng tab, cache hồ sơ dùng chung một khóa khiến dữ liệu A xuất hiện ở B, bạn thiết kế cache key gắn danh tính và vòng đời session ra sao?
Hai mươi ô thống kê cùng gọi một endpoint khi mount, làm 20 request giống nhau trong cùng màn hình, bạn đánh giá deduplication và chia sẻ trạng thái query như thế nào?
Khi upload file đạt 100% bytes gửi đi, server vẫn đang kiểm tra virus nhưng UI báo hoàn tất, bạn tách tiến độ truyền và xác nhận xử lý cuối cùng như thế nào?
Người dùng bấm Hủy tải báo cáo nhưng fetch vẫn chiếm băng thông sau khi component unmount, bạn phối hợp AbortController và cleanup theo vòng đời ra sao?
Dữ liệu trạng thái đơn được cập nhật qua WebSocket nhưng mất kết nối làm giao diện giữ giá trị cũ vô thời hạn, bạn thiết kế reconnect, chỉ báo độ cũ và tái xác minh như thế nào?
Một sự kiện WebSocket đến muộn hơn snapshot API khiến trạng thái đơn quay lại giá trị cũ, bạn dựa trên số phiên bản hoặc mốc cập nhật nào để hợp nhất dữ liệu realtime ra sao?
Ứng dụng giữ cache hồ sơ nhạy cảm trong bộ nhớ sau khi người dùng bị thu hồi quyền, bạn xác định thời hạn lưu và thời điểm xóa hoặc làm mới dữ liệu như thế nào?
Trang web dùng cookie xác thực tự động gửi để gọi API ghi đơn nhưng không có kiểm tra chống request giả mạo, bạn đánh giá nguy cơ CSRF và ranh giới bảo vệ như thế nào?
Một trang hiển thị HTML do người dùng nhập bằng đường đi không an toàn, khiến nội dung độc hại có thể được thực thi, bạn thiết kế cách hiển thị và chính sách chống XSS ra sao?
API trả số điện thoại và thông tin nội bộ dù màn hình chỉ cần tên khách hàng, bạn đánh giá giới hạn payload, kiểm soát quyền và dữ liệu nhạy cảm được đưa xuống browser như thế nào?
Bộ lọc cache query chỉ có tham số tháng mà bỏ qua trạng thái đơn nên hai bộ lọc khác nhau chia sẻ kết quả cũ, bạn xây query key đầy đủ theo đầu vào như thế nào?
Danh sách sản phẩm tải 10.000 hàng vào browser dù chỉ hiển thị 30 hàng đầu, bạn lựa chọn phân trang phía server và độ lớn phản hồi theo hiệu năng mục tiêu nào?
Một chức năng autosave gửi request sau mỗi ký tự gây nghẽn mạng và kết quả lưu cũ đè bản mới, bạn tổ chức debounce, trạng thái dirty và thứ tự commit như thế nào?
Trang danh sách refetch trong lúc người dùng xác nhận xóa, làm dòng được chọn đổi vị trí và xóa nhầm, bạn giữ định danh mục tiêu và quy trình xác nhận nhất quán như thế nào?
Mỗi tính năng tự xử lý 401 theo cách khác nhau, có màn hình mở login lại và có màn hình xóa giỏ hàng, bạn xác định chính sách lỗi xác thực chung nhưng vẫn giữ ranh giới tính năng ra sao?
Mạng ngắt giữa lúc submit nhưng giao diện báo Thành công ngay sau khi gọi fetch, bạn phân biệt request đã gửi với nghiệp vụ đã được server xác nhận như thế nào?
Hộp thoại xác nhận xóa được mở qua div onClick nên người dùng bàn phím không thể thao tác, bạn chuyển sang phần tử có ngữ nghĩa và kiểm tra hoạt động của Tab, Enter như thế nào?
Modal đăng nhập xuất hiện nhưng focus vẫn ở nút nền và khi đóng không trở lại nơi khởi tạo, bạn tổ chức focus trap, Escape và khôi phục focus ra sao?
Biểu mẫu dùng placeholder thay cho label khiến người dùng mất hướng dẫn khi gõ, bạn xác định cấu trúc nhãn, mô tả và thuộc tính trợ năng cho ô nhập như thế nào?
Form chỉ tô viền đỏ khi có lỗi nhưng trình đọc màn hình không thông báo vì không có mô tả gắn trường, bạn thiết kế thông báo và liên kết lỗi ra sao?
Trang tìm kiếm cập nhật số kết quả sau khi gõ nhưng trình đọc màn hình không biết có thay đổi, bạn thiết kế live region với mức thông báo phù hợp như thế nào?
Menu điều hướng được viết bằng div nhận click nên không nhận focus từ bàn phím, bạn thiết kế lại cấu trúc ngữ nghĩa theo chức năng của link và button như thế nào?
Bảng số liệu có cột sắp xếp nhưng người dùng công cụ hỗ trợ không biết thứ tự hiện hành, bạn thiết kế header, trạng thái sắp xếp và tương tác bàn phím ra sao?
Trang so sánh gói dịch vụ chỉ dùng màu xanh và đỏ để cho biết tình trạng, bạn bổ sung tín hiệu phi màu sắc và kiểm tra tương phản như thế nào?
Trang có nhiều heading lớn nhưng đều dùng h1, khiến cây điều hướng của trình đọc màn hình thiếu cấu trúc, bạn thiết kế thứ bậc tiêu đề giữa layout và từng phần nội dung ra sao?
Một combobox tìm kiếm có danh sách gợi ý nhưng phím mũi tên và Enter không chọn được mục, bạn kiểm tra focus, vai trò và thao tác bàn phím theo mẫu tương tác nào?
Toast báo xóa thành công biến mất sau một giây khiến người dùng công cụ hỗ trợ không kịp nhận thông báo, bạn thiết kế thời gian và cách công bố trạng thái ra sao?
Chức năng kéo-thả sắp xếp chỉ hoạt động bằng chuột, bạn bổ sung cách thay đổi thứ tự bằng bàn phím và công bố vị trí mới ra sao?
Trang dùng hoạt ảnh cuộn mạnh nhưng người dùng đã bật giảm chuyển động trong hệ điều hành, bạn kiểm soát hiệu ứng theo sở thích tiếp cận của người dùng ra sao?
Bảng lọc trên điện thoại có vùng chạm nhỏ và nút sát nhau khiến thường bấm nhầm, bạn đánh giá mục tiêu tương tác và bố cục responsive như thế nào?
Một nút xóa chỉ có icon nên trình đọc màn hình chỉ nói Button, bạn tạo accessible name gắn với mục cụ thể và kiểm chứng ngữ nghĩa ra sao?
Modal thông báo lỗi vẫn cho phép Tab đi vào nút ở nội dung nền, bạn thiết kế tương tác modal và vùng focus hợp lệ như thế nào?
Bài test dùng React Testing Library chỉ xem state nội bộ của component, không kiểm tra người dùng có thao tác được hay không, bạn chuyển sang kiểm thử hành vi quan sát được ra sao?
Một bài test form gọi trực tiếp hàm submit mà không nhập các trường bằng giao diện, khiến lỗi onChange không bị phát hiện, bạn mô phỏng chuỗi thao tác người dùng nào?
Bài test trang tìm kiếm gọi API thật nên thất bại khi CI chậm, bạn thiết kế fake server và mô phỏng trạng thái tải, lỗi, thành công có điều khiển ra sao?
Một bài test route chỉ render trang đích mà không thử click link hay Back, khiến lỗi query params không được phát hiện, bạn thiết kế phép thử lịch sử điều hướng như thế nào?
Một component hiển thị spinner rồi kết quả bất đồng bộ nhưng test kiểm tra kết quả ngay sau render, bạn đồng bộ assertions với trạng thái UI thay vì sleep cố định như thế nào?
Kiểm thử debounce dùng thời gian thật nên kết quả phụ thuộc tốc độ CI, bạn thiết kế đồng hồ giả và kiểm soát số request phát ra như thế nào?
Hai request tìm kiếm hoàn tất đảo thứ tự nhưng bài test chỉ mô phỏng đúng thứ tự gửi, bạn tạo tình huống phản hồi cũ đến muộn để kiểm tra bảo vệ kết quả hiện hành ra sao?
Optimistic update hiển thị thành công nhưng không rollback khi server từ chối, bạn xây bài test mô phỏng lỗi và kiểm tra trạng thái cache cuối cùng như thế nào?
Một component bị unmount khi promise còn chờ nhưng callback vẫn cố cập nhật giao diện, bạn dùng điều khiển promise và thao tác rời route trong test ra sao?
Mock store luôn cấp quyền Admin nên test không phát hiện nút nhạy cảm xuất hiện với user thường, bạn xây ma trận trạng thái quyền và danh tính ra sao?
Snapshot test của danh sách vẫn xanh khi checkbox dính sai hàng sau sắp xếp, bạn kiểm tra trạng thái theo ID và tương tác thực tế bằng cách nào?
Test modal chỉ click nút X mà không kiểm tra Escape hoặc khôi phục focus, bạn bổ sung thao tác bàn phím và semantic queries ra sao?
Kiểm thử upload chỉ giả lập thành công, bỏ qua file không hợp lệ, hủy và lỗi server sau khi truyền xong, bạn xác định các trạng thái cần kiểm thử như thế nào?
Test giỏ hàng kiểm tra số tiền trên UI nhưng chưa kiểm chứng payload gửi API chứa đúng sản phẩm và số lượng, bạn phân chia kiểm thử component, tích hợp và end-to-end ra sao?
Hành trình mua hàng toàn bộ đôi lúc thất bại khi chạy chung bộ test vì dữ liệu của bài trước còn tồn tại, bạn cô lập dữ liệu và reset trạng thái thử nghiệm như thế nào?
Một màn hình hỗ trợ nhiều ngôn ngữ nhưng test chỉ chạy tiếng Anh, bỏ sót lỗi tràn nội dung khi tiếng Việt dài hơn, bạn tạo ma trận locale, kích thước và cỡ chữ ra sao?
Nhóm phụ thuộc vào snapshot DOM nên phải cập nhật hàng chục bản sau khi đổi style, bạn xác định tiêu chí chuyển sang assertions về vai trò và kết quả nghiệp vụ như thế nào?
Nút Gửi bị disabled khi form sai nhưng test gọi thẳng onSubmit và vẫn xanh, bạn kiểm chứng trạng thái disabled cùng đường đi sự kiện của trình duyệt như thế nào?
Ứng dụng có test component đạt nhưng lỗi thực tế khi cookie hết hạn giữa hai route, bạn tổ chức bài test tích hợp trạng thái phiên và chuyển hướng như thế nào?
Bài test dùng dữ liệu staging thay đổi liên tục khiến kết quả phát hành không tái lập, bạn thiết kế dữ liệu và môi trường thử nghiệm cô lập như thế nào?
Danh sách 30.000 sản phẩm render toàn bộ DOM và cuộn giật trên máy yếu, bạn đánh giá virtualization, số phần tử thực dựng và bảo toàn lựa chọn như thế nào?
React Profiler cho thấy cả dashboard render lại khi người dùng chỉ đổi bộ lọc một bảng, bạn xác định nguồn state và ranh giới component cần tách ra sao?
Nhóm bọc toàn bộ component bằng memo nhưng props callback và object mới mỗi render nên không cải thiện, bạn kiểm tra tính ổn định tham chiếu và chi phí memo như thế nào?
Bộ lọc hàng nghìn bản ghi được tính lại trên mỗi ký tự nhập khiến gõ phím chậm, bạn dựa trên số liệu để chọn tính toán cache, trì hoãn hiển thị hay lọc trên server ra sao?
Dashboard có nhiều biểu đồ cập nhật cùng lúc khiến thao tác chuyển tab chậm, bạn đo frame time, long task và ưu tiên cập nhật UI như thế nào?
Ứng dụng có bundle JavaScript quá lớn khiến trang đăng nhập mất nhiều giây trên mạng di động, bạn xác định phần mã nên chia theo route hoặc tính năng bằng số liệu nào?
Một thư viện biểu đồ chỉ dùng trong trang báo cáo nhưng lại nằm trong bundle trang chủ, bạn thiết kế tải động và trạng thái chờ chunk ra sao?
Trang sản phẩm tải ảnh gốc rất lớn cho các thumbnail 48 pixel, gây chậm và tốn bộ nhớ, bạn tối ưu kích thước ảnh, lazy loading và cache như thế nào?
Ảnh và font tải xong làm trang đổi bố cục khiến người dùng bấm nhầm, bạn đo layout shift và thiết kế chỗ trống dự phòng cho tài nguyên ra sao?
Ứng dụng mượt trong môi trường development nhưng chậm ở production sau khi thêm script bên thứ ba, bạn đo chi phí tải, parse và thực thi bằng build thực như thế nào?
Hook useEffect thiếu dependency nên hiển thị dữ liệu cũ khi tham số đổi, bạn phân biệt lỗi logic với mong muốn giảm số lần gọi effect ra sao?
Custom hook tạo listener mới ở mỗi render và không cleanup, khiến click được xử lý lặp nhiều lần, bạn truy vết vòng đời và kiểm thử trong Strict Mode như thế nào?
Animation JavaScript đổi layout của hàng nghìn mục mỗi khung hình, bạn phân tích chi phí layout, paint và khả năng dùng transform hoặc opacity ra sao?
Trang responsive dùng phép đo window trong render khiến nhấp nháy khi kích thước thay đổi, bạn thiết kế ranh giới giữa CSS layout và state từ môi trường như thế nào?
Ứng dụng có server rendering nhưng hydration sai vì server và browser tính thời gian hiện tại khác nhau, bạn xác định dữ liệu phải nhất quán trong lần render đầu như thế nào?
Một báo cáo xử lý hàng triệu điểm trên main thread khiến trình duyệt không phản hồi, bạn đánh giá giảm dữ liệu, chia tác vụ hoặc dùng Web Worker như thế nào?
Giao diện giật do parse JSON lớn nhưng nhóm chỉ giảm số dòng JSX, bạn thiết kế phép đo network, parse, render và paint để xác định nút thắt ra sao?
Một trang có nhiều tính năng nhưng chỉ theo dõi kích thước bundle tổng, bạn tạo ngân sách hiệu năng theo route và điều kiện cảnh báo trước release như thế nào?
Bản production vô tình dùng API base URL của staging vì sai cấu hình build, bạn thiết kế kiểm tra cấu hình môi trường trước khi triển khai ra sao?
Nhóm đặt khóa bí mật dịch vụ bên thứ ba vào biến môi trường frontend và tin rằng người dùng không đọc được, bạn phân biệt bí mật phía server với giá trị đóng gói vào browser như thế nào?
Khi CDN triển khai phiên bản mới và xóa các chunk cũ, người dùng giữ HTML cũ rồi nhận lỗi tải JavaScript, bạn thiết kế chiến lược cache và tương thích tài nguyên giữa các bản ra sao?
Ứng dụng tải lại một route con trả 404 do web server thiếu fallback SPA, bạn xác định cấu hình phân phối và bộ kiểm thử đường dẫn trực tiếp như thế nào?
Service worker giữ JavaScript cũ trong khi API đã thay đổi schema, gây lỗi cho một nhóm người dùng, bạn xây chính sách cập nhật cache và tương thích client-server như thế nào?
Một lỗi chỉ xuất hiện trên browser của khách hàng nhưng stack trace đã minify, bạn quản lý source map, thu thập lỗi và quyền truy cập dữ liệu chẩn đoán ra sao?
Trang chủ sau phát hành chậm gấp ba nhưng monitoring chỉ theo dõi HTTP 200 tại CDN, bạn lựa chọn chỉ số hiệu năng phía người dùng và ngưỡng cảnh báo như thế nào?
Một đợt rollout phát hiện mất lựa chọn giỏ hàng sau khi đổi phiên bản, bạn thiết kế tiêu chí dừng rollout, phục hồi trạng thái và rollback an toàn ra sao?
Feature flag đã tắt nhưng route cũ vẫn gọi API của tính năng bị thu hồi, bạn kiểm tra ranh giới bật tắt ở client và server để rollback có hiệu lực như thế nào?
Một thư viện UI sử dụng inline style không phù hợp Content Security Policy của production khiến trang lỗi, bạn xây phép kiểm thử CSP và tiêu chí chọn thư viện như thế nào?
Frontend được deploy trước API mới nên phản hồi schema không tương thích với client cũ, bạn thiết kế hợp đồng mở rộng và trình tự phát hành độc lập giữa server với browser ra sao?
Phiên bản mới đổi định dạng dữ liệu trong localStorage, dữ liệu phiên cũ khiến ứng dụng crash lúc khởi động, bạn thiết kế migration dữ liệu lưu phía client và phục hồi về trạng thái an toàn như thế nào?
Hệ thống giám sát lỗi gửi URL đầy đủ và nội dung form làm lộ thông tin cá nhân, bạn chuẩn hóa trường telemetry và bước loại bỏ dữ liệu nhạy cảm như thế nào?
Trước phát hành, nhóm chỉ thử desktop mạng nhanh nên bỏ sót lỗi trên điện thoại, mạng chậm và trình đọc màn hình, bạn xây ma trận kiểm thử trình duyệt, thiết bị, kết nối và accessibility ra sao?
Nhóm nâng React và router trong cùng release với thay đổi lớn của giỏ hàng khiến khó cô lập nguyên nhân sự cố, bạn tổ chức từng đợt nâng cấp, kiểm thử hồi quy và khả năng rollback ra sao?
