Một hệ thống NestJS có các phân hệ tài khoản, đơn hàng và thông báo cùng đặt toàn bộ controller trong AppModule, bạn sẽ phân chia feature module như thế nào để bảo đảm ranh giới nghiệp vụ và khả năng kiểm thử riêng?
Khi thiết kế một module quản lý đơn hàng, bạn sẽ quyết định chức năng nào thuộc controller, service và provider truy cập dữ liệu dựa trên trách nhiệm và mức phụ thuộc ra sao?
Một controller trong NestJS chứa cả truy vấn database, kiểm tra quyền và phát sự kiện, bạn sẽ tách các trách nhiệm này vào các thành phần phù hợp để giảm liên kết và tăng khả năng thử nghiệm như thế nào?
Một provider được khai báo trong OrdersModule nhưng PaymentsModule không thể inject, bạn sẽ kiểm tra metadata providers, exports và imports của hai module theo trình tự nào?
Hai feature module import lẫn nhau vì cùng cần một số dịch vụ, bạn sẽ phân tích nguyên nhân circular dependency và lựa chọn giữa module chung, abstraction và forwardRef như thế nào?
Một nhóm gom mọi service vào SharedModule rồi export tất cả, khiến thay đổi nhỏ kéo theo nhiều module bị ảnh hưởng, bạn sẽ xác định lại ranh giới chia sẻ và phụ thuộc công khai ra sao?
Khi một thư viện NestJS cần cung cấp module có thể cấu hình khác nhau giữa các ứng dụng, bạn sẽ thiết kế dynamic module và hợp đồng cấu hình để tránh phụ thuộc vào môi trường bên ngoài như thế nào?
Một module kết nối hệ thống bên thứ ba phải chọn endpoint và client theo cấu hình lúc khởi động, bạn sẽ cân nhắc cách dùng register hoặc registerAsync của dynamic module như thế nào?
Một hệ thống có nhiều phiên bản API chạy chung một ứng dụng, bạn sẽ bố trí module và controller với versioning để thay đổi hợp đồng đầu ra mà không nhân bản nghiệp vụ vô ích như thế nào?
Khi chuyển một ứng dụng Express thuần sang NestJS, bạn sẽ xác định nơi đưa các route, middleware, xử lý lỗi và logic nghiệp vụ cũ vào cấu trúc module mới như thế nào?
Một controller dùng chung tiền tố route với một controller khác và một số endpoint nhận sai handler, bạn sẽ kiểm tra decorator, version, method và đường dẫn global prefix như thế nào?
Một API cần sử dụng cùng service từ HTTP controller và tác vụ nền, bạn sẽ tổ chức provider để không phụ thuộc vào request/response cụ thể như thế nào?
Một ứng dụng NestJS chứa nhiều module với route gần giống nhau, bạn sẽ xây tài liệu định tuyến và phép thử phát hiện xung đột đường dẫn ra sao?
Một team muốn xây một monorepo NestJS chứa API, worker và thư viện dùng chung, bạn sẽ thiết kế ranh giới các ứng dụng và thư viện để tránh truy cập ngược vào chi tiết triển khai như thế nào?
Một hệ thống muốn tách PaymentsModule sang dịch vụ riêng trong tương lai, bạn sẽ xác định hợp đồng public của module hiện tại để giảm chi phí tách dịch vụ như thế nào?
Khi một lớp service được gắn @Injectable nhưng không tìm thấy dependency lúc khởi tạo, bạn sẽ đọc thông báo lỗi DI và kiểm tra phạm vi đăng ký token như thế nào?
Một provider được định nghĩa bằng useClass, useValue và useFactory trong ba môi trường khác nhau, bạn sẽ lựa chọn từng cơ chế theo nhu cầu thay thế implementation, mock và khởi tạo bất đồng bộ ra sao?
Một lớp phụ thuộc vào cổng gửi email thay vì class thư viện cụ thể, bạn sẽ dùng injection token để cung cấp implementation thực và giả trong NestJS như thế nào?
Một provider sử dụng interface TypeScript làm kiểu tham số constructor nhưng Nest không thể inject lúc chạy, bạn sẽ giải thích giới hạn metadata runtime và thiết kế token tiêm phụ thuộc ra sao?
Một module đăng ký cùng một token provider nhiều lần ở các phạm vi module khác nhau, bạn sẽ xác định instance nào được dùng và cách tránh cấu hình chồng chéo như thế nào?
Một service mặc định singleton lưu dữ liệu người dùng vào thuộc tính instance và gây rò rỉ thông tin giữa hai request, bạn sẽ phân tích lifetime của provider và tổ chức trạng thái theo request ra sao?
Khi cần một thông tin riêng cho từng HTTP request trong service, bạn sẽ so sánh request-scoped provider với phương án truyền dữ liệu qua tham số theo chi phí và khả năng bảo trì như thế nào?
Một request-scoped provider kéo theo nhiều provider phụ thuộc khác phải khởi tạo lại, bạn sẽ đo ảnh hưởng đến hiệu năng và thiết kế lại phạm vi phụ thuộc như thế nào?
Một provider transient được inject ở nhiều nơi nhưng team kỳ vọng tất cả dùng cùng một bộ đệm, bạn sẽ giải thích khác biệt giữa transient và singleton và kiểm tra instance identity ra sao?
Một lớp cần resolve provider theo token vào lúc chạy thay vì inject tĩnh trong constructor, bạn sẽ cân nhắc sử dụng ModuleRef và quản lý scope như thế nào?
Một nhóm dùng forwardRef ở nhiều module để xử lý lỗi khởi tạo phụ thuộc vòng, bạn sẽ phân tích vì sao đó có thể chỉ là biện pháp kỹ thuật tạm và đề xuất ranh giới rõ hơn ra sao?
Một provider phải đọc secret từ kho ngoài trước khi dùng, bạn sẽ thiết kế async factory provider và chiến lược báo lỗi khởi tạo khi kho secret không khả dụng như thế nào?
Hai module dùng cùng database client nhưng đăng ký client độc lập khiến số kết nối tăng gấp đôi, bạn sẽ xác định quyền sở hữu provider kết nối và cách export dùng chung ra sao?
Một unit test muốn thay service gửi email thật bằng spy, bạn sẽ override provider trong testing module để kiểm tra nội dung thông báo mà không gửi email thực như thế nào?
Khi một module cung cấp provider tùy chỉnh theo symbol token, bạn sẽ quản lý việc export, import và tránh trùng token giữa thư viện nội bộ như thế nào?
Một ứng dụng dùng nhiều cấu hình database theo tenant, bạn sẽ thiết kế provider factory chọn kết nối mà không tạo trạng thái tenant dùng chung nguy hiểm ra sao?
Một module cấu hình nạp biến môi trường nhưng service truy cập ConfigService nhận giá trị undefined trên production, bạn sẽ kiểm tra thứ tự nạp và validate cấu hình bắt buộc như thế nào?
Một nhóm dùng ConfigModule ở nhiều feature module và tạo các quy ước đặt tên cấu hình không nhất quán, bạn sẽ tổ chức cấu hình theo namespace và kiểm thử các trường hợp thiếu giá trị ra sao?
Một ứng dụng cần dùng mật khẩu cơ sở dữ liệu và khóa API nhưng team muốn ghi log mọi cấu hình lúc khởi động, bạn sẽ phân định dữ liệu nào được ghi để chẩn đoán mà không làm lộ bí mật như thế nào?
Một service mở kết nối tới broker trong onModuleInit nhưng ứng dụng vẫn báo sẵn sàng dù broker chưa kết nối, bạn sẽ quản lý khởi tạo bất đồng bộ và readiness như thế nào?
Bạn sẽ phân biệt các mốc onModuleInit, onApplicationBootstrap và onModuleDestroy khi quyết định khởi tạo cache, bắt đầu consumer và giải phóng tài nguyên trong NestJS như thế nào?
Một ứng dụng NestJS chạy trong container nhận SIGTERM nhưng worker vẫn giữ kết nối, bạn sẽ cấu hình shutdown hooks và kiểm chứng quá trình đóng provider như thế nào?
Một provider tạo timer nền trong constructor và timer tiếp tục chạy sau khi test hoàn tất, bạn sẽ phân tích vòng đời provider và cách hủy công việc khi đóng ứng dụng như thế nào?
Một nhóm dùng global module cho mọi dịch vụ cơ sở hạ tầng để tránh imports, bạn sẽ đánh giá sự tiện lợi so với tính hiển thị phụ thuộc và nguy cơ ghép cứng như thế nào?
Khi ứng dụng NestJS cần chạy với Express hoặc Fastify adapter, bạn sẽ xác định API nào thuộc lớp trừu tượng Nest và phần nào phụ thuộc adapter cụ thể như thế nào?
Một frontend gửi JSON cho endpoint nhưng DTO không được validate, bạn sẽ xác định vị trí và phạm vi áp dụng ValidationPipe cùng các quy tắc dữ liệu nào trước khi truyền vào service?
Một controller nhận id dạng chuỗi trong URL nhưng service cần số nguyên dương, bạn sẽ dùng pipe chuyển đổi và xử lý các trường hợp id không hợp lệ ra sao?
Một payload cập nhật hồ sơ chứa trường role không được định nghĩa trong DTO, bạn sẽ đánh giá cấu hình whitelist và forbidNonWhitelisted để ngăn sửa trường ngoài hợp đồng như thế nào?
Một DTO chứa object lồng nhau nhưng bộ validation chỉ kiểm tra thuộc tính lớp ngoài, bạn sẽ kiểm tra việc chuyển kiểu và validation nested object như thế nào?
Khi một API nhận dữ liệu ngày tháng không có múi giờ rõ ràng, bạn sẽ tổ chức DTO, pipe và validation để tránh diễn giải khác nhau giữa client và server như thế nào?
Một ứng dụng áp dụng global ValidationPipe nhưng một số route đặc biệt cần giới hạn chặt hơn, bạn sẽ phối hợp pipe toàn cục, controller-level và parameter-level như thế nào?
Một custom pipe thực hiện truy vấn database để kiểm tra mã sản phẩm, bạn sẽ quyết định logic nào là chuẩn hóa dữ liệu và logic nào nên nằm ở service nghiệp vụ như thế nào?
Một controller trả lỗi 400 với thông tin validation không nhất quán giữa các endpoint, bạn sẽ định nghĩa cấu trúc lỗi và exception factory theo hợp đồng API như thế nào?
Một decorator tự viết dùng để lấy current user từ request, bạn sẽ thiết kế parameter decorator và đánh giá yêu cầu hoạt động ở HTTP so với GraphQL như thế nào?
Một endpoint có cả query parameter, path parameter và body, bạn sẽ đặt các pipe kiểm tra ở từng nơi như thế nào để tránh tin rằng dữ liệu nào đã được xác thực tự động?
Một ứng dụng bật transform trong ValidationPipe và dữ liệu số từ query được ép kiểu không như kỳ vọng, bạn sẽ kiểm chứng khai báo DTO, metadata và phép chuyển kiểu ra sao?
Khi quy tắc xác thực dữ liệu phụ thuộc nhiều trường cùng lúc, bạn sẽ phân biệt class-level validation, custom validator và kiểm tra bất biến nghiệp vụ trong service như thế nào?
Một controller nhận file upload với metadata JSON nhưng người dùng gửi file quá lớn hoặc không đúng định dạng, bạn sẽ tổ chức interceptor, parser và validation theo ranh giới nào?
Một API phải xác minh header tùy chỉnh từ gateway, bạn sẽ đánh giá đâu là validation cú pháp, đâu là xác thực nguồn và không tin dữ liệu do client tự điền như thế nào?
Một ứng dụng dùng pipe để tự sửa mọi lỗi đầu vào mà không trả thông báo, bạn sẽ xác định khi nào chuẩn hóa được chấp nhận và khi nào cần từ chối request như thế nào?
Một endpoint quản trị chỉ cần role Admin, bạn sẽ tổ chức authentication guard và authorization guard như thế nào để phân biệt chưa đăng nhập với không đủ quyền?
Một guard đọc metadata từ decorator @Roles trên method và class, bạn sẽ quyết định ưu tiên, kế thừa hay kết hợp yêu cầu role ở hai cấp như thế nào?
Khi guard dùng ExecutionContext, bạn sẽ phân biệt cách lấy thông tin request từ HTTP, GraphQL và microservice để tránh giả định mọi ngữ cảnh là HTTP như thế nào?
Một user đăng nhập nhưng chỉ được đọc hóa đơn thuộc tổ chức mình, bạn sẽ phối hợp guard ở mức tuyến với kiểm tra quyền theo tài nguyên sau khi tải dữ liệu như thế nào?
Một hệ thống có guard toàn cục và một số route public, bạn sẽ thiết kế metadata đánh dấu route công khai và kiểm chứng không vô tình mở các endpoint nhạy cảm ra sao?
Một guard gọi service bên ngoài để xác thực token và timeout thường xuyên, bạn sẽ đánh giá chính sách fail-closed, timeout và cache kết quả xác thực như thế nào?
Một nhóm triển khai xác thực bằng Passport trong NestJS nhưng guard chạy đúng ở HTTP và thất bại trong GraphQL resolver, bạn sẽ kiểm tra chuyển đổi ngữ cảnh để lấy request như thế nào?
Một endpoint nhận JWT đúng chữ ký nhưng audience không đúng dịch vụ, bạn sẽ xác định chỗ validate token và ranh giới tin cậy của các claim ra sao?
Một người dùng mất role sau khi token được cấp nhưng vẫn gọi API thành công đến lúc token hết hạn, bạn sẽ phân tích chính sách thu hồi quyền và thời gian tồn tại claim như thế nào?
Một hệ thống muốn phân quyền theo hành động Read, Edit và Approve trên cùng tài nguyên, bạn sẽ thiết kế policy/permission trong NestJS thay vì rải điều kiện role trong controller như thế nào?
Một interceptor log cần đo thời gian thực thi handler và thông tin lỗi, bạn sẽ áp dụng nó quanh luồng Observable của NestJS như thế nào để vẫn ghi nhận khi handler thất bại?
Một interceptor chuyển đổi dữ liệu thành envelope có data và metadata, bạn sẽ kiểm tra sự tương thích với endpoint stream, file download và lỗi HTTP như thế nào?
Một controller trả đối tượng có trường passwordHash và team dùng interceptor để serialize response, bạn sẽ kiểm chứng quy tắc loại trường nhạy cảm và giới hạn của việc chỉ phụ thuộc serialization như thế nào?
Một interceptor cache được gắn ở controller nhưng có dữ liệu riêng theo user, bạn sẽ thiết kế khóa cache và quyết định endpoint nào không được cache để tránh lộ dữ liệu chéo người dùng như thế nào?
Khi nhiều interceptor được áp dụng ở global, controller và method, bạn sẽ xác minh thứ tự trước và sau handler cùng tác động lên giá trị trả về như thế nào?
Một interceptor dùng map để sửa response nhưng handler trả Promise hoặc Observable, bạn sẽ kiểm tra cách NestJS chuẩn hóa luồng kết quả và nơi đặt biến đổi như thế nào?
Một error filter bắt mọi exception rồi luôn trả HTTP 200, bạn sẽ đánh giá hậu quả đối với client, monitoring và hợp đồng mã trạng thái như thế nào?
Một custom exception filter cần xử lý cả HttpException và lỗi nội bộ không dự kiến, bạn sẽ tách phản hồi công khai với thông tin log nhạy cảm ra sao?
Một interceptor ném lỗi sau khi controller đã bắt đầu trả dữ liệu qua stream, bạn sẽ xác định giới hạn khả năng đổi status và chiến lược kết thúc kết nối ra sao?
Một hệ thống gặp nhiều lỗi không rõ xuất phát từ middleware, guard, pipe, interceptor hay controller, bạn sẽ tái dựng thứ tự vòng đời request và đặt điểm đo để truy nguyên như thế nào?
Một ứng dụng dùng custom decorator kết hợp nhiều guard và interceptor, bạn sẽ tạo phép kiểm thử metadata và quyền kế thừa trên class/method như thế nào?
Một nhóm thiết lập global guard bằng APP_GUARD thay vì app.useGlobalGuards, bạn sẽ đánh giá nhu cầu injection dependency và khả năng kiểm thử ở module ra sao?
Một API nhận POST tạo đơn nhưng client retry làm tạo trùng, bạn sẽ tổ chức validation, idempotency key và transaction ở service như thế nào để xử lý yêu cầu lặp?
Một controller gọi provider truy cập database bên trong vòng lặp nhưng không phân trang, bạn sẽ kiểm tra N+1 query, giới hạn payload và cách triển khai phân trang như thế nào?
Một hệ thống muốn sinh OpenAPI từ DTO và decorator trong NestJS, bạn sẽ kiểm chứng tài liệu có đồng bộ với validation, mã lỗi và authentication thực tế ra sao?
Một REST endpoint dùng exception filter để chuyển lỗi từ database, bạn sẽ phân biệt lỗi không tìm thấy tài nguyên, lỗi xung đột dữ liệu và lỗi server mà không để lộ chi tiết SQL như thế nào?
Khi một request cần thay đổi hai bảng và phát sự kiện, bạn sẽ xác định ranh giới giao dịch database và xử lý sự kiện ngoài database trong service như thế nào?
Một hệ thống có HTTP module dùng HttpService để gọi API ngoài và gặp timeout không được xử lý, bạn sẽ phối hợp giới hạn thời gian, retry và chuyển lỗi cho controller ra sao?
Một service nhận dữ liệu từ API ngoài mà cấu trúc phản hồi đôi khi thiếu trường, bạn sẽ tổ chức kiểm chứng DTO của response và xử lý dữ liệu không tin cậy như thế nào?
Một ứng dụng NestJS có CORS cấu hình rộng và cookie dùng đăng nhập, bạn sẽ đánh giá origin, credentials, CSRF và tác động khi chạy sau gateway như thế nào?
Một API nhận yêu cầu quá lớn khiến process dùng nhiều bộ nhớ trước khi vào controller, bạn sẽ thiết kế giới hạn body ở adapter/gateway và phản hồi lỗi phù hợp ra sao?
Một dự án hỗ trợ cả GraphQL và REST, bạn sẽ phân định service nghiệp vụ dùng chung và adapter trình bày dữ liệu để tránh logic bị trùng ở resolver và controller như thế nào?
Một ứng dụng NestJS dùng GraphQL code-first, bạn sẽ tổ chức các object type, input type và resolver để schema công bố phản ánh đúng validation và giới hạn trường nhập như thế nào?
Một dự án GraphQL schema-first có thay đổi SDL nhưng resolver còn dùng kiểu cũ, bạn sẽ kiểm tra cơ chế sinh kiểu, xác minh schema và kiểm thử tương thích như thế nào?
Một GraphQL query lấy danh sách bài viết và trường author gây một truy vấn database cho mỗi bài, bạn sẽ thiết kế DataLoader theo phạm vi request để giảm N+1 như thế nào?
Một GraphQL resolver yêu cầu phân quyền theo từng object được trả về, bạn sẽ lựa chọn guard, service và kiểm tra dữ liệu để bảo vệ quyền ở mức field và resource ra sao?
Một GraphQL endpoint có request chứa nhiều trường lồng nhau gây tải database lớn, bạn sẽ thiết kế giới hạn độ sâu, độ phức tạp và thời gian thực thi truy vấn như thế nào?
Một GraphQL mutation thay đổi trạng thái tài khoản nhưng guard chỉ chạy tại query root, bạn sẽ kiểm tra phạm vi guard ở resolver và policy của mutation như thế nào?
Một hệ thống dùng GraphQL subscription để gửi thay đổi đơn hàng theo thời gian thực, bạn sẽ xác định nơi xác thực kết nối, phân quyền chủ đề và xử lý quyền bị thu hồi như thế nào?
Một GraphQL API trả lỗi không nhất quán với REST API dùng cùng service, bạn sẽ định nghĩa ánh xạ domain error, log và thông tin công khai theo từng transport như thế nào?
Một resolver dùng context chứa user và request nhưng khi chạy test context không có trường cần thiết, bạn sẽ xây cơ chế tạo context và mô phỏng request trong test như thế nào?
Một GraphQL field có chi phí truy vấn cao nhưng thường không được client chọn, bạn sẽ phân tích cách resolver chỉ tải dữ liệu cần thiết khi field được yêu cầu như thế nào?
Một dự án sử dụng federation hoặc nhiều GraphQL service, bạn sẽ xác định ranh giới sở hữu entity, khóa tham chiếu và nguy cơ nhiều service cấp quyền không đồng nhất như thế nào?
Một nhóm muốn sử dụng GraphQL persisted queries để giảm payload nhưng vẫn cho client truyền query tùy ý, bạn sẽ đánh giá lợi ích cache và những rủi ro bảo mật còn lại như thế nào?
Một dịch vụ NestJS dùng BullMQ để xử lý email nền thay vì gửi trong HTTP request, bạn sẽ thiết kế việc đưa job vào queue và phản hồi API khi chưa thể khẳng định email đã gửi như thế nào?
Một processor xử lý job thành công nhưng worker bị mất kết nối trước khi ghi nhận hoàn tất nên job chạy lại, bạn sẽ tổ chức xử lý idempotent và khóa nghiệp vụ như thế nào?
Một hàng đợi gửi thông báo có nhiều job thất bại do upstream timeout, bạn sẽ xác định retry, backoff, số lần thử tối đa và dead-letter hoặc luồng xử lý thủ công ra sao?
Một job xử lý ảnh tiêu tốn nhiều CPU khiến thời gian phản hồi HTTP tăng, bạn sẽ đánh giá tách worker process, mức concurrency và giới hạn bộ nhớ như thế nào?
Một producer gửi job chứa toàn bộ dữ liệu người dùng nhạy cảm vào Redis, bạn sẽ thiết kế payload job, quyền truy cập queue và thời gian lưu dữ liệu như thế nào?
Một ứng dụng NestJS có ba bản sao worker cùng tiêu thụ hàng đợi, bạn sẽ đo throughput, tính công bằng và nguy cơ cùng ghi một record từ job trùng như thế nào?
Một tác vụ tạo báo cáo kéo dài 15 phút nhưng deploy mới dừng worker giữa chừng, bạn sẽ thiết kế shutdown, checkpoint và cơ chế chạy tiếp sau khi job bị gián đoạn như thế nào?
Một hệ thống cần theo dõi tiến độ job và báo trạng thái về frontend, bạn sẽ lựa chọn lưu tiến độ, cơ chế cập nhật và điều kiện khẳng định job đã hoàn tất như thế nào?
Một queue dồn hàng nghìn job sau sự cố dịch vụ email, bạn sẽ thiết kế backpressure, tốc độ tiêu thụ và chính sách ưu tiên để không làm nghẽn các tác vụ quan trọng ra sao?
Một test service gửi email qua queue đã được mock nhưng chưa kiểm tra worker xử lý job thật, bạn sẽ chọn ranh giới unit, integration và end-to-end test cho luồng này như thế nào?
Một controller HTTP đồng thời gọi ClientProxy.send tới microservice NestJS, bạn sẽ thiết kế timeout, chuyển lỗi và xử lý trường hợp không có reply như thế nào?
Một producer dùng ClientProxy.emit phát sự kiện nhưng code lại chờ kết quả như cơ chế request-response, bạn sẽ phân biệt hợp đồng event và message trong thiết kế microservice ra sao?
Một ứng dụng cần giao tiếp giữa dịch vụ qua TCP, Redis, RabbitMQ hoặc Kafka, bạn sẽ chọn transport theo yêu cầu độ bền thông điệp, routing, thông lượng và vận hành như thế nào?
Một consumer NestJS nhận cùng thông điệp đặt hàng nhiều lần do cơ chế gửi lại của broker, bạn sẽ thiết kế idempotency và bảo vệ giao dịch database ra sao?
Một hệ thống dùng RabbitMQ transport và consumer lỗi sau khi ghi database nhưng trước khi ack, bạn sẽ đánh giá cách ack/nack và bảo đảm không mất hoặc xử lý trùng thông điệp như thế nào?
Một microservice Kafka xử lý sự kiện theo key đơn hàng, bạn sẽ xác định yêu cầu về thứ tự, partition key và tác động khi tăng số consumer như thế nào?
Một nhóm triển khai @MessagePattern cho message handler nhưng producer phát @EventPattern tương ứng, bạn sẽ kiểm tra sự khác nhau giữa hợp đồng request-response và event delivery như thế nào?
Một microservice đã khởi động HTTP server nhưng transport kết nối broker thất bại, bạn sẽ tổ chức readiness và health check phản ánh cả hai bề mặt phục vụ như thế nào?
Một sự kiện nghiệp vụ phát từ database transaction nhưng broker tạm ngưng, bạn sẽ đánh giá transactional outbox và phương án phát lại bảo đảm tính nhất quán như thế nào?
Một hệ thống liên lạc giữa các microservice qua nhiều định dạng payload và phiên bản sự kiện, bạn sẽ thiết kế versioning, validation và tương thích producer/consumer như thế nào?
Một NestJS hybrid app vừa có HTTP routes vừa có microservice listener, bạn sẽ xác định cách áp dụng global pipes, guards, interceptors và filters cho từng context ra sao?
Một client gửi truy vấn HTTP rồi microservice con xử lý chậm, bạn sẽ thiết kế timeout tổng, circuit breaker và phản hồi suy giảm thay vì treo vô hạn như thế nào?
Một chuỗi nghiệp vụ đi qua ba microservice nhưng log không liên kết được, bạn sẽ thiết kế trace context, correlation ID và chuẩn ghi log qua các transport như thế nào?
Một microservice có sự kiện không được xử lý vì pattern và serializer giữa hai dịch vụ khác nhau, bạn sẽ kiểm tra hợp đồng transport, payload và cấu hình deserializer như thế nào?
Một hệ thống cần giới hạn quyền truy cập broker và xác thực thông điệp nội bộ, bạn sẽ cân nhắc TLS, credential, phân quyền queue/topic và tin cậy dữ liệu đầu vào ra sao?
Một module dùng Test.createTestingModule để test service nhưng vô tình khởi tạo kết nối database thật, bạn sẽ override provider và thiết kế fixture để unit test có tính quyết định như thế nào?
Một test service gọi repository với nhiều điều kiện tìm kiếm, bạn sẽ sử dụng mock có kiểm soát và xác minh tác động nghiệp vụ thay vì chỉ kiểm tra số lần gọi như thế nào?
Một test controller dùng mock service nên trả 200 đúng, nhưng middleware, guard và pipe thực tế chưa được kiểm tra, bạn sẽ bổ sung integration hoặc e2e test nào?
Một dự án muốn thử HTTP endpoint bằng ứng dụng NestJS khởi tạo từ TestingModule, bạn sẽ thiết kế app.init, request test client và cleanup sau test như thế nào?
Một e2e test chạy thành công khi chạy riêng nhưng thất bại khi chạy song song vì dùng chung database và cache, bạn sẽ cô lập dữ liệu và tài nguyên test như thế nào?
Một guard có metadata role ở class và method, bạn sẽ thiết kế bộ test thể hiện sự ưu tiên và kết hợp quyền ở nhiều cấp decorator như thế nào?
Một custom ValidationPipe thay đổi dữ liệu đầu vào rồi service nhận kết quả sai, bạn sẽ xây test bao phủ giá trị biên, kiểu dữ liệu không hợp lệ và đối tượng lồng nhau ra sao?
Một GraphQL resolver dùng DataLoader phụ thuộc request-scoped context, bạn sẽ thiết kế phép thử xác minh cùng key không bị cache lẫn giữa hai người dùng như thế nào?
Một consumer queue xử lý lại job sau timeout, bạn sẽ xây integration test để chứng minh kết quả cuối không bị ghi trùng hoặc gửi thông báo hai lần ra sao?
Một microservice nhận event thiếu trường bắt buộc và hiện lỗi không có log tương quan, bạn sẽ kiểm tra validation tại biên transport và định dạng báo lỗi có thể quan sát như thế nào?
Một test giả lập downstream API luôn trả thành công nhưng production thường trả 429 hoặc 503, bạn sẽ đưa timeout, retry và backoff vào bài test nhằm tránh lỗi dây chuyền như thế nào?
Một nhóm bật fake timer để test job theo lịch nhưng test treo vì Promise và bộ đếm thời gian không đồng bộ, bạn sẽ kiểm soát đồng hồ và các tác vụ async để đảm bảo tính lặp lại như thế nào?
Một ứng dụng có nhiều module xuất provider với tên token tương tự, bạn sẽ tổ chức test chứng minh từng module lấy đúng dependency khi chạy ứng dụng thật như thế nào?
Một codebase thay ORM adapter ở một module nhưng e2e test chỉ kiểm tra status 200, bạn sẽ xác minh dữ liệu đã được commit, rollback và phân quyền tài nguyên như thế nào?
Một dự án có tỷ lệ code coverage cao nhưng chưa test thứ tự guard, pipe và exception filter, bạn sẽ xây ma trận rủi ro kiểm thử theo vòng đời request như thế nào?
Khi triển khai NestJS sau reverse proxy với HTTPS termination, bạn sẽ kiểm tra forwarded headers, cookie bảo mật và chính sách trust proxy theo HTTP adapter như thế nào?
Một ứng dụng có nhiều instance NestJS và session lưu trong process memory, bạn sẽ thiết kế session store dùng chung hoặc chiến lược xác thực stateless để tránh mất phiên ra sao?
Một endpoint health báo 200 khi app chạy nhưng DB và queue không thể kết nối, bạn sẽ thiết kế liveness và readiness checks phản ánh khả năng phục vụ thực tế như thế nào?
Một deployment gửi SIGTERM khi worker đang xử lý queue và HTTP request chưa xong, bạn sẽ phối hợp shutdown hooks, thời hạn chờ và chiến lược xử lý lại công việc như thế nào?
Một backend chịu tải cao và thấy p95 latency tăng nhưng CPU không bão hòa, bạn sẽ dùng số đo request, dependency, database và queue để tìm điểm nghẽn như thế nào?
Một ứng dụng dùng interceptor log toàn bộ request body và response, bạn sẽ thiết kế redaction cho token, mật khẩu và dữ liệu cá nhân cùng chính sách lưu log ra sao?
Một nhóm dùng exception filter để chuẩn hóa lỗi nhưng các lỗi từ GraphQL và microservice lại có hình dạng khác, bạn sẽ tổ chức quan sát và chuyển đổi lỗi theo transport như thế nào?
Một dự án nâng NestJS lên phiên bản lớn và một số package @nestjs dùng version khác nhau, bạn sẽ rà soát peer dependency, adapter và thay đổi API bằng cách nào?
Một bản nâng cấp chuyển HTTP adapter từ Express sang Fastify khiến upload và middleware khác hành vi, bạn sẽ xây bộ test tương thích và kế hoạch rollout như thế nào?
Một monorepo có API và nhiều worker NestJS cùng dùng một ConfigModule, nhưng mỗi ứng dụng có secret và biến môi trường khác nhau, bạn sẽ thiết kế cấu hình theo ứng dụng và kiểm soát quyền truy cập ra sao?
Một dịch vụ NestJS phát hành phiên bản mới có thay đổi schema sự kiện được tiêu thụ bởi phiên bản cũ, bạn sẽ xây chiến lược tương thích, canary và rollback tránh mất thông điệp như thế nào?
Khi bàn giao hệ thống NestJS gồm HTTP, GraphQL, queue và microservice cho đội vận hành, bạn sẽ tổ chức tài liệu module, hợp đồng transport, dashboard, runbook và phép thử phục hồi như thế nào?
