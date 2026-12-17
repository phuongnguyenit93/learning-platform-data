Trong ứng dụng ASP.NET Core, vai trò chính của Kestrel là gì?
A. Thay router hệ điều hành để phân phối mọi gói tin mạng.
B. Nhận kết nối HTTP và đưa request vào pipeline của ứng dụng.
C. Ánh xạ entity thành bảng và quản lý kết nối tới cơ sở dữ liệu.
D. Đọc view Razor thành HTML và lưu kết quả vào bộ nhớ đệm.
Đáp án đúng: B

Khi gọi WebApplication.CreateBuilder(args), điều gì được thiết lập trước khi Build?
A. Một builder chuẩn bị cấu hình, logging và nơi đăng ký dịch vụ.
B. Một controller được tạo cho mỗi route mà chưa đăng ký dịch vụ.
C. Một tập endpoint đã chạy mà không cần tạo WebApplication.
D. Một máy chủ đã nghe cổng và hoàn tất toàn bộ HTTP request.
Đáp án đúng: A

Trong mô hình hosting tối giản, app.Run() thực hiện nhiệm vụ gì?
A. Kết thúc tất cả middleware ngay sau khi gọi ở startup.
B. Tạo controller mới cho mọi endpoint trước khi dịch vụ hoạt động.
C. Khởi chạy ứng dụng và chờ xử lý request tới khi dừng host.
D. Biên dịch từng view trong một request rồi trả HTTP response.
Đáp án đúng: C

Vì sao thứ tự middleware quan trọng trong ASP.NET Core?
A. Mỗi thành phần có thể xử lý request trước và response sau next.
B. Kestrel tự sắp xếp lại middleware theo loại dịch vụ đăng ký.
C. Thứ tự chỉ tác động log startup, không ảnh hưởng HTTP request.
D. Middleware nào cũng chạy song song trước khi chọn endpoint.
Đáp án đúng: A

Một middleware không gọi next delegate trong nhánh xử lý sẽ gây gì?
A. Framework chuyển request sang controller khác cùng route tự động.
B. Framework bắt buộc trả lỗi 500 cho mọi request trong nhánh.
C. Các middleware sau vẫn được gọi sau khi Kestrel gửi response.
D. Pipeline bị kết thúc tại đó nếu middleware tự trả response.
Đáp án đúng: D

Trong một request, HttpContext chứa loại thông tin nào?
A. Dữ liệu cấu hình chỉ dành cho những request đã hoàn thành.
B. Danh sách mọi phiên HTTP từ lúc tiến trình được khởi chạy.
C. Request, response, danh tính và dịch vụ thuộc request hiện tại.
D. Trạng thái dùng chung của tất cả ứng dụng trên cùng server.
Đáp án đúng: C

Để dừng công việc kéo dài khi client hủy request, nên dùng gì?
A. CancellationToken từ HttpContext.RequestAborted.
B. Task.Delay cố định bằng timeout mặc định của máy chủ.
C. Một biến static ghi trạng thái đóng mọi kết nối trên server.
D. CancellationToken chỉ được cấp ở lúc ứng dụng startup.
Đáp án đúng: A

Khi Response.HasStarted đã là true, thao tác nào cần thận trọng?
A. Truy cập RequestServices vì DI scope đã kết thúc tức thì.
B. Ghi tiếp response body vì luồng HTTP chưa được tạo.
C. Đọc lại route values vì router luôn xóa chúng sau khi ghi.
D. Đổi status code hoặc headers vì chúng có thể đã được gửi.
Đáp án đúng: D

Một middleware đọc hết Request.Body rồi gọi next nhưng không reset stream; rủi ro gì?
A. Kestrel tự sinh một body mới giống byte gốc sau khi gọi next.
B. Router thay body rỗng bằng query string theo route hiện tại.
C. Bộ xử lý phía sau không đọc lại được body như kỳ vọng.
D. Request tự chuyển sang phương thức GET sau khi đọc hết body.
Đáp án đúng: C

Khi trả JSON từ một endpoint, Content-Type phù hợp dùng để làm gì?
A. Chọn lifetime của service xử lý yêu cầu ở phía máy chủ.
B. Xác định tài khoản người dùng nào được phép xem nội dung.
C. Quy định TLS cipher dùng trong kết nối HTTP của request.
D. Cho client biết định dạng biểu diễn phần nội dung response.
Đáp án đúng: D

Khi cần đổi địa chỉ hoặc cổng nghe của Kestrel giữa môi trường, nên xem cấu hình nào?
A. Đường dẫn file appsettings chỉ lưu cho riêng một request.
B. Tên controller và chuỗi route đặt trong từng action của MVC.
C. Cấu hình endpoint hoặc URL lắng nghe của host và Kestrel.
D. Tên biến cục bộ tạo HttpClient trong controller phục vụ API.
Đáp án đúng: C

Một client gửi hàng trăm HTTP request trên một kết nối còn mở; phạm vi xử lý nào thường được tạo riêng?
A. Một tiến trình Kestrel mới cho mỗi endpoint được yêu cầu.
B. Một application host mới cho mỗi lượt đọc gói trên socket.
C. HttpContext và DI request scope cho từng HTTP request.
D. Một singleton mới cho mỗi request trên cùng kết nối TCP.
Đáp án đúng: C

Vì sao middleware không nên giữ HttpContext trong static field để xử lý sau?
A. HttpContext chỉ được tạo một lần và chia sẻ mọi kết nối HTTP.
B. Kestrel sẽ giữ context sống tới khi tất cả static field bị xóa.
C. Static field tự chuyển dữ liệu sang request kế tiếp đúng thứ tự.
D. HttpContext thuộc một request và không an toàn để dùng lâu dài.
Đáp án đúng: D

Khi endpoint bắt đầu ghi dữ liệu lớn, kỹ thuật nào có thể giảm bộ nhớ đệm toàn bộ response?
A. Đọc mọi bản ghi vào một danh sách rồi serialize cuối request.
B. Ghi theo dòng vào response stream với quản lý hủy phù hợp.
C. Lưu response vào biến static để gửi lại trong request khác.
D. Ghép tất cả dữ liệu thành một chuỗi lớn trước khi trả kết quả.
Đáp án đúng: B

Một ứng dụng muốn đọc cấu hình từ appsettings và biến môi trường; cơ chế nào phù hợp?
A. Dùng ModelState của controller để hợp nhất các nguồn.
B. Ghi cấu hình vào middleware response trước khi app.Build().
C. Dùng IConfiguration với hệ thống configuration providers.
D. Dùng HttpContext.Items làm kho cấu hình cho toàn ứng dụng.
Đáp án đúng: C

Khi một khóa có cả trong JSON và biến môi trường theo cấu hình mặc định, nguồn nào thường được ưu tiên?
A. Biến môi trường do provider này được thêm sau tệp JSON.
B. Tệp JSON vì appsettings luôn bất biến ở mọi môi trường.
C. Nguồn có chuỗi giá trị dài nhất được chọn làm giá trị chuẩn.
D. Provider đầu tiên trong danh sách luôn thắng các giá trị trùng.
Đáp án đúng: A

Một ứng dụng có appsettings.Production.json, muốn áp dụng khi chạy Production cần gì?
A. Đăng ký mọi scoped service thành singleton trước lúc build.
B. Thiết lập tên environment phù hợp để nạp cấu hình theo môi trường.
C. Đổi tên assembly thành Production để Kestrel nhận cấu hình.
D. Đặt tên route có tiền tố Production cho mọi HTTP endpoint.
Đáp án đúng: B

Trong phát triển cục bộ, nơi phù hợp lưu bí mật thay vì commit appsettings là gì?
A. Một query string gắn vào URL public của trang chủ.
B. Một hằng số trong template Razor được biên dịch cùng app.
C. Secret Manager hoặc cơ chế secrets ngoài mã nguồn.
D. Một trường static trong controller rồi đẩy vào Git chung.
Đáp án đúng: C

Một singleton cần đọc giá trị cấu hình có thể cập nhật khi app chạy; nên cân nhắc gì?
A. IOptionsMonitor để nhận giá trị mới và theo dõi thay đổi.
B. HttpContext.Items vì đó là nơi lưu cấu hình toàn tiến trình.
C. IOptions vì giá trị của nó luôn đọc file mới mỗi lần dùng.
D. IOptionsSnapshot vì nó chỉ có lifetime singleton mặc định.
Đáp án đúng: A

Vì sao không nên inject IOptionsSnapshot vào singleton mặc định?
A. IOptionsSnapshot luôn dùng kết quả JSON không được hỗ trợ.
B. IOptionsSnapshot bắt buộc mở kết nối database mỗi lần đọc.
C. IOptionsSnapshot chỉ hoạt động nếu không đăng ký IConfiguration.
D. IOptionsSnapshot là scoped, có thể tạo dependency sai lifetime.
Đáp án đúng: D

Khi muốn phát hiện tùy chọn cấu hình sai ngay lúc khởi động, giải pháp nào hợp lý?
A. Chỉ kiểm tra lỗi khi request đầu tiên gọi tới endpoint có vấn đề.
B. Đăng ký validation cho options và yêu cầu validate on start.
C. Đổi toàn bộ options thành hằng số trong từng controller.
D. Dùng response caching để bỏ qua cấu hình không hợp lệ.
Đáp án đúng: B

Khi dùng AddSingleton cho một service lưu bộ đếm mutable, nhóm cần chú ý gì?
A. Service luôn chạy trên một thread riêng nên không có race.
B. Service được chia sẻ, cần xử lý truy cập đồng thời an toàn.
C. Service có một instance cho mỗi action nên dữ liệu không giao nhau.
D. Service được tạo lại riêng trong mỗi request nên không cần khóa.
Đáp án đúng: B

Khi dùng AddScoped trong ứng dụng HTTP, lifetime thông thường là gì?
A. Một instance mới cho từng socket mạng thay vì từng request.
B. Một instance trong cả tiến trình từ startup tới shutdown.
C. Một instance trong mỗi phạm vi request khi được resolve.
D. Một instance mới sau từng lần đọc thuộc tính của service.
Đáp án đúng: C

Khi dùng AddTransient, điều gì xảy ra khi container được yêu cầu resolve nhiều lần?
A. Container thường tạo instance mới cho mỗi lần resolve.
B. Container chỉ tạo instance khi controller trả status 200.
C. Container tạo instance mới khi browser đổi URL gốc.
D. Container dùng đúng một instance từ lúc host được tạo.
Đáp án đúng: A

Một singleton phụ thuộc trực tiếp vào DbContext scoped có nguy cơ nào?
A. Làm database tự chuyển toàn bộ truy vấn sang transaction.
B. Giữ service phạm vi request ngoài vòng đời dự kiến.
C. Tạo ra một DbContext mới ở mỗi lần gọi phương thức.
D. Không ảnh hưởng vì DI luôn biến scoped thành singleton hợp lệ.
Đáp án đúng: B

BackgroundService muốn sử dụng DbContext scoped theo từng đợt xử lý; nên làm gì?
A. Inject DbContext scoped vào constructor singleton và giữ mãi.
B. Lấy DbContext từ HttpContext của request mới nhất để tái dùng.
C. Tạo scope bằng IServiceScopeFactory rồi resolve trong scope đó.
D. Đăng ký mọi DbContext thành singleton để tránh tạo lại.
Đáp án đúng: C

Một scoped service được Dispose sau request; điều gì cần tránh?
A. Truyền nó qua dependency injection trong thời gian request.
B. Để DI container thu hồi nó theo lifetime được đăng ký.
C. Dùng nó để xử lý và lưu kết quả khi request còn hoạt động.
D. Giữ tham chiếu và sử dụng nó trong task nền sau khi scope hết.
Đáp án đúng: D

Một endpoint cần hai lần resolve cùng một scoped service trong request; kết quả thường là gì?
A. Framework tạo một singleton chung cho mọi người dùng.
B. Cả hai lần nhận cùng instance thuộc request scope đó.
C. Mỗi lần luôn tạo một instance độc lập như AddTransient.
D. Instance chỉ được giữ trong middleware đầu tiên của request.
Đáp án đúng: B

Trong một ứng dụng nhiều tenant, lưu tenant hiện tại trong singleton mutable gây rủi ro nào?
A. Mỗi tenant sẽ luôn có singleton riêng dù không có cấu hình.
B. Router tự thay tenant bằng tên controller nếu biến bị thiếu.
C. Giá trị tenant có thể rò hoặc ghi đè giữa request đồng thời.
D. ASP.NET Core tự hủy singleton sau khi mỗi request kết thúc.
Đáp án đúng: C

Một middleware cần lấy scoped service của request hiện tại, lựa chọn nào phù hợp?
A. Resolve trong constructor middleware chuẩn rồi dùng cho mọi request.
B. Tạo service static dùng chung mà bỏ qua đăng ký DI scoped.
C. Đọc service từ biến môi trường rồi ép kiểu runtime.
D. Resolve qua request scope hoặc parameter của InvokeAsync.
Đáp án đúng: D

Nếu middleware cần bắt exception từ các thành phần phía sau, nên đặt nó ở đâu?
A. Sau mọi endpoint đã kết thúc pipeline và gửi đủ response.
B. Trong ConfigureServices trước khi cấu hình request delegate.
C. Sớm trong pipeline và bao ngoài lời gọi next delegate.
D. Chỉ trong controller để bắt mọi lỗi từ Kestrel và routing.
Đáp án đúng: C

Vai trò của app.UseRouting() trong pipeline endpoint routing là gì?
A. Tạo service scoped cho mọi kết nối TCP ở Kestrel.
B. Chuyển mọi URL thành static file trước khi vào pipeline.
C. Thực thi controller ngay khi startup trước middleware bảo mật.
D. Đối chiếu request với endpoint để middleware sau xem metadata.
Đáp án đúng: D

Vì sao thường đặt UseAuthentication trước UseAuthorization?
A. Phân quyền tạo cookie trước rồi xác thực mới đọc route.
B. Xác thực dựng danh tính trước khi kiểm tra quyền truy cập.
C. Phân quyền cần chạy trước khi hệ thống chọn endpoint.
D. Xác thực và phân quyền không có thứ tự quan trọng với nhau.
Đáp án đúng: B

Trong pipeline có endpoint routing, UseAuthorization thường cần đứng ở đâu?
A. Bên trong middleware nén response sau khi bắt đầu gửi body.
B. Sau routing và trước bước thực thi endpoint được bảo vệ.
C. Trước toàn bộ xử lý routing để bỏ qua metadata endpoint.
D. Sau khi endpoint đã trả xong status và headers cho client.
Đáp án đúng: B

Một middleware dùng app.Run để xử lý mọi request tại vị trí đăng ký; hệ quả gì?
A. Kestrel tự chuyển request sang endpoint mặc định đã map.
B. Các middleware sau chạy song song với terminal delegate.
C. Các middleware phía sau không còn cơ hội xử lý request đó.
D. App.Run chỉ đăng ký metadata mà không thực thi HTTP.
Đáp án đúng: C

Khi muốn nhánh middleware chỉ chạy nếu path phù hợp, có thể sử dụng gì?
A. UseResponseCaching trước khi cấu hình mọi route handler.
B. AddSingleton kết hợp service provider theo tên route.
C. Đặt toàn bộ điều kiện trong appsettings thay cho pipeline.
D. Map hoặc MapWhen với điều kiện đường dẫn phù hợp.
Đáp án đúng: D

Một middleware được chạy trên nhánh UseWhen sau đó cần trở về pipeline chung; điều gì khác MapWhen?
A. MapWhen luôn quay lại pipeline chung sau delegate terminal.
B. UseWhen chỉ chạy tại startup nên không tác động request.
C. UseWhen có thể nối lại pipeline chung nếu nhánh gọi next.
D. MapWhen bắt buộc tạo một host riêng cho mỗi nhánh.
Đáp án đúng: C

Tại sao UseStaticFiles thường không yêu cầu gọi controller cho ảnh CSS đã tồn tại?
A. Controller MVC được tạo tự động cho mỗi file trong thư mục.
B. UseStaticFiles chỉ hoạt động sau khi controller sinh HTML.
C. Kestrel tự truy vấn controller để render mọi asset tĩnh.
D. Static file middleware có thể trả file và kết thúc pipeline.
Đáp án đúng: D

Vì sao cần kiểm soát thứ tự của UseCors trong endpoint routing?
A. CORS chỉ có hiệu lực khi không sử dụng ASP.NET Core routing.
B. CORS nên chạy sau routing và trước authorization/endpoints.
C. CORS luôn chạy sau khi response đã được gửi hết về client.
D. CORS bắt buộc đặt trong constructor của service singleton.
Đáp án đúng: B

Một ứng dụng bị redirect HTTPS lặp khi đặt sau reverse proxy; cần kiểm tra điều gì?
A. Số lượng scoped service được đăng ký trước lần build đầu.
B. Tần suất middleware logging ghi thông tin từ body request.
C. Tên action MVC có trùng tên method trong service hay không.
D. Forwarded scheme đáng tin cậy và cấu hình HTTPS redirection.
Đáp án đúng: D

Khi production bật UseHsts, HSTS tác động chủ yếu như thế nào?
A. Mã hóa toàn bộ dữ liệu đã lưu trong database của ứng dụng.
B. Chọn certificate cho outbound HttpClient dùng ở service.
C. Hướng browser ưu tiên HTTPS cho domain trong thời gian quy định.
D. Chặn tất cả HTTP request ngay tại bộ định tuyến Kestrel.
Đáp án đúng: C

Khi reverse proxy gửi X-Forwarded-For và X-Forwarded-Proto, cần cấu hình gì?
A. Forwarded Headers Middleware cùng danh sách proxy hoặc mạng tin cậy.
B. Bật UseStaticFiles để Kestrel tự kiểm tra toàn bộ proxy.
C. Lấy mọi forwarded header làm nguồn chính mà không kiểm tra.
D. Ghi đè HttpContext.User bằng giá trị header do client tự gửi.
Đáp án đúng: A

Khi frontend khác origin gọi API và browser báo CORS error, nguyên nhân thuộc cơ chế nào?
A. Cơ chế validate chứng chỉ TLS giữa máy chủ và cơ sở dữ liệu.
B. Quy tắc ánh xạ các URL vào controller của endpoint routing.
C. Chính sách cho phép đọc response qua trình duyệt theo origin.
D. Quy tắc phân bổ scoped service giữa những request đồng thời.
Đáp án đúng: C

Vì sao cấu hình CORS không thay thế authorization của API?
A. CORS làm mọi client ngoài trình duyệt không thể gửi request.
B. CORS tự mã hóa dữ liệu response dù đường truyền HTTP.
C. CORS luôn kiểm tra token đăng nhập và cấp role theo endpoint.
D. CORS là kiểm soát trình duyệt, không xác thực quyền trên server.
Đáp án đúng: D

Khi một request gửi không có token nhưng endpoint yêu cầu authorization, bước nào cung cấp danh tính?
A. Authentication handler thử xây ClaimsPrincipal cho request.
B. JSON formatter cấp principal sau khi deserialize request.
C. Route constraint gắn role từ URL path thành danh tính.
D. CORS middleware tạo identity dựa vào Origin của browser.
Đáp án đúng: A

Một route chỉ cho phép role quản trị, cách biểu đạt phù hợp ở endpoint là gì?
A. Đặt controller trong thư mục có tên Admin để chặn truy cập.
B. Trả HTTP 200 cùng payload rỗng khi người dùng không có role.
C. Gắn authorization policy hoặc RequireAuthorization cho endpoint.
D. Đọc tên file appsettings làm danh sách role của request.
Đáp án đúng: C

Khi API dùng cookie xác thực và chấp nhận thay đổi trạng thái, rủi ro nào cần đánh giá thêm?
A. Race condition vì Kestrel chỉ có một connection cho mọi client.
B. CSRF do browser tự gửi cookie trong request không mong muốn.
C. Injection do query string bắt buộc được map thành file tĩnh.
D. Mất TLS vì cookie không bao giờ hoạt động qua kết nối HTTPS.
Đáp án đúng: B

Một ứng dụng công khai route health nhưng các route quản trị cần token, nên làm gì?
A. Áp chính sách authorization theo endpoint và yêu cầu thực tế.
B. Gắn cùng một quyền quản trị vào mọi endpoint kể cả health.
C. Chỉ tin vào việc route quản trị có path khó đoán đối với khách.
D. Bỏ authentication middleware khỏi toàn ứng dụng có route health.
Đáp án đúng: A

Một endpoint POST nhận id từ route và filter từ query; cách binding nào đúng?
A. Lấy query parameter từ scoped DI container thay cho URL.
B. Lấy route value và query parameter từ nguồn tương ứng.
C. Đọc route parameter từ response headers sau xử lý.
D. Chỉ đọc tất cả trường từ body JSON bất kể HTTP method.
Đáp án đúng: B

Khi route /products/{id:int} nhận /products/abc, kết quả routing mong đợi gì?
A. Kestrel mở route mới để chuyển abc thành số hợp lệ.
B. Route không khớp vì giá trị id không thỏa ràng buộc int.
C. Route vẫn khớp rồi bỏ qua mọi giá trị được gửi từ URL.
D. Framework tự ép chuỗi abc thành số nguyên mặc định bằng 0.
Đáp án đúng: B

Một ứng dụng có hai endpoint cùng method và pattern với độ ưu tiên tương đương; nguy cơ gì?
A. Bộ DI tự chọn endpoint được đăng ký service sớm nhất.
B. Router tự trả response từ endpoint có handler ngắn hơn.
C. Cả hai endpoint đều được thực thi để hợp nhất HTTP body.
D. Lựa chọn endpoint có thể mơ hồ và gây lỗi khi thực thi.
Đáp án đúng: D

Khi Minimal API handler cần một scoped service và id route, bạn tổ chức parameter thế nào?
A. Bind id từ route và resolve service qua hệ thống DI.
B. Khởi tạo service scoped bằng new ở mỗi callback không xét DI.
C. Đăng ký service như route parameter trong URL để được bind.
D. Chỉ nhận object form rồi truy vấn service trong request body.
Đáp án đúng: A

Một nhóm endpoint Minimal API có chung prefix và quyền truy cập, API nào hữu ích?
A. AddHttpClient để tự gắn authorization cho từng endpoint.
B. MapStaticAssets để sinh controller cho tất cả các route.
C. UseExceptionHandler để cấp cùng một prefix cho controller.
D. MapGroup để gắn prefix và metadata chung cho nhóm.
Đáp án đúng: D

Khi nhiều endpoint cần kiểm tra input theo cùng quy tắc trước handler, nên cân nhắc gì?
A. Một BackgroundService tự đọc dữ liệu trước mọi HTTP request.
B. Thay request path thành URL mới trong appsettings mỗi lần.
C. Một singleton mutable chứa dữ liệu input của request cuối.
D. Endpoint filter hoặc thành phần validation được dùng chung.
Đáp án đúng: D

Với controller có ApiController attribute, input sai validation thường được xử lý thế nào?
A. Có thể tự trả HTTP 400 kèm chi tiết lỗi model state.
B. Tự chuyển request sai thành HTTP 200 với model rỗng.
C. Tự bỏ toàn bộ validation đã khai báo trong DTO.
D. Tự retry request đến khi model state trở thành hợp lệ.
Đáp án đúng: A

Trong một API trả dữ liệu không tìm thấy, status code nào diễn đạt phù hợp?
A. 409 khi người dùng truy cập resource lần đầu.
B. 503 khi trình duyệt không gửi Accept header.
C. 401 khi máy chủ không có bất kỳ route nào được chạy.
D. 404 khi tài nguyên được yêu cầu không tồn tại.
Đáp án đúng: D

Một endpoint tạo resource thành công và có URL mới, dạng response nào hợp lý?
A. 500 Internal Server Error sau khi lưu resource thành công.
B. 304 Not Modified cho mọi request POST tạo dữ liệu.
C. 201 Created cùng thông tin Location khi thích hợp.
D. 204 No Content bắt buộc kèm JSON đầy đủ resource.
Đáp án đúng: C

Một request DELETE đã xử lý thành công nhưng không cần nội dung, lựa chọn phù hợp là gì?
A. 301 Moved Permanently với URL mới của resource.
B. 417 Expectation Failed dù việc xóa hoàn tất.
C. 204 No Content với response body rỗng.
D. 206 Partial Content kèm body mô tả chi tiết.
Đáp án đúng: C

Khi response trả mã 400 vì JSON không hợp lệ, nhóm muốn thông báo lỗi thống nhất; nên dùng gì?
A. Đổi mọi lỗi input thành HTTP 500 để client retry.
B. Problem Details theo định dạng lỗi nhất quán cho API.
C. Đưa toàn bộ stack trace lỗi server vào JSON công khai.
D. Gửi thông tin lỗi trong cookie và luôn trả HTTP 200.
Đáp án đúng: B

Khi API trả JSON và client có Accept header khác, kỹ thuật liên quan là gì?
A. DI scoping theo kiểu media type trong mọi HTTP request.
B. Endpoint authorization dựa vào lượng dữ liệu JSON gửi lên.
C. Content negotiation dựa trên định dạng mà endpoint hỗ trợ.
D. Reverse proxy routing theo tên property của JSON payload.
Đáp án đúng: C

Một endpoint nhận dữ liệu upload multipart lớn, vấn đề vận hành nào cần đặt giới hạn?
A. Dung lượng request, buffering và mức sử dụng tài nguyên lưu trữ.
B. Độ dài tên action khi dùng ModelState và route data.
C. Số lượng singleton đã được tạo trước khi Kestrel chạy.
D. Số lượng controller class trong project và số namespace.
Đáp án đúng: A

Khi trả dữ liệu theo luồng, client ngắt kết nối giữa chừng; endpoint cần làm gì?
A. Chuyển request sang POST để bắt đầu quá trình từ đầu.
B. Tôn trọng cancellation và giải phóng tài nguyên đang dùng.
C. Tiếp tục giữ socket cho tới khi toàn bộ dữ liệu được ghi.
D. Tạo một HttpContext mới trong background cho client cũ.
Đáp án đúng: B

Một middleware thêm header sau khi gọi next nhưng response có thể đã bắt đầu; cần thiết kế gì?
A. Đưa header vào request body để Kestrel xử lý khi hoàn tất.
B. Đóng socket trước await next rồi thay header khi pipeline kết thúc.
C. Cứ thay header sau await next vì response chưa thể gửi.
D. Đăng ký OnStarting hoặc đặt header trước khi body bắt đầu.
Đáp án đúng: D

Để ghi log có thể lọc theo mã đơn hàng mà không phải nối chuỗi thủ công, nên dùng gì?
A. Console.WriteLine trong mọi controller cùng chuỗi định dạng cứng.
B. Chỉ ghi stack trace bất kể request đã thành công hay chưa.
C. Một biến static ghép tất cả nội dung log của các request.
D. ILogger với message template và property có cấu trúc.
Đáp án đúng: D

Một request đi qua API gateway và nhiều service, cách nào giúp liên kết các đoạn xử lý?
A. Trace và correlation context được truyền qua các service.
B. Tạo GUID mới ở mỗi log rồi không truyền giữa các service.
C. Gắn tất cả request dùng chung một trace identifier cố định.
D. Sử dụng tên controller làm duy nhất trace ID của hệ thống.
Đáp án đúng: A

Khi điều tra lỗi chậm bất thường, OpenTelemetry tracing hỗ trợ điều gì?
A. Theo dõi spans và quan hệ thời gian giữa các bước của request.
B. Đảm bảo mọi request luôn kết thúc với HTTP 200.
C. Tự sửa lỗi logic trong controller nếu span có độ trễ cao.
D. Thay thế hoàn toàn metrics và log trong môi trường production.
Đáp án đúng: A

Một API có độ trễ trung bình thấp nhưng nhiều request rất chậm, nên theo dõi gì?
A. Chỉ giá trị trung bình mà không cần mẫu số yêu cầu.
B. Tổng memory của server thay cho từng phân bố độ trễ.
C. Số dòng code trong controller thay cho thời gian thực thi.
D. Phân vị latency cùng số lượng request và tỷ lệ lỗi.
Đáp án đúng: D

Một service container vẫn chạy nhưng chưa kết nối được database; probe nào nên phản ánh khả năng phục vụ?
A. Liveness luôn trả lỗi nếu một cơ sở dữ liệu bên ngoài chậm.
B. Startup log chỉ ghi tên môi trường thay cho health probe.
C. Metrics CPU được dùng thay vì kiểm tra khả năng nhận request.
D. Readiness kiểm tra các dependency cần để nhận lưu lượng.
Đáp án đúng: D

Khi dependency ngoài tạm lỗi nhưng tiến trình vẫn khỏe, vì sao liveness cần thiết kế cẩn trọng?
A. Liveness luôn phải gọi toàn bộ database với timeout dài.
B. Liveness chỉ hoạt động trong controller thay vì middleware.
C. Không nên gây vòng restart liên tục chỉ vì phụ thuộc ngoài tạm lỗi.
D. Liveness phải trả lỗi với mọi request 404 của ứng dụng.
Đáp án đúng: C

Một ứng dụng gặp lỗi không xử lý trong production, nên hạn chế thông tin nào trong response?
A. Chi tiết stack trace, cấu hình và thông tin nội bộ nhạy cảm.
B. HTTP status code và mã lỗi giúp client xác định nguyên nhân.
C. Correlation ID dùng để tra cứu log trong vận hành.
D. Thông báo lỗi chung phù hợp cho người dùng cuối.
Đáp án đúng: A

Khi xử lý dữ liệu cá nhân, log request body toàn phần gây rủi ro gì?
A. DI container sẽ tạo singleton mới mỗi lần ghi một event.
B. Kestrel sẽ tự chuyển mọi route thành HTTP không mã hóa.
C. Lộ dữ liệu nhạy cảm trong hệ thống lưu trữ và truy vấn log.
D. HTTP response sẽ tự bỏ header Content-Type đang được gửi.
Đáp án đúng: C

Một bài unit test cho middleware cần mô phỏng request đơn giản, có thể dùng gì?
A. Một môi trường IIS thật cho mọi nhánh điều kiện đơn giản.
B. DefaultHttpContext và RequestDelegate giả lập để kiểm tra hành vi.
C. Một container production để thay thế hoàn toàn test unit.
D. Cơ sở dữ liệu thật bắt buộc dù middleware chỉ thêm header.
Đáp án đúng: B

Khi muốn chạy integration test qua HTTP với toàn bộ pipeline ASP.NET Core, công cụ nào thích hợp?
A. Một static service tùy ý không cấu hình middleware.
B. Chỉ dùng reflection gọi private method của từng controller.
C. Biên dịch template mà không gửi bất kỳ HTTP request.
D. WebApplicationFactory và HttpClient để gọi host kiểm thử.
Đáp án đúng: D

Một integration test cần thay service gửi email bằng giả lập, nên làm gì?
A. Override đăng ký DI trong test host trước khi chạy request.
B. Thay file binary của Kestrel bằng một bản sao tự viết.
C. Cài email server thật trên mỗi máy chạy unit test.
D. Đổi tất cả scoped service thành singleton toàn tiến trình.
Đáp án đúng: A

Khi controller có authorization, integration test muốn thử nhiều danh tính; làm thế nào?
A. Đặt query string role và bỏ qua middleware xác thực.
B. Cấu hình authentication scheme kiểm thử với các principal cụ thể.
C. Bỏ toàn bộ authorization của production rồi coi test hợp lệ.
D. Gán mọi request cùng một quyền mà không kiểm tra endpoint.
Đáp án đúng: B

Một endpoint bị lỗi chỉ khi truy cập qua HTTP thật chứ không lỗi khi gọi handler trực tiếp; nên kiểm tra gì?
A. Routing, serialization, middleware và DI qua integration test.
B. Chỉ số lượng dòng code trong handler và số method nội bộ.
C. Thứ tự lưu file nguồn trong repository trước khi compile.
D. Chỉ kết quả của hàm tính toán không qua request pipeline.
Đáp án đúng: A

Một bài test phụ thuộc dữ liệu request trước khiến kết quả khác khi chạy song song; nên điều chỉnh gì?
A. Đổi tất cả test dùng chung singleton và một database thật.
B. Cô lập state, DI scope và dữ liệu thử nghiệm giữa các ca.
C. Bỏ kiểm tra lỗi nếu test chạy đúng khi không song song.
D. Chỉ tăng timeout mà không thay dữ liệu dùng chung của test.
Đáp án đúng: B

Khi kiểm tra endpoint bị hủy bởi client, test cần xác minh điều gì?
A. Kestrel phải khởi động lại toàn bộ host sau cancellation.
B. DI container không được phép tạo service cho request mới.
C. Token hủy được tôn trọng và tài nguyên xử lý được giải phóng.
D. Handler vẫn trả đủ response dù client đã đóng kết nối.
Đáp án đúng: C

Một production app đặt sau IIS, thành phần nào thường tiếp nhận HTTP phía trước Kestrel?
A. Entity Framework Core trực tiếp chấp nhận TCP từ browser.
B. IIS với ASP.NET Core Module điều phối hosting tương ứng.
C. Service collection xử lý TLS trước khi ứng dụng Build.
D. Razor view compiler đóng vai reverse proxy trong máy chủ.
Đáp án đúng: B

Ứng dụng triển khai Linux sau Nginx cần lưu ý điều gì về scheme và client IP?
A. Forwarded headers từ proxy tin cậy để khôi phục thông tin gốc.
B. Không cần Kestrel vì Nginx tự chạy mã ASP.NET Core.
C. Chỉ dùng DNS server để xác định người dùng đã xác thực.
D. Mọi header X-Forwarded đều đáng tin từ bất kỳ client.
Đáp án đúng: A

Một bản publish framework-dependent trên server yêu cầu điều gì?
A. Runtime .NET tương thích được cài sẵn trên host triển khai.
B. Máy chủ phải cài đầy đủ IDE phát triển Visual Studio.
C. Mã nguồn C# bắt buộc phải được biên dịch lại mỗi request.
D. Bản phát hành luôn chứa mọi runtime và hệ điều hành nền.
Đáp án đúng: A

Một bản publish self-contained khác framework-dependent ở điểm nào?
A. Chỉ chứa source code và tự tải mọi thư viện khi chạy.
B. Đóng gói runtime đích cùng ứng dụng cho nền tảng xác định.
C. Không cần chọn kiến trúc hệ điều hành lúc tạo bản publish.
D. Bỏ toàn bộ thành phần Kestrel vì có runtime đóng gói.
Đáp án đúng: B

Khi đóng gói ASP.NET Core vào container và public port, cần phân biệt gì?
A. Cổng container luôn bằng số port public mà client thấy.
B. Tên controller và tên image container phải khớp tuyệt đối.
C. Cổng Kestrel lắng nghe trong container và cổng host được ánh xạ.
D. Tên lớp DbContext được dùng làm port của tất cả endpoint.
Đáp án đúng: C

Ứng dụng container chạy với filesystem chỉ đọc, phần nào cần được thiết kế lại?
A. Nơi ghi tạm, log, cache hoặc khóa cần lưu trữ bền vững.
B. Mọi route endpoint vì HTTP không hỗ trợ filesystem chỉ đọc.
C. Tất cả service scoped vì không còn lifetime theo request.
D. Bộ render JSON vì serialization luôn ghi file trung gian.
Đáp án đúng: A

Một ứng dụng chạy nhiều instance sau load balancer dùng cookie mã hóa, cần chú ý gì?
A. Chỉ tăng request timeout để tránh lỗi khi chuyển instance.
B. Chia sẻ và lưu bền vững Data Protection keys phù hợp giữa instance.
C. Bật CORS cho mọi origin để cookie tự giải mã ở instance khác.
D. Dùng mỗi instance một key ngẫu nhiên rồi yêu cầu sticky session mãi.
Đáp án đúng: B

Trong container orchestration, khi nhận SIGTERM ứng dụng cần xử lý thế nào?
A. Bỏ qua mọi tín hiệu và chỉ dừng khi bị hệ điều hành kill.
B. Xóa toàn bộ cấu hình DI rồi tiếp tục nhận thêm request.
C. Đổi port Kestrel ngay lập tức để giữ mọi TCP connection.
D. Ngừng nhận việc mới và cho công việc đang chạy cơ hội hoàn tất.
Đáp án đúng: D

Một BackgroundService xử lý hàng đợi phải thoát khi ứng dụng shutdown, nên chú ý gì?
A. Giữ vòng while(true) không có hủy để hoàn tất mọi job.
B. Đăng ký BackgroundService thành scoped cho mỗi HTTP request.
C. Tôn trọng stopping token và giải phóng kết nối trong StopAsync.
D. Dùng HttpContext của người dùng cuối cùng để dừng host.
Đáp án đúng: C

Một tác vụ dài chạy trong endpoint HTTP có thể bị cắt khi pod bị thay; thiết kế nào bền hơn?
A. Tăng timeout của browser đến vô hạn để không bị mất việc.
B. Giữ task fire-and-forget và không cần ghi trạng thái xử lý.
C. Tắt mọi health probe để quá trình không bị restart.
D. Đưa tác vụ cần hoàn thành chắc chắn vào hàng đợi bền vững.
Đáp án đúng: D

Khi readiness probe báo lỗi sau rollout dù trang chủ trả 200, cần kiểm tra gì?
A. Chỉ stylesheet của trang chủ và thứ tự nút trong HTML.
B. Tất cả logger có cùng tên với environment production.
C. Số lượng route trả HTTP 404 bên ngoài trang chủ.
D. Các dependency và điều kiện khởi động được health check yêu cầu.
Đáp án đúng: D

Một ứng dụng chạy đúng bằng dotnet run nhưng thất bại qua IIS sau deploy, cần đối chiếu gì?
A. Hosting Bundle, môi trường, quyền chạy, đường dẫn và stdout log.
B. Chỉ số thread đang chạy trong Visual Studio ở máy phát triển.
C. Cấu trúc thư mục views trong source nhưng không cần kiểm tra publish.
D. Tên biến local dùng trong unit test của controller.
Đáp án đúng: A

Khi production sử dụng biến môi trường cho chuỗi kết nối, nên quản lý gì?
A. Nguồn secret, quyền truy cập và thứ tự ưu tiên cấu hình.
B. Lưu secret trong JavaScript bundle để mọi client dùng được.
C. Ghi chuỗi kết nối vào error response để kiểm tra từ xa.
D. Dùng HTTP Referer làm khóa truy cập database mặc định.
Đáp án đúng: A

Khi host cần chạy tác vụ khởi động trước khi nhận traffic, cần phân biệt gì?
A. Middleware chỉ chạy một lần trước mọi service của ứng dụng.
B. IHostedService lifecycle và readiness phản ánh trạng thái sẵn sàng.
C. Controller constructor là nơi đảm bảo startup toàn tiến trình.
D. HttpContext được tạo lúc app.Build để cấp dữ liệu cho tác vụ.
Đáp án đúng: B

Một service cần biết ứng dụng đã bắt đầu nhận yêu cầu hoặc chuẩn bị dừng, dùng gì?
A. IHostApplicationLifetime với các tín hiệu vòng đời của host.
B. Một route constraint tự phát sự kiện mỗi khi server dừng.
C. HttpContext.User để nhận trạng thái chạy của toàn ứng dụng.
D. IOptionsSnapshot để đăng ký sự kiện máy chủ thoát tiến trình.
Đáp án đúng: A

Một endpoint gọi API bên ngoài trong mỗi request và tạo HttpClient mới, bạn nên cân nhắc gì?
A. IHttpClientFactory để quản lý handler và cấu hình client tái dùng.
B. Tắt toàn bộ timeout vì API bên ngoài có thể trả chậm.
C. Dùng static HttpContext cho mọi request outbound HTTP.
D. Đăng ký HttpClient trong HttpContext.Items rồi dùng xuyên process.
Đáp án đúng: A

Khi API downstream chậm bất thường, cách bảo vệ request hiện tại phù hợp là gì?
A. Retry không giới hạn mọi HTTP POST vì sẽ tự hết lỗi.
B. Đặt timeout/cancellation và chính sách retry có kiểm soát.
C. Đổi status code trước khi downstream gửi dữ liệu thực tế.
D. Tắt request cancellation để client không tác động đến xử lý.
Đáp án đúng: B

Một endpoint xử lý nhiều request đồng thời, tác vụ đồng bộ chặn thread bằng Wait có hậu quả gì?
A. Giúp server luôn dùng ít thread nên không có độ trễ.
B. Làm lifetime singleton tự chuyển thành transient.
C. Có thể gây thiếu thread và tăng độ trễ khi tải lớn.
D. Buộc Kestrel chuyển sang HTTP/3 mà không cần cấu hình.
Đáp án đúng: C

Một ứng dụng dùng async/await nhưng controller gọi Result trên Task trước khi trả response; rủi ro nào?
A. Tự đóng tất cả scoped service trước khi gọi downstream.
B. Chuyển HTTP method từ GET sang POST trước khi trả về.
C. Gộp các request thành một transaction chung cho toàn host.
D. Chặn thread xử lý và giảm thông lượng dưới tải đồng thời.
Đáp án đúng: D

Một route nhận POST cập nhật trạng thái và bị client retry sau timeout; yếu tố nào cần thiết kế?
A. Tắt middleware authentication cho những request retry.
B. Khóa idempotency hoặc cách chống thực thi trùng tác động.
C. Thay header Content-Type để mọi lần gửi trở thành duy nhất.
D. Ghi dữ liệu cập nhật vào singleton mutable của process.
Đáp án đúng: B

Một ứng dụng có log chi tiết nhưng không có request count và error rate theo phiên bản, cần bổ sung gì?
A. Metrics cùng nhãn phiên bản để nhận biết suy giảm sau deploy.
B. Chỉ lưu một log startup khi server đã mở port thành công.
C. Chỉ kéo dài nội dung message template cho mỗi dòng log.
D. Thêm nhiều route trùng nhau để tăng số endpoint quan sát.
Đáp án đúng: A

Một API trả nhiều response giống nhau và muốn giảm băng thông, cần kiểm tra gì?
A. Kích thước response được chốt tại startup để khỏi cần nén.
B. Nén payload dựa trên Accept-Encoding mà client hỗ trợ.
C. Thời điểm tạo singleton của response caching trong container.
D. Số request trong scope để quyết định dùng HTML formatter.
Đáp án đúng: B
