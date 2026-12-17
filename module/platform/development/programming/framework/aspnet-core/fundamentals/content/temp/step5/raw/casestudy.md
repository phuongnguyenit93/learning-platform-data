Một hệ thống đặt vé chạy ASP.NET Core nhận hàng nghìn yêu cầu đồng thời, nhưng middleware tự tạo biến tĩnh để giữ thông tin người dùng hiện tại; hãy phân tích vòng đời HTTP và cách cô lập dữ liệu giữa các request.
Một API quản lý đơn hàng xử lý yêu cầu trong nhiều giây, khách hàng đóng trình duyệt trước khi tác vụ kết thúc nhưng server vẫn tiếp tục tính toán và ghi dữ liệu; hãy xác định cách dùng tín hiệu hủy của request và giới hạn hủy an toàn.
Một dịch vụ báo cáo trả hàng trăm MB dữ liệu qua HTTP, bộ nhớ tiến trình tăng mạnh vì toàn bộ tệp được nạp trước khi gửi; hãy thiết kế phương án trả nội dung theo luồng và kiểm tra trường hợp client ngắt kết nối.
Một ứng dụng hỗ trợ tải tệp có Kestrel từ chối yêu cầu trước khi action chạy vì body vượt giới hạn, trong khi một số endpoint được phép nhận tệp lớn; hãy xác định phạm vi cấu hình kích thước và kiểm soát tài nguyên.
Một endpoint bắt đầu ghi dữ liệu phản hồi rồi mới cố thay status code sau khi phát hiện lỗi nghiệp vụ, khiến response không còn chỉnh được; hãy thiết kế trình tự xác thực và phát phản hồi để tránh lỗi này.
Một ứng dụng tiếp nhận webhook nhận cùng sự kiện thanh toán qua nhiều lần gửi lại do đối tác timeout, dẫn đến lập hai đơn hàng; hãy phân biệt ngữ nghĩa HTTP với yêu cầu idempotency và cách kiểm tra xử lý trùng.
Một API có yêu cầu GET hiển thị chi tiết nhưng mỗi lần truy cập lại tăng số dư tài khoản vì logic nghiệp vụ đặt sai phương thức; hãy đánh giá hệ quả của tính an toàn và khả năng cache theo HTTP method.
Một dịch vụ trả danh sách lớn cho trình duyệt nhưng quá trình serialization giữ kết nối lâu và không có giới hạn số bản ghi; hãy xác định thiết kế phân trang, timeout và quan sát thời gian phản hồi.
Một hệ thống tải ảnh gặp vấn đề tên tệp có ký tự Unicode và dấu cách khi gửi header tải xuống; hãy xác định cách tạo metadata HTTP đúng và kiểm tra với nhiều loại trình duyệt.
Một website chạy ổn ở localhost nhưng mất thông tin địa chỉ IP thật và giao thức HTTPS khi đặt sau reverse proxy; hãy xác định nguồn header đáng tin cậy và cách cấu hình forwarded headers an toàn.
Một ứng dụng cần xử lý cả HTTP/1.1 và HTTP/2 trên Kestrel, nhưng chỉ một tập client phát sinh lỗi khi thương lượng TLS; hãy xây dựng phương án xác định khác biệt ở giao thức, chứng chỉ và cấu hình listener.
Một API có middleware đọc toàn bộ request body để ghi nhật ký rồi controller luôn nhận body rỗng; hãy thiết kế cách thu thập thông tin cần thiết mà vẫn duy trì khả năng đọc body và bảo vệ dữ liệu nhạy cảm.
Một endpoint stream kết quả từ cơ sở dữ liệu cho client, nhưng khi truy vấn lỗi sau khi đã gửi một phần dữ liệu thì client nhận kết quả dở dang; hãy xây dựng quy ước xử lý lỗi và kiểm tra tính toàn vẹn của phản hồi.
Một dịch vụ ký hợp đồng qua HTTP nhận yêu cầu có content type không đúng định dạng, nhưng vẫn cố deserialize rồi phát lỗi 500; hãy xác định kiểm tra nội dung đầu vào và mã phản hồi phù hợp.
Một ứng dụng có thể phục vụ dưới đường dẫn gốc và dưới thư mục con qua proxy, nhưng URL sinh ra trong email luôn thiếu tiền tố đường dẫn; hãy thiết kế xử lý PathBase và tạo URL có xét môi trường triển khai.
Một nhóm phát triển dùng cùng tệp cấu hình cho local, staging và production, gây lỗi vì chuỗi kết nối staging được ghi cứng trong mã; hãy thiết kế thứ tự nguồn cấu hình và cách xác minh giá trị hiệu lực.
Một ứng dụng ASP.NET Core đọc thiết lập số lần retry từ JSON và biến môi trường, nhưng ở container giá trị luôn khác bản local; hãy truy vết mức ưu tiên của các nguồn và cách kiểm tra cấu hình thực tế.
Một service cần đọc khóa API từ secret store trong production nhưng lập trình viên đang lưu khóa đó trong tệp appsettings được commit; hãy thiết kế phương án quản lý bí mật theo môi trường và kiểm tra ngăn lộ.
Một ứng dụng có section cấu hình PaymentGateway thiếu URL ở production, lỗi chỉ xuất hiện khi khách thanh toán lần đầu; hãy thiết kế validation lúc khởi động để chặn phát hành cấu hình không hợp lệ.
Một cấu hình được thay đổi khi ứng dụng đang chạy nhưng service lâu sống vẫn dùng giá trị được chụp tại startup; hãy so sánh nhu cầu cập nhật runtime và vòng đời của các cách truy cập Options.
Một dịch vụ có nhiều nhà cung cấp email với thông số kết nối khác nhau nhưng cùng kiểu cấu hình, code dần xuất hiện hàng loạt điều kiện theo tên nhà cung cấp; hãy thiết kế cấu hình nhiều tên và quy tắc lựa chọn.
Một hệ thống bật tính năng mới cho staging nhưng production vẫn báo bật do môi trường chạy bị xác định sai; hãy thiết kế bước kiểm chứng environment và log cấu hình không nhạy cảm khi khởi động.
Một ứng dụng đếm lượt đăng nhập theo vùng dùng dữ liệu cấu hình dạng danh sách, nhưng biến môi trường ghi đè một phần làm các phần tử còn lại từ tệp cũ vẫn tồn tại; hãy xây dựng kiểm tra hợp nhất cấu hình phức hợp.
Một dịch vụ có cấu hình timeout dạng chuỗi tùy ý, lỗi nhập đơn vị làm yêu cầu chờ quá lâu; hãy xác định cách dùng kiểu cấu hình, ràng buộc giá trị và kiểm thử giới hạn.
Một ứng dụng đọc tham số kết nối ngay trong constructor của nhiều controller, khiến việc thay môi trường kiểm thử rất khó; hãy thiết kế cách gom cấu hình vào dịch vụ có thể thay thế và quản lý lỗi.
Một API cần khởi động trên nhiều cổng dành cho nội bộ và công khai, nhưng trên container chỉ một cổng được lắng nghe; hãy phân tích tương tác giữa URL hosting, cấu hình Kestrel và ánh xạ cổng.
Một dịch vụ nền chạy tác vụ định kỳ ngay khi host bắt đầu, nhưng làm ứng dụng mất quá nhiều thời gian mới nhận HTTP request; hãy phân tách khởi tạo bắt buộc và công việc nền sao cho startup có thể kiểm soát.
Một HostedService mở kết nối tới hệ thống ngoài và không đóng khi ứng dụng tắt, gây lỗi khi triển khai liên tục; hãy thiết kế vòng đời start, stop, cancellation và giải phóng tài nguyên.
Một lớp xử lý đơn hàng được đăng ký Singleton nhưng constructor lại nhận DbContext Scoped, dẫn đến lỗi kiểm tra scope; hãy phân tích cách chọn lifetime và tái cấu trúc phụ thuộc.
Một dịch vụ tạo mã giao dịch được đăng ký Transient nhưng giữ cache nội bộ để tránh sinh mã trùng, khiến mỗi lần inject có trạng thái khác nhau; hãy thiết kế nơi sở hữu trạng thái và quy tắc đồng bộ.
Một middleware giữ đối tượng service Scoped trong field được tạo tại lúc khởi động rồi tái sử dụng qua nhiều request; hãy xác định nguyên nhân sai lifetime và cách truy cập dependency theo request.
Một ứng dụng cần dùng một repository trong background job khi không có HTTP request, nhưng cố inject thẳng repository scoped vào singleton worker; hãy thiết kế tạo và hủy scope cho từng lần chạy.
Một dịch vụ quản lý đơn có nhiều implementation tùy loại thanh toán, nhưng controller phải tự new từng lớp theo switch; hãy thiết kế cách cung cấp dependency và chọn chiến lược nghiệp vụ mà vẫn dễ kiểm thử.
Một thành phần gửi thông báo dùng HttpClient được tạo mới cho mỗi request, sau đợt tải cao xuất hiện lỗi cạn socket; hãy thiết kế vòng đời HTTP client và cách quản lý kết nối ra bên ngoài.
Một singleton cache dùng Dictionary thường được nhiều request ghi cùng lúc và thỉnh thoảng ném exception; hãy xác định yêu cầu thread safety và cách kiểm tra đồng thời.
Một service có IDisposable giữ file handle nhưng được tạo thủ công ngoài DI và không bao giờ giải phóng; hãy xác định người sở hữu vòng đời và cách đảm bảo dispose trong cả đường lỗi.
Một nhóm muốn cho tất cả request đi qua transaction dùng repository và DbContext scoped, nhưng các async task con tiếp tục chạy sau khi response kết thúc; hãy đánh giá rủi ro scope bị hủy và thiết kế cách chờ tác vụ.
Một endpoint dùng service transient có chi phí tạo rất lớn khiến tốc độ xử lý giảm, trong khi service đó không giữ trạng thái request; hãy thiết kế phép đo và chiến lược thay đổi lifetime an toàn.
Một ứng dụng cần thay implementation gửi email thành fake trong integration test nhưng service lại được truy cập qua biến tĩnh toàn cục; hãy thiết kế cách đưa phụ thuộc về container DI và kiểm tra khả năng thay thế.
Một middleware bắt exception đặt sau endpoint handler, do đó các exception phát sinh trong handler không được định dạng thống nhất; hãy xác định thứ tự pipeline và kiểm tra cả đường thành công lẫn thất bại.
Một ứng dụng bật HTTPS redirection sau proxy TLS termination và liên tục chuyển hướng vòng lặp; hãy phân tích forwarded scheme, trust proxy và thứ tự middleware trước khi chỉnh redirect.
Một API áp dụng CORS nhưng browser không gửi được POST vì preflight bị chặn bởi middleware xác thực; hãy thiết kế lại thứ tự middleware và kiểm tra quy tắc origin, method, header.
Một nhóm cho phép mọi origin kèm credentials để sửa lỗi CORS trong thử nghiệm, khiến cấu hình production không an toàn; hãy đề xuất chính sách origin có kiểm soát và phép kiểm thử trình duyệt.
Một hệ thống phục vụ file tĩnh trong thư mục upload và cho phép người dùng tải lên nội dung tùy ý, làm lộ tệp riêng tư; hãy phân biệt public static files với tài nguyên cần authorization.
Một middleware đo thời gian response đặt không đúng vị trí nên bỏ sót thời gian của middleware xác thực và lỗi; hãy xác định phạm vi đo và vị trí hợp lý trong pipeline.
Một ứng dụng dùng middleware ghi lại toàn bộ header và body để hỗ trợ điều tra nhưng vô tình log mật khẩu và bearer token; hãy thiết kế quy tắc redaction, giới hạn dung lượng và phân quyền truy cập log.
Một endpoint trả dữ liệu JSON đã bật response compression nhưng một số client cũ báo nội dung không đọc được; hãy thiết kế kiểm tra khả năng thương lượng encoding và phạm vi nén an toàn.
Một website phục vụ trang công khai và API riêng, nhưng một middleware kiểm tra cookie đang áp dụng cả file CSS nên trang đăng nhập mất giao diện; hãy thiết kế ranh giới xử lý request và cách loại trừ hợp lý.
Một ứng dụng có middleware sửa status code 404 thành trang HTML, làm client API nhận HTML thay vì Problem Details; hãy xác định cách phân biệt loại endpoint và xây dựng phản hồi phù hợp.
Một hệ thống muốn áp dụng rate limit khác nhau cho endpoint đăng nhập và endpoint tra cứu công khai, nhưng tất cả đang dùng một giới hạn theo IP; hãy thiết kế phân hoạch và chính sách hạn chế phù hợp.
Một dịch vụ dùng response caching cho dữ liệu cá nhân và vô tình trả kết quả của người dùng A cho người B; hãy đánh giá key cache, header HTTP và ranh giới dữ liệu được phép lưu.
Một ứng dụng bật cookie authentication nhưng người dùng HTTPS đôi khi bị đăng xuất sau proxy, do cookie không được gửi lại; hãy kiểm tra Secure, SameSite, domain và forwarded scheme.
Một trang web cần chặn tệp lớn từ client không đáng tin cậy nhưng server vẫn nạp toàn bộ body vào bộ nhớ trước khi kiểm tra; hãy thiết kế kiểm soát giới hạn ở server và từng endpoint.
Một nhóm chuyển logging lỗi từ middleware tùy chỉnh sang công cụ chung, nhưng exception bị ghi hai lần và status 500 không nhất quán; hãy thiết kế chính sách bắt lỗi, tạo phản hồi và tránh ghi trùng.
Một ứng dụng yêu cầu xác thực sau routing nhưng authorization đặt trước authentication, dẫn đến 403 khó giải thích dù token hợp lệ; hãy xác định các điểm phải kiểm tra trong thứ tự pipeline.
Một hệ thống có endpoint health dùng chung chính sách xác thực, khiến load balancer nhận 401 và đánh dấu mọi instance là không khỏe; hãy thiết kế truy cập health endpoint phù hợp mà không lộ thông tin nội bộ.
Một API có route cho chi tiết sản phẩm và route bắt mọi đường dẫn dưới cùng một tiền tố, khiến yêu cầu nhận nhầm handler; hãy phân tích độ cụ thể, constraint và độ ưu tiên khi khớp endpoint.
Một dự án minimal API cần phân nhóm route theo phiên bản và áp dụng cùng quyền truy cập, nhưng mỗi endpoint đang tự cấu hình lặp; hãy thiết kế nhóm endpoint và quy tắc metadata dùng chung.
Một controller nhận mã đơn hàng qua route nhưng tên tham số route và tên tham số action khác nhau, dẫn đến giá trị mặc định; hãy xây dựng quy trình kiểm tra route template và model binding.
Một API cho phép lọc sản phẩm theo giá từ query string nhưng chuỗi sai định dạng bị chuyển thành giá trị không như kỳ vọng; hãy thiết kế xử lý lỗi binding và phản hồi có thể hiểu.
Một endpoint nhận JSON với trường bắt buộc thiếu, nhưng action vẫn tạo tài nguyên vì chưa có validation rõ ràng; hãy thiết kế ràng buộc đầu vào và kiểm thử body thiếu, null, sai kiểu.
Một nhóm có nhiều action trả lỗi nghiệp vụ theo định dạng khác nhau, khiến frontend phải viết nhiều nhánh xử lý; hãy xây dựng hợp đồng lỗi nhất quán bằng status code và thông tin chi tiết phù hợp.
Một API quản lý khách hàng nhận yêu cầu tạo bản ghi thành công nhưng trả 200 mà không cung cấp URL tài nguyên; hãy đánh giá cách trả trạng thái và location hợp lý cho thao tác tạo mới.
Một endpoint cập nhật tài nguyên bằng PUT nhưng chỉ xử lý các trường xuất hiện trong payload, làm người gọi hiểu sai ý nghĩa cập nhật đầy đủ; hãy làm rõ hợp đồng PUT và PATCH trong thiết kế API.
Một API có hai route cùng method, cùng template sau khi thêm tính năng mới, gây lỗi khớp endpoint mơ hồ lúc runtime; hãy đề xuất kiểm tra định tuyến trước khi phát hành.
Một ứng dụng tải file qua multipart form nhưng file được lưu bằng tên người dùng cung cấp, gây ghi đè tệp hệ thống; hãy thiết kế xác thực loại file và lưu trữ an toàn.
Một trang form MVC có trường checkbox không được gửi khi bỏ chọn, khiến backend nhầm thành giữ nguyên giá trị cũ; hãy xác định cách bind và kiểm thử các kiểu đầu vào HTML.
Một endpoint lấy ngày sinh từ query string và trả kết quả lệch giữa hai máy có locale khác nhau; hãy thiết kế kiểu dữ liệu, định dạng truyền và kiểm tra độc lập locale.
Một API cung cấp danh sách có phân trang, nhưng khi query sort không hợp lệ vẫn trả 200 với thứ tự bất ngờ; hãy xác định chuẩn kiểm tra tham số và thông tin lỗi.
Một dịch vụ có cùng tên trường trong route, query và body khiến action đôi khi lấy sai giá trị; hãy thiết kế khai báo nguồn binding rõ ràng và kiểm tra trường hợp xung đột.
Một nhóm vừa dùng controller vừa dùng minimal API trong ứng dụng, nhưng hai nhóm có convention xác thực và lỗi khác nhau; hãy xây dựng nguyên tắc cấu hình chung và kịch bản kiểm thử chéo.
Một endpoint có hành động xóa lô 2.000 tài nguyên, một phần thất bại khi đang chạy và client thử lại; hãy thiết kế hợp đồng trạng thái, idempotency và cách báo lỗi từng phần.
Một hệ thống API không giới hạn độ sâu object JSON và người dùng gửi body lồng nhau bất thường gây tăng CPU; hãy xác định cách giới hạn parse và đo ảnh hưởng lên request pipeline.
Một ứng dụng sử dụng endpoint filter cho yêu cầu audit nghiệp vụ nhưng filter hiện chạy sau khi service đã ghi dữ liệu; hãy phân tích vị trí filter và ranh giới giữa kiểm tra đầu vào với transaction.
Một trang web nhiều người dùng đăng nhập nhưng một số endpoint API chỉ dựa vào việc nút trên UI bị ẩn để bảo vệ chức năng; hãy thiết kế authorization tại server theo hành động và tài nguyên.
Một ứng dụng cấp quyền theo role nhưng nhân viên chỉ được sửa đơn thuộc chi nhánh của mình, dù role trùng với chi nhánh khác; hãy xác định cách kiểm tra resource-based authorization.
Một API dùng JWT bearer token nhưng chấp nhận mọi audience được ký bởi cùng nhà cung cấp, khiến token của ứng dụng khác truy cập được; hãy thiết kế kiểm tra issuer, audience, thời hạn và khóa ký.
Một website dùng cookie xác thực cho thao tác đổi email, nhưng POST có thể bị kích hoạt từ trang ngoài nếu không bảo vệ; hãy xác định ranh giới CSRF và cách kiểm thử antiforgery.
Một API lưu credential trong một singleton service để tái sử dụng, nhưng sau khi người dùng đăng xuất request khác vẫn có thể dùng credential trước; hãy xác định cách cô lập danh tính theo request.
Một nhóm thiết kế đăng nhập liên kết với bên thứ ba, nhưng callback nhận redirect URL do người dùng nhập tùy ý; hãy phân tích nguy cơ open redirect và quy tắc xác nhận URL quay về.
Một ứng dụng thực thi truy vấn theo tenant từ claim token, nhưng trước khi xác thực xong middleware đã tạo scope tenant mặc định; hãy xác định thứ tự xác định danh tính và truy cập dữ liệu.
Một hệ thống lưu khóa mã hóa cookie cục bộ trên mỗi instance, dẫn đến người dùng bị đăng xuất ngẫu nhiên sau load balancing; hãy thiết kế chia sẻ và luân chuyển khóa Data Protection.
Một trang quản trị dùng HTTPS ở proxy nhưng ứng dụng tự sinh URL absolute với giao thức HTTP trong email; hãy xác định cách lấy scheme và host từ dữ liệu proxy tin cậy.
Một API cần bảo vệ endpoint nhạy cảm khỏi brute force nhưng nhiều người dùng dùng chung NAT doanh nghiệp; hãy thiết kế rate limiting kết hợp danh tính, IP và ngưỡng bảo vệ.
Một ứng dụng trả lỗi exception thẳng cho người dùng ở production và làm lộ tên bảng dữ liệu cùng đường dẫn nội bộ; hãy thiết kế phản hồi lỗi và quy trình lưu chi tiết phục vụ điều tra.
Một service tải tài nguyên từ URL do người dùng nhập, đôi khi truy cập được địa chỉ nội bộ trên mạng container; hãy phân tích rủi ro SSRF và quy tắc hạn chế điểm đến.
Một nhóm nhận thấy log request chứa cookie phiên và chuỗi xác thực dưới dạng nguyên văn trong hệ thống tập trung; hãy xác định biện pháp giảm dữ liệu nhạy cảm mà vẫn giữ đủ dấu vết điều tra.
Một API thử nghiệm cho phép cấu hình CORS mở rộng trong development, nhưng cấu hình này bị mang sang production khi release; hãy thiết kế kiểm tra an toàn theo môi trường trước triển khai.
Một nhóm phát triển muốn kiểm thử endpoint theo lộ trình từ routing qua middleware, authentication đến controller mà không chạy server Kestrel thật; hãy thiết kế integration test bằng test host phù hợp.
Một API dùng một dịch vụ email ngoài, làm bài kiểm thử gửi đơn hàng phụ thuộc mạng và thỉnh thoảng thất bại; hãy thiết kế thay dependency trong test và xác minh side effect.
Một integration test tạo người dùng rồi kiểm tra quyền, nhưng dữ liệu từ bài test trước còn trong cơ sở dữ liệu khiến kết quả không ổn định; hãy thiết kế cô lập trạng thái và dọn dữ liệu.
Một ứng dụng có middleware bắt lỗi và correlation ID, nhưng unit test của controller không chứng minh được hành vi toàn pipeline; hãy lựa chọn cấp kiểm thử phù hợp và ca lỗi cần bao phủ.
Một API nhận nội dung JSON có trường thiếu, trường sai kiểu và trường không được phép, nhưng chỉ kiểm thử trường hợp hợp lệ; hãy xây dựng ma trận request và kết quả mong đợi.
Một nhóm thay đổi cấu hình route constraint dẫn đến một số URL cũ trả 404, trong khi unit test service đều qua; hãy thiết kế kiểm thử hồi quy route và mã phản hồi qua HTTP.
Một website có chức năng upload hình ảnh nhưng test chỉ dùng file nhỏ hợp lệ, production thường nhận file quá lớn hoặc metadata sai; hãy thiết kế kịch bản giới hạn tải và kiểm tra body.
Một ứng dụng sử dụng nhiều service scoped, integration test đôi khi lỗi vì fake singleton giữ state giữa các request; hãy xác định cách cấu hình fixture và lifetime fake đúng.
Một hệ thống có health check báo healthy dù cơ sở dữ liệu chưa sẵn sàng sau deploy, khiến load balancer gửi traffic quá sớm; hãy thiết kế tách liveness và readiness theo phụ thuộc.
Một endpoint chậm ngẫu nhiên, log chỉ có tổng thời gian mà không rõ phần HTTP, DB hay dịch vụ ngoài; hãy thiết kế structured logging, tracing và thời gian từng bước có correlation.
Một ứng dụng ghi nhiều log chuỗi tự nối, khiến khó lọc lỗi theo tenant và endpoint sau khi triển khai; hãy thiết kế trường log cấu trúc và quy tắc hạn chế dữ liệu cá nhân.
Một API bị tăng tần suất HTTP 503 sau khi số instance được mở rộng, nhưng metric chỉ ghi tổng request thành công; hãy đề xuất bộ chỉ số về latency, error, saturation và phân tầng theo instance.
Một dịch vụ xử lý đơn hàng qua nhiều API nhưng trace bị đứt khi gọi hệ thống ngoài, khiến khó xác định nơi bị chậm; hãy thiết kế cơ chế truyền trace context và đối chiếu log giữa dịch vụ.
Một ứng dụng bị giảm hiệu năng vì ghi log quá chi tiết trong vòng lặp mỗi request; hãy xác định mức log, sampling và phương pháp đo chi phí quan sát.
Một dịch vụ có các metric độ trễ gắn nhãn bằng ID khách hàng, dẫn tới cardinality tăng rất cao; hãy thiết kế lại chiều đo để vẫn tìm được điểm nghẽn mà không gây bùng nổ nhãn.
Một nhóm chỉ theo dõi thời gian phản hồi trung bình và bỏ qua các request rất chậm của một số người dùng; hãy thiết kế theo dõi phân vị thời gian và kiểm tra dưới tải.
Một ứng dụng dùng memory cache trên từng instance để lưu dữ liệu cấu hình, nhưng sau khi mở rộng số pod, các instance trả kết quả khác nhau; hãy xác định cơ chế nhất quán và invalidation.
Một endpoint tốn nhiều CPU vì gọi tuần tự ba dịch vụ bên ngoài độc lập, nhưng thử chạy song song lại làm tăng tải đột ngột; hãy đề xuất cách kiểm soát đồng thời, timeout và đo lợi ích.
Một hệ thống gặp hiện tượng request tồn đọng khi downstream chậm, dẫn tới thread pool starvation trong ASP.NET Core; hãy thiết kế kiểm tra blocking call, async flow và hàng đợi.
Một ứng dụng dùng Task.Run cho mọi request để chạy công việc lâu sau khi trả HTTP 200, nhưng công việc mất khi tiến trình restart; hãy phân biệt tác vụ trong request và xử lý nền bền vững.
Một nền tảng gửi email thông báo từ background worker có hàng đợi nằm trong bộ nhớ và mất thông điệp khi scale down; hãy thiết kế phương án giao nhận đáng tin cậy và kiểm tra dừng dịch vụ.
Một API gặp nhiều request bị client hủy nhưng truy vấn cơ sở dữ liệu vẫn chạy hết thời gian, làm nghẽn kết nối; hãy thiết kế lan truyền cancellation và theo dõi thời gian tài nguyên còn bị chiếm.
Một website bắt đầu nhận lưu lượng tăng gấp mười sau chiến dịch marketing, hệ thống Kestrel cạn kết nối tới downstream trước khi CPU đầy; hãy xây dựng kế hoạch tải và giới hạn tài nguyên để xác định nút thắt.
Một ứng dụng MVC dùng session để lưu giỏ hàng trên máy đơn, nhưng sau load balancing người dùng mất giỏ khi request sang instance khác; hãy thiết kế lưu session phù hợp với triển khai phân tán.
Một nhóm muốn dùng response compression cho dữ liệu API lớn và lo ngại hiệu quả với response nhỏ, CPU cao; hãy xác định tiêu chí chọn nội dung và phương án benchmark.
Một dịch vụ có endpoint quản lý cấu hình gửi ETag nhưng vẫn ghi đè thay đổi của nhân viên khác trong cùng giây; hãy thiết kế precondition HTTP và kiểm tra cập nhật cạnh tranh.
Một ứng dụng triển khai dưới IIS gặp lỗi 502.5 khi process không khởi động, nhưng local Kestrel chạy bình thường; hãy xây dựng quy trình kiểm tra hosting bundle, log khởi động và cấu hình môi trường.
Một ứng dụng IIS hoạt động khi hosting in-process nhưng phát sinh lỗi URL rewrite và proxy khi chuyển sang out-of-process; hãy phân tích đường đi request và điểm khác biệt cần đo.
Một dịch vụ ASP.NET Core triển khai trực tiếp trên Linux với systemd, sau mỗi lần lỗi process không tự khởi động và không có log chuẩn; hãy thiết kế cấu hình service, restart policy và thu thập log.
Một ứng dụng Kestrel nằm sau Nginx trả sai scheme và IP khi tạo link tuyệt đối, đồng thời cho phép header giả mạo từ Internet; hãy thiết kế cấu hình proxy trust và kiểm thử trường hợp giả header.
Một API chạy trong Docker báo sẵn sàng nhưng container vẫn không nhận được request từ host, dù server log đã lắng nghe; hãy kiểm tra địa chỉ bind của Kestrel và ánh xạ cổng container.
Một nhóm đặt mật khẩu DB vào Dockerfile và sau đó phát hiện giá trị nằm trong image layer; hãy thiết kế cung cấp secret khi chạy và kiểm soát việc xuất bản image.
Một ứng dụng lên Kubernetes bị restart liên tục vì liveness check cũng kiểm tra database, trong khi DB chỉ gián đoạn ngắn; hãy thiết kế lại health probes và ngưỡng timeout.
Một dịch vụ nhận SIGTERM khi triển khai rolling update nhưng vẫn đang xử lý yêu cầu ghi đơn hàng, dẫn tới kết quả lửng; hãy thiết kế graceful shutdown, ngừng nhận traffic và giới hạn thời gian chờ.
Một nhóm tăng số replica ASP.NET Core nhưng các lần đăng nhập đang hoạt động bị lỗi khi request chuyển instance; hãy đánh giá Data Protection keys, cookie và thành phần trạng thái cần dùng chung.
Một API được build cho Linux nhưng image runtime thiếu thư viện hệ thống cần thiết nên crash ngay khi khởi động; hãy xây dựng kiểm tra tính tương thích runtime, kiến trúc CPU và dependency.
Một pipeline tạo artifact tự động nhưng đưa cả tệp appsettings.Development chứa thông tin nội bộ vào package phát hành; hãy thiết kế kiểm tra đầu ra build, nguồn cấu hình và bí mật trước deploy.
Một ứng dụng chạy HTTPS trên IIS, nhưng trong container khác lại cần certificate do reverse proxy quản lý; hãy thiết kế ranh giới TLS termination và chính sách chuyển hướng theo từng môi trường.
Một hệ thống cài bản cập nhật vào hai nhóm server nhưng các request đang dùng session dài gặp gián đoạn khi một nhóm đổi phiên bản; hãy thiết kế rolling release và đánh giá tương thích dữ liệu giữa phiên bản.
Một nhóm bật AOT hoặc trimming để giảm kích thước ứng dụng nhưng một số endpoint dùng reflection lỗi trong bản phát hành; hãy thiết kế bước kiểm chứng publish mode và các luồng chức năng nhạy cảm.
Một ứng dụng tạo ảnh Docker từ mã nguồn không khóa phiên bản SDK và package, khiến hai build cùng commit có hành vi khác; hãy xây dựng cách cố định môi trường và ghi metadata build.
Một website sau khi triển khai dưới subpath mới không tải được CSS và route liên kết sâu bị trả 404; hãy kiểm tra PathBase, static files, routing và cấu hình reverse proxy.
Một ứng dụng xử lý HTTP quá chậm sau deploy nhưng chạy tốt bằng dotnet run ở máy dev, khi đo thấy khác biệt về giới hạn CPU và bộ nhớ container; hãy thiết kế phép thử tải trên môi trường đích.
Một dịch vụ trả lỗi kết nối với cơ sở dữ liệu sau deploy do container chưa được cấp secret, nhưng lỗi bị middleware biến thành phản hồi chung không đủ thông tin; hãy thiết kế phân tầng chẩn đoán trong log và health.
Một ứng dụng chạy trên cả IIS và Linux container nhưng hai môi trường dùng cách lưu file tạm khác nhau, khiến upload lớn thất bại; hãy xác định cách cấu hình thư mục lưu tạm và kiểm tra quyền ghi.
Một hệ thống ASP.NET Core sắp mở cho người dùng thật, nhóm chỉ thử endpoint đơn lẻ mà chưa kiểm tra xác thực, routing, proxy, log và shutdown sau deploy; hãy lập kịch bản smoke test xuyên suốt và tiêu chí chặn phát hành.
Một phiên bản mới của ứng dụng nhận 100% lưu lượng ngay và phát sinh 5xx trên một API ít dùng; hãy thiết kế phát hành theo canary, theo dõi tín hiệu và quy trình rollback an toàn.
