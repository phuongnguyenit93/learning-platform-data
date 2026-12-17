Trong ứng dụng .NET chỉ chạy tác vụ nền, Generic Host cung cấp nhóm chức năng nào?
A. Quản lý MVC routing, Razor views và sessions
B. Quản lý database migrations và query execution
C. Quản lý vòng đời, DI, cấu hình và logging
D. Quản lý browser rendering, DOM và event loop
Đáp án đúng: C

Khi xây dựng dịch vụ bằng Host.CreateApplicationBuilder(args), nên đăng ký các dependency ở bước nào?
A. Đăng ký lại trong mỗi vòng lặp ExecuteAsync
B. Đăng ký sau khi app đã gọi host.RunAsync
C. Đăng ký tại builder.Services trước Build
D. Đăng ký khi Host đã nhận tín hiệu dừng
Đáp án đúng: C

Vai trò chính của IHostedService.StartAsync khi Host khởi chạy là gì?
A. Tự tạo một thread độc lập cho mọi worker
B. Chạy mọi tác vụ định kỳ cho tới khi Host dừng
C. Tự gọi Dispose trên toàn bộ dependency
D. Khởi động rồi trả Task cho Host theo dõi
Đáp án đúng: D

Trong BackgroundService, phương thức nào chứa công việc nền kéo dài của worker?
A. ExecuteAsync nhận CancellationToken của Host
B. ConfigureServices nhận CancellationToken của Host
C. DisposeAsync nhận mọi request xử lý nền
D. OnConfiguring nhận tham số định kỳ của Host
Đáp án đúng: A

Một worker tải danh sách khổng lồ trong StartAsync khiến dịch vụ khởi động chậm; cách cải thiện nào đúng?
A. Chạy đồng bộ tất cả job trước khi Host khởi động
B. Tăng thời gian chờ startup thay cho tách tác vụ
C. Giữ startup ngắn, chuyển xử lý dài sang nền
D. Tạo vòng lặp vô hạn trước khi trả về StartAsync
Đáp án đúng: C

Mặc định khi gọi AddHostedService<SyncWorker>(), vòng đời của hosted worker được đăng ký là gì?
A. Hosted service được tạo mới cho mỗi HTTP request
B. Hosted service có vòng đời singleton
C. Hosted service được tạo lại mỗi lần mở DI scope
D. Hosted service được tạo lại sau mỗi lần ghi log
Đáp án đúng: B

Một BackgroundService cần dùng DbContext được đăng ký scoped; cách lấy dependency nào phù hợp?
A. Tiêm thẳng DbContext scoped vào constructor singleton
B. Lưu DbContext trong một biến static dùng chung
C. Lấy DbContext qua root provider rồi giữ suốt tiến trình
D. Tạo DI scope qua IServiceScopeFactory cho từng lượt
Đáp án đúng: D

Sau khi xử lý xong một lô với scoped service, làm gì để trả lại tài nguyên đúng vòng đời?
A. Dispose scope sau mỗi lô hoàn tất
B. Giữ scope sống đến khi cả tiến trình thoát
C. Chỉ dispose DbContext và bỏ qua scoped khác
D. Tạo scope mới nhưng tái sử dụng scope cũ
Đáp án đúng: A

Singleton worker bị nhiều job chạy đồng thời ghi vào cùng một List<T>; rủi ro cần xử lý là gì?
A. Thread-local state tự động biến thành singleton
B. Scoped instance tự bảo vệ toàn bộ thao tác
C. Race condition khi truy cập bộ nhớ chung
D. Host tự serialize mọi lời gọi tới singleton
Đáp án đúng: C

Worker nhận cấu hình strongly typed qua constructor và không cần giá trị tự thay đổi; chọn gì?
A. Dùng ILogger<T> để lấy object cấu hình
B. Dùng IServiceScopeFactory để thay object options
C. Dùng IOptions<T> để đọc options đã bind
D. Dùng CancellationToken để nhận giá trị cấu hình
Đáp án đúng: C

Vì sao không nên inject IOptionsSnapshot<T> trực tiếp vào BackgroundService singleton?
A. IOptionsSnapshot<T> có vòng đời scoped
B. IOptionsSnapshot<T> có vòng đời singleton
C. IOptionsSnapshot<T> là dịch vụ transient mặc định
D. IOptionsSnapshot<T> chỉ trả về chuỗi JSON thô
Đáp án đúng: A

Worker muốn xem cấu hình mới khi nguồn hỗ trợ reload, không cần tạo scope; công cụ nào phù hợp?
A. Dùng IOptionsMonitor<T>.CurrentValue
B. Dùng IOptionsSnapshot<T> giữ một scope toàn đời
C. Dùng IOptions<T>.Value rồi tự thay đổi object
D. Dùng IConfigurationRoot.Reload() ở mỗi job
Đáp án đúng: A

Một cấu hình MaxParallelJobs phải lớn hơn 0 trước khi worker bắt đầu; cách nào kiểm tra sớm?
A. Đợi job đầu tiên mới kiểm tra qua log
B. Gắn chú thích trong JSON rồi bỏ qua giá trị
C. Validate options và gọi ValidateOnStart
D. Đặt mặc định 0 và tăng khi có request
Đáp án đúng: C

Trong cấu hình .NET từ environment, khóa lồng nhau Worker:Queue:Capacity được biểu diễn an toàn bằng gì?
A. Dùng biến môi trường Worker.Queue.Capacity
B. Dùng biến môi trường Worker/Queue/Capacity
C. Dùng biến môi trường Worker-Queue-Capacity
D. Dùng biến môi trường Worker__Queue__Capacity
Đáp án đúng: D

Với cấu hình mặc định của Generic Host, nguồn nào thường ghi đè appsettings.json khi cùng khóa?
A. Giá trị JSON luôn ghi đè mọi biến môi trường
B. Biến môi trường ghi đè JSON mặc định
C. Giá trị logging scope ghi đè configuration
D. Giá trị DI lifetime tự quyết định thứ tự nguồn
Đáp án đúng: B

Khi ghi log cho job có JobId, cách viết nào giữ trường dữ liệu có cấu trúc?
A. LogInformation("Job " + jobId + " done")
B. LogInformation("Job {JobId} done", jobId)
C. LogInformation($"Job {jobId} done")
D. LogInformation(jobId.ToString() + " done")
Đáp án đúng: B

Khi một job thất bại với Exception, cách log nào giữ stack trace để chẩn đoán?
A. Gọi LogError kèm đối tượng Exception
B. Chỉ ghi ex.Message mà không lưu Exception
C. Ghi ex.ToString() vào log dưới mức Trace
D. Chỉ ghi tên loại lỗi rồi cho rằng đã đủ
Đáp án đúng: A

Nhiều dòng log cần cùng CorrelationId trong một lần xử lý; cơ chế ILogger nào phù hợp?
A. Dùng BeginScope kèm CorrelationId cho lượt job
B. Dùng BeginScope mới với id khác cho mỗi log
C. Đặt CorrelationId vào EventId của Host
D. Đổi tên ILogger category theo mỗi request
Đáp án đúng: A

Dịch vụ gặp cảnh báo đáng chú ý nhưng vẫn hoạt động; mức log nào phù hợp nhất?
A. Critical cho mọi hành vi retry thông thường
B. Debug cho sự cố ảnh hưởng SLA sản xuất
C. Trace cho mọi lỗi xác thực cần điều tra
D. Warning cho sự cố có thể phục hồi
Đáp án đúng: D

Worker gọi API có access token; chính sách logging nào giảm nguy cơ lộ thông tin?
A. Ghi toàn bộ Authorization header để hỗ trợ debug
B. Ẩn token và dữ liệu nhạy cảm trước khi ghi
C. Ghi connection string và mật khẩu trong exception
D. Ghi body nguyên bản của mọi request có thông tin
Đáp án đúng: B

Worker cần chạy định kỳ mỗi 30 giây với hỗ trợ hủy; API nào phù hợp?
A. PeriodicTimer.WaitForNextTickAsync(token)
B. Thread.Sleep trong ExecuteAsync với vô hạn
C. Timer callback không quản lý hủy hay ngoại lệ
D. Task.Run khởi tạo thêm worker ở mỗi tick
Đáp án đúng: A

Vòng lặp dùng Task.Delay giữa các job; cách nào giúp Host dừng nhanh?
A. Truyền stoppingToken cho Task.Delay
B. Chỉ truyền CancellationToken.None cho Delay
C. Dùng Task.Wait không thời hạn trong vòng lặp
D. Bỏ kiểm tra token ở mọi nhánh xử lý
Đáp án đúng: A

Nguồn sự kiện đẩy nhanh hơn khả năng xử lý và RAM có giới hạn; cấu trúc nào kiểm soát tồn đọng?
A. Dùng ConcurrentQueue vô hạn không cần giới hạn
B. Dùng bounded Channel<T> có capacity cố định
C. Dùng Task.Run cho từng sự kiện mới đến
D. Dùng List<T> tăng mãi trong worker singleton
Đáp án đúng: B

Với bounded Channel ở FullMode.Wait, khi hàng đợi đầy thì producer sẽ gặp hành vi nào?
A. Tự loại bản ghi cũ ở đầu hàng đợi
B. Tự loại bản ghi mới mà không báo producer
C. Tự nhân đôi số consumer cho mỗi lần đầy
D. Chờ còn chỗ trước khi ghi tiếp vào channel
Đáp án đúng: D

Worker chỉ được xử lý tối đa bốn lô song song; kỹ thuật nào đặt giới hạn trực tiếp?
A. Dùng Task.WhenAll trên mọi lô trong hàng đợi
B. Dùng SemaphoreSlim với bốn permit
C. Dùng lock quanh lời gọi API bất đồng bộ
D. Dùng Thread.Sleep ở đầu từng tác vụ
Đáp án đúng: B

Khi dùng SemaphoreSlim.WaitAsync() trước công việc có thể ném lỗi, cần đặt Release ở đâu?
A. Đặt Release chỉ trong nhánh xử lý thành công
B. Gọi Release trong finally sau WaitAsync
C. Đặt Release trước WaitAsync để tránh đợi
D. Đặt Release ngay khi nhận được job mới
Đáp án đúng: B

Gọi Task.WhenAll trên 20.000 job I/O cùng lúc gây áp lực tài nguyên; thay đổi nào đúng?
A. Tăng số thread pool cố định lên 20.000
B. Tạo một Host riêng cho từng request API
C. Giới hạn số job đang chạy, xử lý theo lô
D. Bỏ await ở mọi lời gọi I/O trong job
Đáp án đúng: C

Một worker dùng hàng đợi có giới hạn; producer cần phản ứng thế nào khi consumer xử lý chậm?
A. Bỏ hết trạng thái nhận việc để tránh chờ
B. Giữ mọi job trong List static không giới hạn
C. Áp dụng backpressure thay vì tạo vô hạn task
D. Tăng số worker mà không kiểm tra giới hạn
Đáp án đúng: C

Worker gọi HTTP endpoint có API async; cách nào dùng thread hiệu quả khi đợi mạng?
A. Gọi .Result để chặn thread cho tới khi xong
B. Bọc lời gọi đồng bộ trong Task.Run mọi lần
C. Gọi Thread.Sleep để nhường CPU khi đang chờ
D. Await phương thức I/O bất đồng bộ
Đáp án đúng: D

Một API trả 503 tạm thời; chiến lược retry nào tránh gây quá tải đồng loạt?
A. Retry có giới hạn với exponential backoff và jitter
B. Retry không giới hạn và không có độ trễ
C. Gửi đồng thời mười bản sao cho mỗi lỗi 503
D. Bỏ qua mọi lỗi và đánh dấu job thành công
Đáp án đúng: A

Job đã lưu thành công nhưng ACK bị mất khiến thông điệp được gửi lại; cơ chế nào tránh xử lý đôi?
A. Tăng số lần retry để chắc chắn đã hoàn tất
B. Dùng idempotency key và ghi nhận đã xử lý
C. Xóa toàn bộ hàng đợi khi gặp timeout đầu tiên
D. Tin rằng mọi thông điệp chỉ được nhận một lần
Đáp án đúng: B

Một thông điệp lỗi dữ liệu bị thử lại nhiều lần nhưng không thể thành công; xử lý nào hợp lý?
A. Lặp vô hạn và chặn mọi thông điệp phía sau
B. Chuyển vào dead-letter sau ngưỡng thử lại
C. Xóa mọi log của thông điệp gây lỗi
D. Cho rằng thông điệp thành công khi hết thời gian
Đáp án đúng: B

Worker lấy lô job, hoàn tất ba trong năm rồi bị dừng; chính sách checkpoint nào giảm mất việc?
A. ACK toàn bộ lô ngay khi vừa nhận
B. Đánh dấu thành công cả lô trước khi xử lý
C. Chỉ ACK những job đã hoàn tất bền vững
D. Bỏ trạng thái checkpoint giữa các lần chạy
Đáp án đúng: C

Worker xử lý nghiệp vụ thiết yếu gặp exception chưa bắt; hành vi Host nào giúp dừng để được giám sát?
A. Cấu hình BackgroundServiceExceptionBehavior.StopHost
B. Cấu hình BackgroundServiceExceptionBehavior.Ignore
C. Bắt mọi exception rồi bỏ qua, không ghi log
D. Lặp ExecuteAsync trống để giữ process chạy
Đáp án đúng: A

Khi dừng Host, tùy chọn nào quy định thời hạn chờ graceful shutdown của hosted services?
A. Cấu hình LoggerFilterOptions.MinLevel
B. Cấu hình JsonSerializerOptions.MaxDepth
C. Cấu hình HttpClient.Timeout cho mọi service
D. Cấu hình HostOptions.ShutdownTimeout
Đáp án đúng: D

Cần phát tín hiệu bắt đầu thoát ứng dụng để ngừng nhận job mới; dùng gì từ Generic Host?
A. IHostApplicationLifetime.ApplicationStarted
B. IHostApplicationLifetime.ApplicationStopped
C. IConfiguration.GetReloadToken mặc định
D. IHostApplicationLifetime.ApplicationStopping
Đáp án đúng: D

Khi StopAsync được gọi và vẫn còn job đang chạy, cách xử lý nào đúng với graceful shutdown?
A. Nhận thêm job cho tới khi process bị kill
B. Ngừng nhận mới, hủy có kiểm soát và chờ job
C. Không await job và ghi tất cả là thành công
D. Gọi Environment.Exit ngay lúc nhận tín hiệu
Đáp án đúng: B

Để báo readiness, worker phải kết nối được đến hệ thống hàng đợi; điều kiện nào tốt hơn chỉ kiểm tra process sống?
A. Chỉ kiểm tra file executable còn tồn tại
B. Chỉ kiểm tra logger đã được khởi tạo
C. Kiểm tra kết nối và khả năng nhận công việc
D. Chỉ kiểm tra đã qua mười giây từ lúc chạy
Đáp án đúng: C

Kiểm thử BackgroundService cần xác nhận xử lý dừng khi token bị hủy; thiết kế nào dễ thử nhất?
A. Gọi mạng production trong từng unit test
B. Dùng Thread.Sleep dài và không hủy được
C. Tạo Host vô hạn và bỏ qua kết quả của task
D. Tiêm fake dependency và kiểm soát cancellation
Đáp án đúng: D

Triển khai hai replica worker cùng quét một bảng job đến hạn; cách nào tránh cả hai cùng xử lý một job?
A. Dùng lock cục bộ trong mỗi replica độc lập
B. Dùng biến static cho mỗi tiến trình worker
C. Dùng cùng một logger category cho cả hai
D. Dùng cơ chế claim job nguyên tử ở kho chung
Đáp án đúng: D
