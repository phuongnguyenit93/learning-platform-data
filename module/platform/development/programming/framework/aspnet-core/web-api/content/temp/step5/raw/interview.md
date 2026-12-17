Trước khi viết endpoint tạo đơn hàng, bạn xác định tài nguyên, URI, phương thức HTTP, request body và response body của hợp đồng API như thế nào?
Bạn thiết kế URI cho danh sách sản phẩm và một sản phẩm cụ thể sao cho độc lập với cấu trúc bảng dữ liệu hoặc tên lớp C# ra sao?
Một đội muốn dùng một endpoint POST duy nhất cho mọi hành động đọc, tạo, sửa và xóa; bạn đánh giá cách này so với hợp đồng theo ngữ nghĩa HTTP như thế nào?
Bạn quyết định một hành động nghiệp vụ nên được mô hình hóa như tài nguyên con hay một operation riêng dựa trên những tiêu chí nào?
Khi yêu cầu tạo tài nguyên có thể mất nhiều thời gian, bạn chọn phản hồi đồng bộ hay mô hình nhận việc bất đồng bộ bằng HTTP như thế nào?
Bạn phân biệt trường bắt buộc, trường tùy chọn, giá trị null và trường bị bỏ qua trong hợp đồng request cập nhật ra sao?
Trong hợp đồng API công khai, bạn chọn tên trường, định dạng ngày giờ và biểu diễn tiền tệ thế nào để khách hàng không phụ thuộc ngầm vào locale máy chủ?
Bạn định nghĩa các invariant của tài nguyên đơn hàng như trạng thái, tổng tiền và các chuyển đổi hợp lệ trước khi triển khai controller như thế nào?
API cần phục vụ web, mobile và đối tác có nhịp phát hành khác nhau; bạn tránh thay đổi phá vỡ hợp đồng cũ bằng cách nào?
Một endpoint trả về entity EF Core trực tiếp và vô tình lộ trường nội bộ; bạn thiết kế response DTO và chính sách trường công khai như thế nào?
Bạn thiết kế định dạng chuẩn cho mã định danh tài nguyên và kiểm tra đầu vào để tránh nhầm lẫn giữa mã hiển thị và khóa lưu trữ như thế nào?
Bạn xác định điều gì thuộc hợp đồng API ổn định, điều gì chỉ là chi tiết triển khai ASP.NET Core có thể thay đổi ra sao?
Bạn phân biệt khi nào dùng GET, POST, PUT, PATCH và DELETE dựa trên ngữ nghĩa an toàn, tính idempotent và phạm vi thay đổi như thế nào?
Với endpoint POST tạo tài nguyên thành công, bạn thiết kế mã trạng thái, body phản hồi và header Location như thế nào?
Khi DELETE xóa thành công một tài nguyên, bạn chọn 204, 200 hay phản hồi khác dựa trên ngữ nghĩa API và dữ liệu cần trả lại ra sao?
Bạn xử lý yêu cầu GET một tài nguyên không tồn tại khác gì với yêu cầu xem tài nguyên có tồn tại nhưng người dùng không được phép truy cập?
Bạn phân biệt 400, 409 và 422 trong hợp đồng API khi dữ liệu sai cú pháp, xung đột trạng thái và vi phạm quy tắc nghiệp vụ như thế nào?
Một client gửi nội dung JSON không đúng Content-Type hoặc API không hỗ trợ kiểu dữ liệu đó; bạn thiết kế phản hồi HTTP và thông báo lỗi ra sao?
Bạn quyết định khi nào phản hồi 202 Accepted thay cho 201 Created đối với yêu cầu tạo báo cáo chạy dài như thế nào?
Khi giới hạn tốc độ bị vượt, bạn trả về thông tin gì cùng 429 để client có thể điều chỉnh hành vi retry một cách an toàn?
Một hệ thống phụ trợ tạm ngừng hoạt động, bạn phân biệt lỗi 503 với lỗi do dữ liệu client gửi và tránh lộ chi tiết hạ tầng như thế nào?
Bạn xác định header nào nên được dùng để mô tả cache, chống lưu dữ liệu nhạy cảm và truyền thông tin về kiểu nội dung phản hồi ra sao?
Bạn thiết kế hợp đồng cho các lỗi xảy ra trước và sau khi response đã bắt đầu gửi để client không hiểu nhầm một phản hồi bị cắt như thế nào?
Bạn quyết định khi nào nên sử dụng một mã lỗi nghiệp vụ ổn định bên trong ProblemDetails ngoài mã trạng thái HTTP ra sao?
Một endpoint danh sách hàng triệu bản ghi cần sắp xếp và phân trang; bạn chọn offset pagination hay cursor pagination dựa trên đặc điểm dữ liệu như thế nào?
Bạn thiết kế thứ tự sắp xếp ổn định với khóa phụ duy nhất để tránh trang bị trùng hoặc mất phần tử khi có bản ghi mới ra sao?
Khi client truyền giới hạn kích thước trang quá lớn, bạn chuẩn hóa hoặc từ chối tham số phân trang và phản ánh giới hạn trong hợp đồng thế nào?
Bạn diễn đạt cú pháp filter nhiều trường và search toàn văn để client không phải ghép những biểu thức SQL vào query string ra sao?
Một API cần hỗ trợ chọn tập trường trả về mà vẫn giữ hợp đồng có thể bảo trì; bạn cân nhắc lợi ích và rủi ro của sparse fieldsets như thế nào?
Bạn thiết kế GET có hỗ trợ ETag và If-None-Match để giảm truyền dữ liệu không đổi như thế nào?
Client cập nhật bản ghi bằng dữ liệu cũ trong khi người khác đã sửa; bạn thiết kế If-Match và phản hồi khi precondition thất bại ra sao?
Bạn phân biệt xung đột optimistic concurrency ở cơ sở dữ liệu với xung đột hợp đồng HTTP mà client cần giải quyết thế nào?
Thiết bị di động gửi lại POST sau mất mạng dù server đã tạo dữ liệu; bạn thiết kế idempotency key và quy tắc lưu kết quả ra sao?
Bạn xử lý idempotency key trùng nhưng payload khác và xác định thời hạn giữ khóa dựa trên tiêu chí nào?
Bạn chọn ranh giới versioning API theo URL, header hay media type và giải thích ảnh hưởng tới client, cache và tài liệu ra sao?
Bạn quyết định dùng Minimal APIs hay API controller cho một dịch vụ dựa trên độ phức tạp endpoint, validation, filters và chuẩn tổ chức mã như thế nào?
Bạn thiết kế route group cho một nhóm endpoint có chung prefix, metadata và authorization trong Minimal APIs như thế nào?
Trong Minimal API, bạn phân biệt binding tham số từ route, query, header, body và service được DI cấp khi tên có thể xung đột ra sao?
Một handler Minimal API nhận nhiều tham số đơn giản và một đối tượng tổng hợp; bạn tổ chức hợp đồng binding như thế nào để tránh khó đọc?
Bạn dùng các kiểu kết quả có type rõ ràng trong Minimal APIs để mô tả được các phản hồi 200, 400 và 404 như thế nào?
Khi handler Minimal API cần kiểm tra đầu vào trước khi chạy nghiệp vụ, bạn lựa chọn validation tại endpoint, service hay endpoint filter như thế nào?
Bạn dùng endpoint filter để xử lý mối quan tâm dùng chung nào và vì sao không đưa mọi quy tắc nghiệp vụ vào filter?
Một route Minimal API có tham số id phải là số nguyên nhưng client gửi chuỗi; bạn giải thích sự khác biệt giữa không khớp route constraint và lỗi binding ra sao?
Bạn tổ chức handler, request DTO và nhóm route Minimal APIs theo feature mà vẫn dễ kiểm thử và duy trì metadata OpenAPI như thế nào?
Bạn xử lý CancellationToken của yêu cầu trong Minimal API để công việc không cần thiết dừng khi client ngắt kết nối ra sao?
Bạn thiết kế API controller với attribute routing và [ApiController] để tạo hợp đồng rõ ràng mà không phụ thuộc tên action như thế nào?
Khi hai action có route và HTTP method chồng lấn, bạn xác định nguyên nhân ambiguous endpoint và chiến lược đặt route ra sao?
Bạn phân biệt [FromRoute], [FromQuery], [FromHeader], [FromBody] và [FromServices] trong binding action parameter như thế nào?
Một request cần vừa lấy id trên URL vừa nhận DTO JSON trong body; bạn mô tả cơ chế binding và kiểm tra sự nhất quán giữa hai nguồn ra sao?
Bạn giải thích tác động của [ApiController] đối với lỗi ModelState và khả năng tùy chỉnh phản hồi validation như thế nào?
Bạn sử dụng IActionResult, ActionResult<T> hoặc kiểu kết quả cụ thể trong controller dựa trên khả năng biểu diễn nhiều status code ra sao?
Controller trả Ok cho mọi tình huống kể cả không tìm được dữ liệu; bạn cải tiến cách biểu diễn thành công và thất bại của action thế nào?
Bạn quyết định dùng custom model binder khi nào thay vì parse DTO đơn giản hoặc service chuyên trách xử lý nghiệp vụ?
Bạn thiết kế action bất đồng bộ để không chặn thread trong lúc truy cập I/O và xác định nơi nên truyền CancellationToken ra sao?
Bạn tách controller mỏng khỏi service nghiệp vụ và tầng persistence để tránh business logic phụ thuộc trực tiếp HTTP context như thế nào?
Bạn phân biệt kiểm tra dữ liệu đầu vào về định dạng, giới hạn giá trị và ràng buộc nghiệp vụ cần truy cập dữ liệu như thế nào?
Bạn thiết kế validation cho DTO có thuộc tính required, giới hạn độ dài và khoảng giá trị nhưng vẫn phân biệt field vắng mặt với null ra sao?
Một API nhận danh sách nhiều item nhưng chỉ vài item sai; bạn lựa chọn trả lỗi toàn yêu cầu hay chấp nhận từng phần dựa trên hợp đồng như thế nào?
Bạn chuẩn hóa thông báo lỗi validation theo tên trường để client có thể hiển thị lỗi ngay cạnh control tương ứng ra sao?
Bạn thiết kế ProblemDetails nhất quán cho lỗi 4xx và 5xx trong ASP.NET Core nhưng tránh lộ stack trace ở production như thế nào?
Bạn phân biệt xử lý exception toàn cục bằng middleware với trả lỗi dự kiến ngay trong endpoint hoặc service như thế nào?
Một service ném exception khi không tìm thấy bản ghi; bạn cân nhắc ánh xạ exception thành 404 mà không nuốt lỗi lập trình thế nào?
Bạn lựa chọn correlation ID hoặc trace ID trong payload lỗi để đội hỗ trợ truy vết mà không công khai chi tiết hệ thống ra sao?
Bạn thiết kế validation cho enum không hợp lệ, ngày bắt đầu sau ngày kết thúc và danh sách vượt số phần tử cho phép như thế nào?
Bạn xử lý JSON sai cú pháp khác với JSON hợp lệ nhưng DTO không qua validation về mặt response và logging như thế nào?
Bạn tránh dùng exception để điều khiển mọi nhánh nghiệp vụ thông thường nhưng vẫn bảo toàn thông tin lỗi quan trọng ra sao?
Bạn kiểm thử hợp đồng lỗi có cùng cấu trúc giữa Minimal API, controller và middleware như thế nào?
Bạn giải thích cách ASP.NET Core xử lý một HTTP request đi qua middleware, routing, authorization và endpoint như thế nào?
Bạn xác định thứ tự middleware xử lý exception, HTTPS redirection, routing, CORS, authentication và authorization dựa trên phụ thuộc của từng bước ra sao?
Một middleware tự đọc request body để ghi log khiến model binding ở endpoint nhận body rỗng; bạn khắc phục và giới hạn dữ liệu ghi log như thế nào?
Bạn phân biệt middleware toàn ứng dụng, endpoint filter và action filter dựa trên thời điểm chạy và phạm vi tác động như thế nào?
Bạn thiết kế middleware ghi thời gian xử lý yêu cầu nhưng không ghi nhầm body chứa thông tin nhạy cảm như thế nào?
Bạn phân biệt DI singleton, scoped và transient và kiểm tra rủi ro khi singleton giữ trực tiếp một scoped DbContext ra sao?
Bạn tổ chức constructor injection cho service nghiệp vụ và xác định lúc nào nên sử dụng factory thay vì tạo đối tượng thủ công như thế nào?
Bạn thiết kế cấu hình options theo môi trường và validation lúc ứng dụng khởi động để phát hiện endpoint URL hoặc khóa cấu hình thiếu ra sao?
Bạn xử lý cấu hình bí mật giữa môi trường local, CI và production sao cho không bị commit vào repository hay đưa vào response ra sao?
Bạn lựa chọn chính sách lỗi và trạng thái health check khi database mất kết nối nhưng API vẫn có endpoint đọc cache hoạt động như thế nào?
Bạn thiết kế luồng request cancellation xuyên qua controller, service và tầng dữ liệu để tránh giữ tài nguyên sau khi client rời đi ra sao?
Bạn phân biệt authentication và authorization trong thiết kế endpoint xem hồ sơ theo id và xác định vị trí áp dụng mỗi bước như thế nào?
Bạn thiết kế policy-based authorization cho hành động chỉ người thuộc vai trò quản lý mới được phê duyệt thay vì rải logic role trong từng action ra sao?
Một người dùng đã đăng nhập nhưng cố truy cập đơn hàng của người khác; bạn thực hiện kiểm tra quyền trên tài nguyên tại đâu và xử lý phản hồi thế nào?
Bạn giải thích khác biệt giữa 401 và 403 cho client API đang thiếu token so với token hợp lệ nhưng thiếu quyền như thế nào?
Bạn cấu hình và kiểm tra các yêu cầu xác thực JWT như issuer, audience, thời hạn và chữ ký trong ASP.NET Core ra sao?
Bạn phân biệt lưu token trong header Authorization với dùng cookie phiên và đánh giá hệ quả CSRF cho từng phương thức ra sao?
Bạn cấu hình CORS cho frontend từ một domain cho phép mà tránh nhầm CORS với cơ chế bảo vệ API khỏi client không phải browser như thế nào?
API nhận chuỗi tìm kiếm từ client và dùng truy vấn database; bạn ngăn SQL injection bằng cách tổ chức tầng truy cập dữ liệu như thế nào?
Bạn thiết kế giới hạn kích thước request body và kiểm soát upload file nhằm tránh cạn tài nguyên hoặc chấp nhận tệp nguy hiểm như thế nào?
Bạn tránh lộ dữ liệu nhạy cảm trong exception, log và tài liệu OpenAPI khi tạo endpoint có thông tin cá nhân như thế nào?
Bạn xác định chính sách rate limiting theo tài khoản, API key hoặc IP khi hệ thống đứng sau reverse proxy ra sao?
Bạn cân nhắc dùng antiforgery token với API được gọi qua cookie trình duyệt và các endpoint sử dụng token bearer trong header như thế nào?
Bạn thiết kế ranh giới transaction khi một request phải tạo đơn hàng và trừ tồn kho nhưng có thể gặp lỗi giữa chừng như thế nào?
Bạn quyết định đơn vị lifetime của DbContext trong ASP.NET Core và giải thích vì sao không chia sẻ cùng instance trên nhiều request song song ra sao?
Một endpoint trả danh sách đơn hàng và tên khách gây N+1 query; bạn đo và sửa cách tải quan hệ bằng EF Core như thế nào?
Bạn thiết kế projection thành DTO ở tầng truy vấn để chỉ lấy cột cần thiết và tránh serialize vòng tham chiếu entity ra sao?
Bạn xác định lúc nào nên dùng AsNoTracking cho endpoint đọc dữ liệu và khi nào cần change tracking để cập nhật ra sao?
Một request cập nhật số dư gặp xung đột do hai client cùng sửa; bạn chọn optimistic concurrency và mô hình phản hồi lỗi thế nào?
Bạn xử lý lỗi unique constraint khi hai request tạo cùng một mã nghiệp vụ cùng lúc mà vẫn trả phản hồi có ý nghĩa ra sao?
Bạn thiết kế phân trang ở database trước khi materialize kết quả để không kéo hàng trăm nghìn bản ghi vào bộ nhớ API như thế nào?
Bạn lựa chọn cách truyền CancellationToken vào EF Core query và tránh gọi các thao tác đồng bộ chặn thread như thế nào?
Bạn xử lý quy trình ghi dữ liệu thành công nhưng gửi thông điệp tích hợp thất bại và cân nhắc transactional outbox ra sao?
Bạn đánh giá việc chia sẻ DbContext giữa endpoint và background worker, rủi ro thread safety và phạm vi DI phù hợp như thế nào?
Khi endpoint trả kết quả tổng hợp nhiều nguồn dữ liệu, bạn thiết kế khả năng chịu lỗi từng nguồn và làm rõ dữ liệu thiếu với client ra sao?
Bạn xây OpenAPI document từ hợp đồng endpoint để mô tả path, method, request schema, response schema và status code thế nào?
Bạn đảm bảo endpoint Minimal API và controller cùng công bố các response 2xx, 4xx và mô hình lỗi chính xác trong OpenAPI bằng cách nào?
Một request DTO có field không được phép client gửi dù entity chứa field đó; bạn phản ánh ranh giới request schema và response schema trong OpenAPI ra sao?
Bạn mô tả các scheme bảo mật như bearer token và yêu cầu authorization cho từng operation trong OpenAPI như thế nào?
Bạn thiết kế example request/response cho thao tác tạo tài nguyên để minh họa lỗi validation mà không đưa dữ liệu thật của người dùng vào tài liệu ra sao?
Bạn phát hiện thay đổi phá vỡ hợp đồng qua so sánh OpenAPI giữa hai bản build và xác định mức độ tương thích như thế nào?
Bạn tổ chức versioning tài liệu OpenAPI khi đang có nhiều phiên bản API hoạt động song song cho khách hàng ra sao?
Bạn đánh giá chất lượng client được sinh từ OpenAPI khi có nullable field, enum và kiểu thời gian mà hai phía diễn giải khác nhau như thế nào?
Bạn tổ chức tài liệu OpenAPI khi ứng dụng triển khai sau reverse proxy có prefix khác đường dẫn nội bộ để client tạo URL đúng ra sao?
Bạn xây checklist review hợp đồng OpenAPI trước khi triển khai để đội backend và frontend cùng thống nhất chính sách lỗi, phân trang và xác thực như thế nào?
Một sản phẩm cần đẩy cập nhật trạng thái xử lý cho browser ngay khi có thay đổi; bạn so sánh SignalR với polling HTTP về yêu cầu và chi phí ra sao?
Bạn thiết kế Hub của SignalR để client tham gia nhóm theo tài nguyên nhưng không thể nghe sự kiện của nhóm mà họ không có quyền truy cập như thế nào?
Bạn quản lý kết nối lại SignalR sau khi mất mạng và đồng bộ lại trạng thái đã bỏ lỡ bằng API HTTP như thế nào?
Một client có nhiều tab mở cùng một tài khoản, bạn phân biệt connection ID, user identifier và group membership trong SignalR như thế nào?
Bạn thiết kế cơ chế gửi thông báo tới hàng nghìn client trên nhiều instance server và đánh giá nhu cầu backplane hay dịch vụ managed ra sao?
Bạn tránh gửi dữ liệu quá lớn hoặc có tần suất quá cao qua SignalR khiến client chậm tiêu thụ bị tồn hàng đợi như thế nào?
Bạn xác định giới hạn tin cậy của thông điệp thời gian thực từ SignalR và cách xác nhận lại trạng thái nghiệp vụ cuối cùng qua API như thế nào?
Bạn chọn SignalR hay Server-Sent Events cho ứng dụng chỉ cần luồng cập nhật một chiều dựa trên các ràng buộc nào?
Một hệ thống nội bộ cần giao tiếp mạnh về kiểu dữ liệu giữa dịch vụ .NET và dịch vụ ngôn ngữ khác; bạn chọn gRPC hay JSON HTTP API dựa trên tiêu chí nào?
Bạn định nghĩa message và service trong Protocol Buffers để có thể bổ sung trường mà không phá vỡ client cũ như thế nào?
Một lời gọi gRPC có thể mất nhiều thời gian; bạn thiết lập deadline và truyền cancellation tới tầng xử lý dữ liệu ra sao?
Bạn phân biệt unary, server streaming, client streaming và bidirectional streaming của gRPC theo luồng dữ liệu nghiệp vụ như thế nào?
Bạn xử lý lỗi nghiệp vụ gRPC bằng status code, metadata hoặc mô hình phản hồi thích hợp mà không lạm dụng ngoại lệ như thế nào?
Bạn đánh giá yêu cầu HTTP/2, load balancer và reverse proxy trước khi triển khai gRPC trong môi trường production như thế nào?
Browser cần gọi dịch vụ gRPC trực tiếp nhưng hạ tầng hiện tại không hỗ trợ đầy đủ giao thức; bạn đánh giá gRPC-Web hay một lớp HTTP API trung gian thế nào?
Bạn so sánh SignalR với gRPC streaming cho tình huống nhiều người dùng browser nhận cập nhật và dịch vụ backend trao đổi luồng dữ liệu ra sao?
API có lúc phản hồi chậm dưới tải cao; bạn phân biệt độ trễ mạng, hàng đợi thread, truy vấn database và serialization bằng công cụ đo như thế nào?
Bạn thiết kế HttpClient qua IHttpClientFactory để tránh tạo kết nối mới liên tục và kiểm soát timeout khi gọi dịch vụ ngoài như thế nào?
Bạn xác định trường hợp nào nên retry request HTTP tới dịch vụ ngoài và rủi ro nhân đôi tác động nếu thao tác không idempotent ra sao?
Bạn thiết kế timeout, circuit breaker và giới hạn concurrency cho lời gọi phụ trợ để lỗi dây chuyền không kéo sập API chính như thế nào?
Bạn cấu hình response compression và output caching cho API đọc công khai nhưng tránh cache nhầm dữ liệu cá nhân theo token ra sao?
Bạn đánh giá rate limiting theo endpoint và client để bảo vệ tài nguyên mà không làm nghẽn những request quan trọng như thế nào?
Bạn xây structured logging, tracing và metrics để theo dõi một request đi qua middleware, service, database và API bên ngoài như thế nào?
Bạn quyết định cần readiness và liveness health check khác nhau trong môi trường orchestration để tránh restart không cần thiết ra sao?
Bạn phân biệt reverse proxy, forwarded headers và scheme HTTP gốc khi ứng dụng chạy sau TLS termination để không tạo redirect sai như thế nào?
Bạn thiết kế chính sách hủy yêu cầu khi client timeout, đồng thời bảo đảm thao tác ghi đã commit không bị diễn giải nhầm là chưa xảy ra như thế nào?
Bạn dùng WebApplicationFactory để kiểm thử đường đi request thật qua routing, DI, validation và middleware với dependency giả như thế nào?
Bạn tổ chức contract test cho status code, header, body và OpenAPI để ngăn hồi quy khi chuyển endpoint từ controller sang Minimal API như thế nào?
Bạn kiểm thử đồng thời nhiều request cùng cập nhật một tài nguyên để xác định tính nhất quán dữ liệu và response xung đột như thế nào?
Bạn xây các bài kiểm thử cho 400, 401, 403, 404, 409, 429 và 500 sao cho khẳng định đúng cấu trúc lỗi và không lộ thông tin nội bộ như thế nào?
Khi phát hành API có thay đổi schema dữ liệu, bạn lên kế hoạch migration và tương thích với instance ứng dụng chưa được nâng cấp ra sao?
Bạn thiết kế chiến lược rollback khi backend mới đã xử lý và lưu dữ liệu theo định dạng không còn tương thích với phiên bản trước như thế nào?
