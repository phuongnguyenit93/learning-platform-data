Một OrdersService trong OrdersModule cần gọi UsersService thuộc UsersModule; cấu hình nào cho phép DI đúng ranh giới module?
A. Chỉ import UsersService trực tiếp trong file OrdersService
B. Export UsersService từ UsersModule rồi import UsersModule vào OrdersModule
C. Chỉ khai báo UsersService trong controllers của OrdersModule
D. Thêm OrdersService vào exports mà không import UsersModule
Đáp án đúng: B

Khi tạo API GET /orders/42 bằng controller gốc orders, tổ hợp decorator nào phù hợp?
A. Dùng @Injectable('orders') và @Get(':id') ở method
B. Dùng @Controller('orders') cùng với @Get(':id')
C. Dùng @Controller(':id') và @Get('orders') ở method
D. Dùng @Module('orders') và @Get(':id') ở method
Đáp án đúng: B

NestJS không inject được EmailService dù class có @Injectable(); nguyên nhân nào cần kiểm trước tiên?
A. EmailService chưa được khai báo làm middleware của ứng dụng
B. EmailService chưa được gắn decorator @Get tại constructor
C. EmailService chưa được thêm vào mảng controllers của module
D. EmailService chưa được đăng ký provider trong module khả dụng
Đáp án đúng: D

Một client thanh toán cần được tạo qua hàm factory nhận ConfigService; khai báo provider nào phù hợp?
A. Dùng useExisting và tạo kết nối mới cho từng lần inject
B. Dùng useClass nhưng truyền callback thay cho class triển khai
C. Dùng useFactory cùng inject: [ConfigService] cho token client
D. Dùng useValue và gọi ConfigService qua constructor của token
Đáp án đúng: C

Hai token PAYMENT_GATEWAY và DEFAULT_GATEWAY phải trỏ cùng một instance provider đã có; nên dùng gì?
A. Dùng useValue với cấu hình chưa khởi tạo connection
B. Dùng useFactory để trả instance mới theo từng lần gọi
C. Dùng useExisting để alias sang provider đã đăng ký
D. Dùng useClass để tạo một instance khác cùng kiểu class
Đáp án đúng: C

Một provider lưu thông tin riêng cho từng request HTTP, không được chia sẻ giữa các request; scope nào phù hợp?
A. Chọn Scope.SINGLETON để cô lập state theo từng request
B. Chọn Scope.DEFAULT để tạo instance mỗi request
C. Chọn Scope.TRANSIENT để giữ một instance mỗi request
D. Chọn Scope.REQUEST, chú ý chi phí tạo theo request
Đáp án đúng: D

Một provider có state mutable theo người dùng được giữ singleton, gây dữ liệu trộn giữa hai request; giải pháp nào thích hợp?
A. Thêm exports để Nest tạo bản sao singleton cho request
B. Gắn @Global vào module để mỗi người có một instance
C. Bỏ state theo request khỏi singleton hoặc đổi phạm vi provider
D. Chuyển provider thành controller để tự tách state request
Đáp án đúng: C

Hai module tham chiếu lẫn nhau bằng imports, gây lỗi circular dependency khi khởi động; bước thiết kế nào nên ưu tiên?
A. Đặt tất cả logic vào middleware để tránh khai báo module
B. Tách trách nhiệm dùng chung để loại vòng phụ thuộc module
C. Bổ sung controllers cho cả hai module để thông qua DI
D. Đổi mọi provider thành request-scoped để cắt vòng imports
Đáp án đúng: B

Một feature module đăng ký DatabaseRepository trong providers và module khác muốn tái sử dụng; điều gì cần thêm?
A. Export provider rồi import feature module tại nơi sử dụng
B. Dùng @Get trên repository để tạo token tiêm phụ thuộc
C. Thêm repository vào controllers của AppModule để công khai
D. Chỉ import file class ở TypeScript nên đủ cấp quyền DI
Đáp án đúng: A

Một ứng dụng thêm ProductsModule mới nhưng route controller của module đó chưa xuất hiện; phần nào phải được gắn vào cây module?
A. Đưa ProductsModule vào exports của mọi service đang sử dụng
B. Đưa ProductsModule vào imports của module ứng dụng liên quan
C. Đưa ProductsController vào middleware của bootstrap function
D. Đưa ProductsController vào providers của một module bất kỳ
Đáp án đúng: B

Một provider cần khởi tạo kết nối sau khi Nest hoàn tất xây dựng các dependency trong module; lifecycle hook nào hợp lý?
A. Dùng onModuleDestroy() để khởi tạo kết nối từ đầu
B. Dùng onModuleInit() cho công việc khởi tạo module
C. Dùng onApplicationShutdown() trước khi các provider sẵn sàng
D. Dùng beforeApplicationShutdown() ngay khi module được tạo
Đáp án đúng: B

Một service được khai báo trong SharedModule nhưng chỉ module đó nhìn thấy, dù AppModule đã import SharedModule; tại sao?
A. AppModule phải tạo lại instance bằng new trong controller
B. Provider cần đặt trong controllers mới cho module khác dùng
C. Module được import luôn ẩn tất cả provider kể cả exports
D. Provider cần được đưa vào exports nếu module khác dùng qua DI
Đáp án đúng: D

Yêu cầu HTTP đi qua middleware, guard, interceptor, pipe rồi controller; thứ tự nào mô tả đúng phần vào handler?
A. Guard rồi pipe, middleware, interceptor vào và handler
B. Pipe rồi controller, middleware, guard và interceptor vào
C. Middleware rồi guard, interceptor vào, pipe và handler
D. Interceptor vào rồi middleware, pipe, handler và guard
Đáp án đúng: C

Một endpoint chỉ cho phép tài khoản có vai trò quản trị truy cập trước khi xử lý handler; extension point nào phù hợp?
A. Interceptor chỉ đọc request body rồi bỏ qua quyền truy cập
B. Pipe đổi dữ liệu response khi handler đã trả kết quả
C. Guard kiểm quyền bằng ExecutionContext trước khi handler chạy
D. Exception filter từ chối mọi request trước khi controller
Đáp án đúng: C

Một route POST có body tạo sản phẩm cần chuẩn hóa giá trị đầu vào hoặc từ chối dữ liệu sai; nên dùng gì?
A. Exception filter để chuyển request JSON thành DTO
B. Guard dùng để tự lưu sản phẩm trước khi kiểm dữ liệu
C. Interceptor để khai báo route parameter theo URL
D. Pipe xử lý biến đổi và kiểm tra dữ liệu trước handler
Đáp án đúng: D

Route GET /products/:id cần id kiểu số nguyên nhưng client gửi /products/abc; cơ chế nào thích hợp?
A. DefaultValuePipe tại @Headers để tự bỏ id không hợp lệ
B. ParseIntPipe tại @Param từ chối id sai định dạng
C. ValidationPipe tại @Res để đọc id từ response object
D. ParseBoolPipe tại @Body để nhận id là chuỗi nguyên
Đáp án đúng: B

Một API bật ValidationPipe với whitelist: true và gửi DTO kèm trường không có decorator validation; hành vi mặc định là gì?
A. Loại trường không được khai báo hợp lệ khỏi đối tượng đầu vào
B. Tự trả 403 cho mọi trường ngoài DTO đã định nghĩa
C. Giữ nguyên tất cả trường ngoài DTO để controller tự xử lý
D. Ghi mọi trường ngoài DTO vào RequestContext cho lần sau
Đáp án đúng: A

Muốn API báo lỗi ngay khi body có trường ngoài whitelist thay vì âm thầm loại đi; cấu hình nào phù hợp?
A. Kết hợp whitelist với forbidNonWhitelisted trong ValidationPipe
B. Thêm @SkipThrottler để bỏ trường thừa trong request
C. Chỉ bật disableErrorMessages để bỏ qua trường bất hợp lệ
D. Chỉ bật transform để tự từ chối tất cả trường không hợp lệ
Đáp án đúng: A

Một DTO chỉ khai báo interface TypeScript nên không mang metadata runtime cho class-validator; hướng nào phù hợp?
A. Chuyển interface sang type alias để runtime thấy cấu trúc
B. Giữ interface và bật sourceMap để tạo validation metadata
C. Dùng class DTO với decorator validation có metadata runtime
D. Đặt validation trong @Controller để tự sinh decorator
Đáp án đúng: C

Một endpoint nhận query pageSize dạng chuỗi từ HTTP nhưng handler muốn number; cần làm gì?
A. Chỉ thêm @Header để biến query thành kiểu số tự động
B. Khai báo parse/transform có kiểm tra trước khi dùng như số
C. Tin rằng mọi query string tự đổi thành number lúc nhận
D. Đặt kiểu number trong TypeScript là đủ để runtime ép kiểu
Đáp án đúng: B

Một interceptor cần ghi lại thời gian xử lý và biến đổi dữ liệu thành response envelope; nên làm gì?
A. Dùng canActivate() để đổi response sau khi handler hoàn tất
B. Dùng transform() trên pipe để xử lý cả response và log
C. Dùng catch() của filter để ghi dữ liệu thành công
D. Dùng next.handle() với RxJS xử lý response Observable
Đáp án đúng: D

Một exception được ném từ controller và cần trả dạng lỗi nhất quán không lộ stack trace; cơ chế nào phù hợp?
A. Exception filter hoặc xử lý lỗi toàn cục trả cấu trúc an toàn
B. Guard tự chuyển mọi exception đã ném thành 200 OK
C. Pipe chỉ có thể ghi log lỗi nhưng không tạo HTTP response
D. Middleware luôn bắt được lỗi sau controller mà không cần next
Đáp án đúng: A

Một controller muốn lấy id từ URL, filter từ query và sản phẩm từ body; tổ hợp decorator nào chính xác?
A. Dùng @Session, @Headers và @Query cho ba nguồn tương ứng
B. Dùng @Headers, @Body và @Param cho ba nguồn tương ứng
C. Dùng @Param, @Query và @Body theo các nguồn dữ liệu
D. Dùng @Body, @Param và @Query cho ba nguồn tương ứng
Đáp án đúng: C

Một endpoint DELETE xóa thành công và không trả body nhưng nhóm muốn status 204 thay vì mặc định; cần dùng gì?
A. Đặt @Param(204) vào handler để đổi HTTP response
B. Đặt @Inject(204) để thay đổi response của controller
C. Đặt @UseGuards(204) để thay đổi mã trạng thái
D. Đặt @HttpCode(204) cho handler và không gửi body
Đáp án đúng: D

Một controller dùng @Res() trực tiếp rồi chỉ return object, làm request chờ vì response chưa gửi; vì sao?
A. Controller bị vô hiệu hóa nếu không khai báo HttpException
B. Phải tự gửi response hoặc bật passthrough khi dùng @Res()
C. @Res chỉ dùng để đọc query nên không điều khiển response
D. Nest luôn tự serialize mọi object ngay cả khi dùng @Res trực tiếp
Đáp án đúng: B

Một ứng dụng đa module muốn áp dụng cùng một cơ chế xác thực ở các HTTP route, trừ một số route công khai; phương án nào hợp lý?
A. Dùng guard toàn cục có đọc metadata ngoại lệ cho route công khai
B. Dùng response interceptor duy nhất để xác thực sau handler
C. Ghi token vào provider singleton rồi không kiểm từng request
D. Gắn logic kiểm quyền vào mỗi DTO validator của body
Đáp án đúng: A

Dịch vụ GraphQL có nghiệp vụ đọc hồ sơ cần trường user với tham số id; thành phần Nest nào mô tả operation tương ứng?
A. Controller dùng @Post() rồi ánh xạ GraphQL tự động
B. Provider dùng @EventPattern() để trả GraphQL result
C. Module dùng @Injectable() để khai báo trường GraphQL
D. Resolver dùng @Query() cùng @Args() cho truy vấn
Đáp án đúng: D

Một GraphQL API muốn tạo đơn hàng và để client yêu cầu các trường response tùy chọn; operation nào phù hợp?
A. Dùng @Mutation() và input type mô tả dữ liệu tạo
B. Dùng @ResolveField() để ghi đơn mà không có mutation
C. Dùng @Query() làm thay đổi trạng thái mặc định
D. Dùng @Subscription() cho thao tác ghi đồng bộ
Đáp án đúng: A

Guard Nest dùng HTTP ExecutionContext để đọc request, nhưng khi áp dụng lên GraphQL resolver lại lấy sai ngữ cảnh; cần gì?
A. Dùng GqlExecutionContext lấy request của GraphQL
B. Dùng ValidationPipe để tự thay thế execution context
C. Dùng Logger để giả lập request HTTP của controller
D. Dùng RpcException để chuyển GraphQL thành HTTP request
Đáp án đúng: A

GraphQL resolver lấy tác giả cho mỗi bài viết trong danh sách 100 bài, dẫn đến 100 lần gọi dữ liệu riêng; kỹ thuật nào phù hợp?
A. Dùng interceptor kết quả để gọi lại cùng query nhiều lần
B. Dùng pipe để cập nhật database khi resolver được gọi
C. Dùng thêm một global guard để gộp các query database
D. Dùng DataLoader theo request để gom truy vấn tác giả
Đáp án đúng: D

Một schema GraphQL khai báo field email không nullable, nhưng resolver có thể trả null cho người chưa xác minh; giải pháp nào phù hợp?
A. Dùng enum number để GraphQL bỏ qua mọi field null
B. Chuyển field sang Subscription để tự có giá trị mặc định
C. Chỉnh nullability hoặc bảo đảm dữ liệu hợp lệ
D. Bỏ validation pipe vì GraphQL luôn tự đổi null thành chuỗi
Đáp án đúng: C

Ứng dụng cần chạy email marketing theo hàng đợi có retry thay vì giữ request HTTP chờ gửi cho 20.000 khách; mô hình nào phù hợp?
A. Đặt việc gửi email trong pipe khi bind body đầu vào
B. Gọi Promise.all trong controller và chờ toàn bộ email
C. Tạo một provider request scoped để giữ request mở
D. Đưa job vào queue và trả mã theo dõi tiến độ
Đáp án đúng: D

Một worker hàng đợi có thể nhận lại cùng job sau sự cố trong lúc lưu hóa đơn; cần bảo đảm gì trước khi bật retry?
A. Chỉ tăng concurrency để loại khả năng xử lý hai lần
B. Dùng id job để xử lý idempotent trước khi ghi dữ liệu
C. Cấm mọi retry để bảo đảm tuyệt đối không có job trùng
D. Chỉ dùng guard HTTP để chặn job được phát lại
Đáp án đúng: B

Ứng dụng có 1000 job xử lý ảnh, nhưng CPU đạt 100% khi đặt số worker quá cao; cần điều chỉnh gì?
A. Tăng đồng thời vô hạn để mỗi job hoàn thành nhanh hơn
B. Chuyển toàn bộ job sang request-scoped controller
C. Giới hạn concurrency và đo tốc độ xử lý queue
D. Tắt queue và xử lý ảnh bằng middleware đồng bộ
Đáp án đúng: C

Một job thất bại do API đối tác tạm ngừng vài phút nhưng retry ngay lập tức khiến đối tác quá tải; chính sách nào hợp lý?
A. Đẩy job thẳng vào controller cho đến khi đối tác phục hồi
B. Đánh dấu mọi lỗi là success để job không quay lại
C. Retry giới hạn với backoff theo lỗi tạm thời
D. Retry liên tục không giới hạn ngay trong cùng một tick
Đáp án đúng: C

Trong Nest microservices, khi service A cần gửi yêu cầu và đợi phản hồi từ service B, cặp API nào phù hợp?
A. ClientProxy.send và handler @MessagePattern
B. ClientProxy.emit và handler dùng @Get HTTP
C. ClientProxy.send và handler dùng @EventPattern
D. ClientProxy.emit và handler dùng @EventPattern
Đáp án đúng: A

Khi phát sự kiện đơn đã thanh toán mà bên phát không cần một response nghiệp vụ, cặp API nào phù hợp?
A. ClientProxy.send kết hợp handler @MessagePattern
B. ClientProxy.send kết hợp handler @Query GraphQL
C. ClientProxy.emit kết hợp handler @MessagePattern
D. ClientProxy.emit kết hợp handler @EventPattern
Đáp án đúng: D

Một ClientProxy.send() trả Observable nhưng developer không subscribe hoặc await kết quả, nên không thấy gửi lệnh; nguyên nhân nào đúng?
A. Observable từ send phát ngay khi tạo dù không có người đăng ký
B. Observable từ send là cold, cần có subscription
C. send chỉ có thể gửi khi controller gọi @Res trực tiếp
D. Nest tự hủy mọi request-response message khi có await
Đáp án đúng: B

Một consumer nhận message có khả năng trùng do broker retry, gây cộng tiền thưởng hai lần; thiết kế nào phù hợp?
A. Dùng message id và xử lý idempotent để không cộng trùng
B. Chuyển dữ liệu sang GraphQL để không có sự kiện trùng
C. Chỉ đặt TTL dài để ngăn message giống nhau vào broker
D. Tin rằng mọi transport luôn bảo đảm exactly-once tuyệt đối
Đáp án đúng: A

Một WebSocket gateway có sự kiện joinRoom và cần cập nhật nhóm người theo kết nối; decorator nào phù hợp cho handler?
A. @SubscribeMessage('joinRoom') trong @WebSocketGateway()
B. @MessagePattern('joinRoom') bên trong HTTP controller
C. @Get('joinRoom') kết hợp ClientProxy.send trong hub
D. @EventPattern('joinRoom') trong GraphQL resolver
Đáp án đúng: A

Một API nhận sự kiện qua Kafka và HTTP cùng dùng service nghiệp vụ, nhưng code trộn trực tiếp response HTTP trong consumer; hướng nào hợp lý?
A. Bỏ validation cho event vì broker đã biết schema
B. Đặt mọi xử lý event trong controller HTTP duy nhất
C. Dùng @Res() trong mọi consumer để lấy response HTTP
D. Tách logic nghiệp vụ và xử lý theo transport
Đáp án đúng: D

Unit test OrdersService có dependency PaymentClient dùng token DI, nhưng không muốn gọi dịch vụ thanh toán thật; nên làm gì?
A. Gắn @UseInterceptors lên class mock để tự thay client
B. Đổi service thành controller để unit test không cần DI
C. TestingModule dùng mock provider theo token PaymentClient
D. Khởi chạy production module và gọi API thật mỗi test
Đáp án đúng: C

Khi unit test controller NestJS, muốn kiểm logic phối hợp mà không chạy HTTP server thật; cách nào phù hợp?
A. Dùng e2e client gọi qua mạng production mỗi lần chạy test
B. Test controller với service mock và kiểm tương tác
C. Chỉ kiểm file decorator mà không chạy method controller
D. Khởi tạo toàn bộ broker và database thật cho mỗi assertion
Đáp án đúng: B

E2E test cần xác nhận route POST, validation, auth và HTTP status chạy qua pipeline thật; phương án nào phù hợp?
A. Chỉ kiểm TypeScript compiler chấp nhận DTO đầu vào
B. Chỉ mock controller decorator mà không gửi HTTP request
C. Test controller bằng service mock và kiểm các lời gọi
D. Chỉ gọi method service trực tiếp rồi so return value
Đáp án đúng: C

Một integration test muốn thay provider bên thứ ba bằng bản giả nhưng vẫn giữ module và DI Nest; API nào phù hợp?
A. Dùng @UseGuards trên file test để giả lập provider
B. Dùng @Catch để bắt provider thay thế khi module khởi tạo
C. Dùng @Body để truyền class giả vào factory của module
D. Tạo Nest app từ TestingModule và gửi request HTTP thực
Đáp án đúng: D

Một API sử dụng ValidationPipe toàn cục tại bootstrap, nhưng e2e test khởi động app riêng không đăng ký pipe đó; rủi ro nào đúng?
A. Test nhận body sai có thể khác hành vi production
B. Test luôn tự kế thừa cấu hình pipe từ main.ts khi tạo app
C. Controller bỏ qua validation nếu đã có class DTO hợp lệ
D. Mock service sẽ tự chạy ValidationPipe như production
Đáp án đúng: A

Một ứng dụng GraphQL e2e test chỉ gọi resolver method và không thử schema query, nên lỗi định nghĩa GraphQL không bị phát hiện; cần thêm gì?
A. Chỉ chạy lint để xác nhận các decorator đã tồn tại
B. Gửi GraphQL query qua endpoint để kiểm schema và result
C. Chỉ kiểm provider token mà không khởi tạo transport GraphQL
D. Chỉ thêm unit test cho constructor của resolver GraphQL
Đáp án đúng: B

Một microservice event handler có retry sau lỗi broker nhưng unit test chỉ kiểm lần gọi đầu, bỏ qua ghi trùng; trường hợp nào nên kiểm?
A. Phát lại cùng event và xác nhận side effect không nhân đôi
B. Tạo controller HTTP để kiểm serializer JSON mặc định
C. Bỏ mọi test lỗi vì broker chịu trách nhiệm retry
D. Chỉ đo thời gian tạo ModuleRef trong quá trình test
Đáp án đúng: A
