Khi cần tạo tài khoản và cập nhật email người dùng trong ASP.NET Core Identity, dịch vụ nào trực tiếp phù hợp?
A. SignInManager<TUser> quản lý thao tác trên user.
B. RoleManager<TRole> quản lý thao tác trên user.
C. IAuthorizationService quản lý thao tác trên user.
D. UserManager<TUser> quản lý thao tác trên user.
Đáp án đúng: D

Khi xử lý đăng nhập bằng mật khẩu và phát cookie Identity, dịch vụ nào thường điều phối quy trình?
A. UserManager<TUser> thực hiện sign-in.
B. RoleManager<TRole> thực hiện sign-in.
C. IAuthorizationHandler thực hiện sign-in.
D. SignInManager<TUser> thực hiện sign-in.
Đáp án đúng: D

Một ứng dụng cần tạo và xóa các role trong kho Identity; dịch vụ nào thực hiện việc đó?
A. UserManager<TUser> dành cho thao tác role.
B. RoleManager<TRole> dành cho thao tác role.
C. SignInManager<TUser> dành cho thao tác role.
D. IClaimsTransformation dành cho thao tác role.
Đáp án đúng: B

Hệ thống đã biết danh tính user nhưng chưa biết họ có thể xóa đơn hàng hay không; bước nào còn thiếu?
A. Authentication kiểm tra lại hình dạng cookie.
B. Authentication tạo thêm claim không kiểm chứng.
C. Authorization kiểm tra quyền trên thao tác.
D. Serialization kiểm tra điều kiện dữ liệu.
Đáp án đúng: C

API muốn đọc danh tính đã được xác thực của request hiện tại; nơi nào chứa ClaimsPrincipal thông dụng?
A. HttpContext.Items chứa principal của request.
B. HttpContext.Session chứa principal của request.
C. HttpContext.Response chứa principal của request.
D. HttpContext.User chứa principal của request.
Đáp án đúng: D

Dự án cần thêm DepartmentId vào hồ sơ IdentityUser; lựa chọn thiết kế nào thường phù hợp?
A. Mở rộng user bằng lớp kế thừa IdentityUser.
B. Mở rộng role bằng lớp kế thừa ClaimsPrincipal.
C. Mở rộng cookie bằng lớp kế thừa UserManager.
D. Mở rộng policy bằng lớp kế thừa DbContext.
Đáp án đúng: A

Khi dùng Identity với Entity Framework Core, dữ liệu user và role cần một thành phần lưu trữ nào?
A. HttpContext phù hợp với các entity của Identity.
B. AuthorizationHandler phù hợp với các entity.
C. ClaimsPrincipal phù hợp với các entity.
D. DbContext phù hợp với các entity của Identity.
Đáp án đúng: D

Một app sử dụng phân quyền theo role nhưng chưa thêm hỗ trợ role vào Identity; cấu hình nào cần xem?
A. Thêm chỉ định cookie domain cho Identity.
B. Thêm dịch vụ role cho cấu hình Identity.
C. Thêm endpoint login mặc định cho Identity.
D. Thêm middleware compression cho Identity.
Đáp án đúng: B

Một hệ thống cần kiểm tra user thuộc role Admin trước khi cấp quyền; dịch vụ nào có thể kiểm tra membership role của user?
A. RoleManager.RoleExistsAsync với user và role.
B. SignInManager.SignOutAsync với user và role.
C. PasswordHasher.VerifyHashedPassword với role.
D. UserManager.IsInRoleAsync với user và role.
Đáp án đúng: D

Nhóm muốn lưu mật khẩu dưới dạng có thể giải mã để hỗ trợ người dùng; cách triển khai nào phù hợp với Identity?
A. Dùng password hasher thay cho mã hóa hai chiều.
B. Dùng AES để quản trị viên đọc lại mật khẩu.
C. Dùng cookie mã hóa để lưu bản gốc mật khẩu.
D. Dùng Base64 trước khi lưu bản gốc mật khẩu.
Đáp án đúng: A

Một user quên mật khẩu, API nhận token reset và mật khẩu mới; điều kiện nào quan trọng trước khi cập nhật?
A. Xác minh reset token hợp lệ gắn với user.
B. Xác minh role của người đang gửi email reset.
C. Xác minh thời gian sống của cookie đăng nhập.
D. Xác minh session của người quản lý hệ thống.
Đáp án đúng: A

Ứng dụng muốn chặn đăng nhập trước khi hoàn tất xác nhận tài khoản; thiết lập nào liên quan đến Identity sign-in?
A. RequireUniqueEmail cho quy trình sign-in.
B. PasswordRequiredLength cho quy trình sign-in.
C. LockoutDefaultLockoutTimeSpan cho sign-in.
D. RequireConfirmedAccount cho quy trình sign-in.
Đáp án đúng: D

Ứng dụng cần khóa tài khoản tạm thời sau nhiều lần nhập sai mật khẩu; nhóm cần thiết lập cặp giới hạn nào?
A. Độ dài token và thời gian cache cookie.
B. Số role và thời gian giữ claim trong JWT.
C. Số phiên và thời gian tồn tại của session.
D. Ngưỡng thất bại và thời gian lockout.
Đáp án đúng: D

Một user nhập đúng mật khẩu nhưng còn phải nhập mã xác thực từ ứng dụng TOTP; đang áp dụng điều gì?
A. Bước xác thực yếu tố thứ hai bằng TOTP.
B. Bước cấp role thứ hai bằng mã xác minh.
C. Bước đặt lại mật khẩu thứ hai bằng OTP.
D. Bước cấp lại cookie khác bằng mã CSRF.
Đáp án đúng: A

Người dùng mất thiết bị TOTP và dùng recovery code hợp lệ để vào tài khoản; mã đó nên có tính chất nào?
A. Mã dự phòng có thể chia sẻ giữa các user.
B. Mã dự phòng chỉ được sử dụng một lần.
C. Mã dự phòng trở thành mật khẩu mặc định.
D. Mã dự phòng cấp lại role sau mỗi lần dùng.
Đáp án đúng: B

Sau khi đổi mật khẩu, tab trình duyệt khác vẫn sử dụng cookie cũ trong ít phút; lý do nào có thể hợp lý?
A. Mọi cookie được xóa ngay khỏi tất cả trình duyệt.
B. Cookie chỉ có thể đổi lúc mở trang Login một lần.
C. Việc xác minh security stamp có chu kỳ kiểm tra.
D. RoleManager luôn giữ cookie cũ tới khi logout.
Đáp án đúng: C

Một ứng dụng gửi link reset qua email và ghi toàn URL kèm token vào log; thay đổi nào hợp lý?
A. Tránh ghi token reset vào hệ thống log phổ biến.
B. Tăng thời gian tồn tại của link cho mọi trường hợp.
C. Bỏ ghi nhận sự kiện reset để che toàn bộ dữ liệu.
D. Ghi token vào claim để thuận tiện tra cứu về sau.
Đáp án đúng: A

Một email đăng nhập bị đổi sang email mới, nhưng user chưa xác nhận hộp thư mới; trạng thái nào an toàn hơn?
A. Sao chép EmailConfirmed từ địa chỉ email cũ.
B. Bật xác nhận email mới sau khi đổi display name.
C. Chưa xem email mới là đã được xác nhận.
D. Tự cấp quyền reset mật khẩu qua email mới.
Đáp án đúng: C

Cookie Identity cần giảm nguy cơ bị JavaScript đọc trong trình duyệt; thuộc tính nào phù hợp nhất?
A. SameSite giới hạn truy cập cookie từ script.
B. HttpOnly giới hạn truy cập cookie từ script.
C. Secure giới hạn truy cập cookie từ script.
D. MaxAge giới hạn truy cập cookie từ script.
Đáp án đúng: B

Cookie đăng nhập không nên được gửi qua kết nối HTTP thường; thuộc tính nào phù hợp?
A. Secure ràng buộc cookie với HTTPS.
B. HttpOnly ràng buộc cookie với HTTPS.
C. SameSite ràng buộc cookie với HTTPS.
D. Domain ràng buộc cookie với HTTPS.
Đáp án đúng: A

Một form web dùng cookie và có nguy cơ bị gửi request chéo site; thuộc tính nào hỗ trợ hạn chế cookie theo ngữ cảnh?
A. Secure ảnh hưởng việc gửi cookie qua site.
B. SameSite ảnh hưởng việc gửi cookie qua site.
C. HttpOnly ảnh hưởng việc gửi cookie qua site.
D. Expires ảnh hưởng việc gửi cookie qua site.
Đáp án đúng: B

Hai instance ASP.NET Core dùng chung database nhưng cookie phát từ node A không đọc được ở node B; cần kiểm tra gì?
A. Kho cookie của từng user được lưu vào session.
B. Kho role tự tạo ở node A có giống B.
C. Kho key ring Data Protection được chia sẻ.
D. Kho cache HTTP có cùng TTL ở cả hai.
Đáp án đúng: C

Người dùng đã đăng xuất khỏi cookie web, nhưng access token đã phát hành còn gọi được API; nhận định nào đúng?
A. Sign-out cookie tự thu hồi mọi access token.
B. Sign-out cookie không tự thu hồi token độc lập.
C. Sign-out cookie tự đổi issuer của mọi JWT.
D. Sign-out cookie tự xóa session của mọi thiết bị.
Đáp án đúng: B

Một trang login chấp nhận returnUrl từ request, attacker cung cấp URL ngoài hệ thống; kiểm tra nào phù hợp?
A. Chỉ redirect tới URL bất kỳ có giao thức HTTPS.
B. Chỉ redirect tới URL có chứa tên tài khoản.
C. Chỉ redirect tới URL sau khi cookie đã tồn tại.
D. Chỉ redirect tới URL local được xác thực.
Đáp án đúng: D

Một controller MVC nhận POST đổi email qua cookie xác thực tự gửi; lớp bảo vệ nào nên có?
A. Anti-forgery kiểm chứng nguồn gửi form.
B. CORS chỉ kiểm tra response trước khi lưu.
C. ResponseCache bảo đảm yêu cầu từ form.
D. ContentSecurityPolicy thay toàn bộ CSRF token.
Đáp án đúng: A

Một API xác thực duy nhất bằng bearer token trong Authorization header; khác biệt chính với cookie về CSRF là gì?
A. Trình duyệt tự đính kèm bearer header khi vào site.
B. Trình duyệt tự xác thực bearer token khi có CORS.
C. Trình duyệt tự đưa bearer token vào cookie auth.
D. Trình duyệt không tự đính kèm bearer header.
Đáp án đúng: D

Người dùng chọn Remember me khi đăng nhập bằng cookie Identity; tác động thường là gì?
A. Cookie xác thực bỏ qua bước nhập mật khẩu sau logout.
B. Cookie xác thực tự thêm role quản trị cho tài khoản.
C. Cookie xác thực có thể tồn tại qua đóng trình duyệt.
D. Cookie xác thực không cần kiểm chứng bởi server.
Đáp án đúng: C

API B nhận token có audience chỉ dành cho API A; cần quyết định dựa trên gì?
A. Issuer có chứa từ API A trong tên hay không.
B. Role có chứa các ký tự viết hoa hay không.
C. User-Agent có cùng giá trị với API A hay không.
D. Audience có hợp lệ cho dịch vụ API B hay không.
Đáp án đúng: D

Một JWT do issuer không được tin cậy cấp, dù signature đúng theo key khác; API cần xem gì?
A. Client có gửi đúng loại Accept header hay không.
B. Request có đi qua load balancer hay không.
C. Issuer có khớp nguồn phát hành được chấp nhận.
D. Token có cùng độ dài với token trước hay không.
Đáp án đúng: C

JWT có chữ ký và issuer hợp lệ nhưng hết thời gian sử dụng; điều kiện nào phải được xét?
A. Token name không trùng đường dẫn endpoint.
B. Token user agent thay đổi sau vài lần gọi.
C. Token payload không có biến theme của client.
D. Token lifetime không còn nằm trong cửa sổ cho phép.
Đáp án đúng: D

Một API dùng bearer token và endpoint yêu cầu đăng nhập, request không có thông tin xác thực; mã HTTP thường là gì?
A. 403 Forbidden cho yêu cầu chưa xác thực.
B. 404 Not Found cho yêu cầu chưa xác thực.
C. 401 Unauthorized cho yêu cầu chưa xác thực.
D. 409 Conflict cho yêu cầu chưa xác thực.
Đáp án đúng: C

User đã xác thực nhưng thiếu quyền gọi một API cần role Admin; mã HTTP nào thường phù hợp?
A. 403 Forbidden khi user không đủ quyền.
B. 401 Unauthorized khi user không đủ quyền.
C. 404 Not Found khi user không đủ quyền.
D. 422 Unprocessable Entity khi thiếu quyền.
Đáp án đúng: A

Một API dùng cả cookie và bearer; cấu hình nào tránh trường hợp API trả redirect HTML khi thiếu bearer?
A. Chọn scheme xác thực và challenge đúng cho API.
B. Chọn role mặc định Admin cho mọi request API.
C. Chọn cookie persistent cho request chưa xác thực.
D. Chọn đường dẫn returnUrl trước khi xác thực.
Đáp án đúng: A

Một team đọc payload JWT bằng Base64 và dùng role trong đó để cấp quyền; điều gì còn thiếu?
A. Phải đọc token bằng JavaScript ở browser.
B. Phải gửi token qua query string trên URL.
C. Phải lưu payload JWT vào session server.
D. Phải kiểm chứng chữ ký và điều kiện token.
Đáp án đúng: D

Một user bị gỡ role trong DB nhưng access token đã phát vẫn còn hạn; mô tả nào hợp lý?
A. Claim của token tự đổi ngay khi record role bị xóa.
B. Claim của token cũ có thể còn đến khi token hết hạn.
C. Claim của token luôn được database cập nhật tự động.
D. Claim của token không ảnh hưởng đến bất cứ API nào.
Đáp án đúng: B

Một MVC action chỉ cho user thuộc role Admin truy cập; thuộc tính nào phù hợp?
A. [AllowAnonymous(Roles = "Admin")] cho action.
B. [Authorize(Roles = "Admin")] cho action.
C. [ValidateAntiForgeryToken(Roles = "Admin")] cho action.
D. [ResponseCache(Roles = "Admin")] cho action.
Đáp án đúng: B

Một endpoint chấp nhận role Admin hoặc Editor; cách viết role condition nào diễn đạt phép OR?
A. Đặt hai thuộc tính Authorize với hai role tách biệt.
B. Yêu cầu role Admin và Editor theo hai policy riêng.
C. Liệt kê Admin,Editor trong một thuộc tính Roles.
D. Chỉ hiển thị route nếu user có một trong hai role.
Đáp án đúng: C

Một action có hai thuộc tính [Authorize] chứa các yêu cầu độc lập; hành vi thông thường nào đúng?
A. Cả hai yêu cầu phân quyền đều cần được đáp ứng.
B. Chỉ một trong hai yêu cầu cần được đáp ứng.
C. Thuộc tính sau ghi đè hoàn toàn thuộc tính đầu.
D. Chỉ yêu cầu đầu tiên được chạy khi đã đăng nhập.
Đáp án đúng: A

Một policy chứa hai authorization requirements độc lập; khi nào policy thành công?
A. Chỉ một requirement bất kỳ cần đạt.
B. Requirement thứ hai ghi đè requirement đầu.
C. Tất cả requirements phải được đáp ứng.
D. Requirements không được xét sau khi login.
Đáp án đúng: C

Một API chỉ cho user có claim permission=Report.Read vào endpoint; đặt điều kiện nơi nào phù hợp?
A. Cookie client tự tạo claim cho endpoint.
B. Authorization policy phía server kiểm tra claim.
C. HTML hidden input gửi claim của người dùng.
D. JavaScript tự so claim trước khi gọi API.
Đáp án đúng: B

Hai authorization handler cùng xử lý một requirement; khi nào requirement có thể được đánh dấu thành công?
A. Một handler gọi Succeed cho đúng requirement.
B. Hai handler phải trả cùng chuỗi JSON Success.
C. Handler chạy cuối luôn thay kết quả của handler đầu.
D. Chỉ handler đăng ký đầu mới có thể đánh dấu.
Đáp án đúng: A

Một custom requirement cần dựa trên claim và thông tin resource; đối tượng nào thường được cấp cho handler?
A. SignInManagerContext có user và resource.
B. PasswordHasherContext có user và resource.
C. AuthorizationHandlerContext có user và resource.
D. CookieBuilderContext có user và resource.
Đáp án đúng: C

Một route được bảo vệ [Authorize] nhưng có action [AllowAnonymous]; tác dụng thường của thuộc tính sau là gì?
A. Cho phép truy cập action không cần xác thực.
B. Yêu cầu thêm cookie Identity ở action.
C. Chỉ cấp quyền cho user có role Admin.
D. Bắt buộc dùng policy mặc định cho action.
Đáp án đúng: A

GET /orders/{id} yêu cầu đăng nhập nhưng user A đổi ID để xem đơn của B; thiếu lớp bảo vệ nào?
A. Kiểm tra độ dài đường dẫn của request.
B. Kiểm tra CORS trước khi đọc bất kỳ ID.
C. Kiểm tra quyền trên đơn hàng được truy xuất.
D. Kiểm tra role hiển thị trên menu frontend.
Đáp án đúng: C

Một endpoint cần kiểm tra user có quyền cập nhật tài liệu đã đọc từ DB; dịch vụ nào phù hợp?
A. UserManager.CreateAsync với resource.
B. RoleManager.CreateAsync với resource.
C. IAuthorizationService.AuthorizeAsync với resource.
D. SignInManager.PasswordSignInAsync với resource.
Đáp án đúng: C

Quyền sửa bài viết phụ thuộc tác giả và trạng thái Draft trong bản ghi; thứ tự nào đúng?
A. Kiểm tra role rồi sửa mà không cần lấy bản ghi.
B. Lấy bản ghi rồi kiểm tra quyền trước khi sửa.
C. Gửi bản ghi cho client rồi kiểm tra quyền.
D. Chỉ kiểm tra permission khi render nút Edit.
Đáp án đúng: B

API nhận ownerId trong JSON khi cập nhật một report; nguồn nào cần tin cậy để kiểm tra quyền sở hữu?
A. OwnerId do browser gửi trong request body.
B. OwnerId từ hidden input của form đang mở.
C. OwnerId trong query string do client tạo.
D. OwnerId từ bản ghi đáng tin cậy ở server.
Đáp án đúng: D

Một nhân viên có quyền xem nhưng không được xóa bản ghi; mô hình resource authorization cần phân biệt gì?
A. Các operation Read và Delete có quyền khác.
B. Các operation Read và Delete luôn cùng quyền.
C. Các operation Read và Delete chỉ khác URL.
D. Các operation Read và Delete chỉ khác method.
Đáp án đúng: A

Một danh sách API trả toàn bộ hóa đơn rồi frontend lọc theo owner; nguy cơ nào tồn tại?
A. Frontend tự chuyển toàn bộ dữ liệu sang claim.
B. Dữ liệu trái quyền đã bị chuyển tới client.
C. Cookie auth tự loại hóa đơn không thuộc user.
D. CORS tự lọc các dòng theo principal.
Đáp án đúng: B

Chính sách cho phép duyệt tài liệu khi user là quản lý của nhóm sở hữu tài liệu; cách thiết kế nào phù hợp?
A. Role Admin mặc định cho mọi user có document ID.
B. Thuộc tính hidden trên giao diện danh sách.
C. Cookie có chứa nguyên bảng dữ liệu quản lý.
D. Handler sử dụng quan hệ giữa user và resource.
Đáp án đúng: D

Một document đã bị xóa trước khi API thực hiện kiểm tra quyền trên bản ghi; cần xử lý gì?
A. Trạng thái resource không còn tồn tại trong DB.
B. Claim của user tự chuyển thành quyền quản lý.
C. Policy không thể kiểm tra request thiếu query.
D. AuthorizationHandler phải tạo mới document.
Đáp án đúng: A

Ứng dụng Razor Pages cần hạn chế toàn bộ trang trong /Admin; cách nào phù hợp?
A. Quy ước AuthorizeFolder cho Razor Pages.
B. Attribute Authorize đặt trên từng handler.
C. UseSession đặt trước mọi Razor Page.
D. ResponseCache đặt trong trang Admin.
Đáp án đúng: A

Một Minimal API cần policy Authorization cho riêng một route GET; cách gắn điều kiện nào phù hợp?
A. MapGet tự cấp quyền bằng tên route.
B. RequireAuthorization gắn với route handler.
C. WithName tự bật kiểm tra user cookie.
D. AddCors tự giới hạn role của endpoint.
Đáp án đúng: B

Một MVC controller có [Authorize] nhưng action đăng nhập cần mở cho khách; dùng gì?
A. [AutoValidateAntiforgeryToken] trên action login.
B. [ResponseCache] trên action đăng nhập.
C. [FromBody] trên action đăng nhập.
D. [AllowAnonymous] trên action đăng nhập.
Đáp án đúng: D

Blazor dùng AuthorizeView để ẩn nút xóa với user chưa đủ quyền; backend còn phải làm gì?
A. Ẩn nút là đủ để bảo vệ mọi endpoint xóa.
B. Blazor tự cấp policy cho API khi ẩn nút.
C. API xóa vẫn phải kiểm tra quyền phía server.
D. UI tự mã hóa dữ liệu khi AuthorizeView ẩn.
Đáp án đúng: C

Một app Blazor WebAssembly lưu role trong state browser để đổi menu; API phải lấy quyền từ đâu?
A. Role trong state JavaScript do client cung cấp.
B. Tên menu mà người dùng nhìn thấy tại browser.
C. Cookie ngẫu nhiên được tạo bởi component.
D. Principal được xác thực và kiểm tra trên server.
Đáp án đúng: D

Middleware Authorization chạy trước Authentication nên policy không thấy principal đúng; thứ tự nào phù hợp?
A. UseAuthorization trước UseAuthentication.
B. UseAuthentication trước UseAuthorization.
C. UseSession thay UseAuthentication hoàn toàn.
D. UseCors thay UseAuthorization hoàn toàn.
Đáp án đúng: B

Một endpoint API bearer trả về 302 sang /Account/Login thay vì 401 khi không có token; cần kiểm tra gì?
A. Tên view login và middleware static files.
B. Số lượng role hiện tại trong cơ sở dữ liệu.
C. Scheme challenge và cách cấu hình xác thực API.
D. Cấu hình trang chủ của ứng dụng MVC.
Đáp án đúng: C

Ứng dụng MVC cần chặn request POST nguy hiểm được gửi qua cookie tự động; bộ lọc nào phù hợp?
A. AllowAnonymous cho hành động ghi dữ liệu.
B. ResponseCache cho hành động ghi dữ liệu.
C. ValidateAntiForgeryToken cho hành động ghi.
D. FromQuery cho hành động ghi dữ liệu.
Đáp án đúng: C

Nhóm chỉ bảo vệ trang Blazor nhưng endpoint trả dữ liệu nhạy cảm không có chính sách; cách sửa nào quan trọng?
A. Bảo vệ trực tiếp endpoint cung cấp dữ liệu.
B. Giấu route API trong JavaScript phía client.
C. Đổi tên menu để không lộ chức năng API.
D. Bỏ thông báo lỗi xác thực của endpoint.
Đáp án đúng: A

Một biểu mẫu đổi mật khẩu có cookie và không kiểm tra nguồn POST; rủi ro nào nổi bật?
A. Server-side request forgery gọi ra URL ngoài.
B. Cross-site request forgery sử dụng cookie tự gửi.
C. Token replay do refresh token đã bị thu hồi.
D. Privilege escalation do role tự nâng ở DB.
Đáp án đúng: B

Ứng dụng ghi toàn Authorization header vào log khi điều tra lỗi API; rủi ro trực tiếp nào xảy ra?
A. Role của mọi user tự tăng sau khi ghi log.
B. Mật khẩu hash tự chuyển về dạng văn bản.
C. Bearer token có thể lộ qua hệ thống log.
D. Token tự mất chữ ký sau khi ghi vào log.
Đáp án đúng: C

Response cá nhân hóa được cache chung theo URL không phân biệt người dùng; rủi ro nào cần tránh?
A. Dữ liệu cá nhân bị phục vụ sai tài khoản.
B. Cookie auth tự đổi key ring khi cache hết.
C. Policy tự thêm claim mới vào principal.
D. RoleManager tự tạo role khi cache được hit.
Đáp án đúng: A

User thay mật khẩu rồi yêu cầu logout tất cả thiết bị; chỉ xóa cookie hiện tại có đủ không?
A. Cookie hiện tại tự xóa mọi cookie ở thiết bị xa.
B. Sign-out hiện tại tự xóa mọi JWT độc lập.
C. Đổi URL login là đủ thu hồi cookie thiết bị.
D. Cần vô hiệu hóa hoặc kiểm chứng các phiên khác.
Đáp án đúng: D

Một website cho phép client gửi trường isAdmin khi đăng ký và lưu trực tiếp claim đó; vấn đề gì xảy ra?
A. Quyền bị lấy từ policy đã kiểm tra của server.
B. Quyền bị lấy từ UserManager đã xác minh role.
C. Quyền bị lấy từ dữ liệu không đáng tin của client.
D. Quyền bị lấy từ store cấu hình được bảo vệ.
Đáp án đúng: C

Một ứng dụng đưa số điện thoại và mã định danh nhạy cảm vào mọi claim cookie dù không cần dùng; cải tiến nào phù hợp?
A. Thêm tất cả dữ liệu còn thiếu vào cookie auth.
B. Giới hạn claim theo nhu cầu và mức nhạy cảm.
C. Gửi cookie sang các domain khác để dễ quản lý.
D. Đưa mật khẩu hash vào cookie để tránh truy vấn.
Đáp án đúng: B

Một API rate limit được cấu hình cho route login, mục tiêu bảo vệ nào thường phù hợp?
A. Thay hoàn toàn xác minh mật khẩu qua Identity.
B. Giảm khả năng thử đăng nhập liên tục quá mức.
C. Thay hoàn toàn chính sách khóa tài khoản theo user.
D. Tự động xác nhận email khi đạt giới hạn.
Đáp án đúng: B

Một hệ thống lưu Data Protection keys chỉ trong bộ nhớ máy và restart làm mọi cookie cũ vô hiệu; nên duy trì gì?
A. Bộ đệm ViewModel qua các lần restart.
B. Danh sách static file qua các lần restart.
C. Kho khóa bền vững để dùng qua các lần restart.
D. Định danh session mới sau mỗi lần restart.
Đáp án đúng: C

Một test handler cho phép sửa document khi user là owner; cặp trường hợp nào quan trọng?
A. Hai user cùng role đều được phép sửa.
B. Owner được phép, non-owner bị từ chối.
C. Không owner nhưng URL dài vẫn được phép.
D. Owner bị từ chối dù policy đã thành công.
Đáp án đúng: B

Sau reset password, ứng dụng vẫn chấp nhận mật khẩu cũ; bài kiểm tra hồi quy nào cần có?
A. Thử lại đăng nhập bằng mật khẩu trước reset.
B. Thử tải lại hình ảnh của email reset gửi.
C. Thử kích thước nút Save của form reset.
D. Thử tốc độ render của trang quên mật khẩu.
Đáp án đúng: A

Blazor ẩn nút bằng AuthorizeView nhưng API không có [Authorize]; bài kiểm thử nào phát hiện lỗi?
A. Gọi trực tiếp API khi không có quyền phù hợp.
B. Chụp ảnh nút đã được ẩn trong giao diện.
C. Đếm số lần render component sau đăng nhập.
D. Đổi ngôn ngữ và kiểm tra ảnh của nút.
Đáp án đúng: A

Người dùng sửa URL để đọc hồ sơ khác nhưng endpoint chỉ kiểm tra đăng nhập; test nào phù hợp?
A. Thử đổi tên hiển thị trong menu của hồ sơ.
B. Thử nhập sai mật khẩu ở trang Login.
C. Thử làm đầy response cache của endpoint.
D. Thử truy cập ID người khác bằng tài khoản hiện tại.
Đáp án đúng: D

Sau khi bỏ role của user, cookie đã phát vẫn có claim role cũ; test vận hành nên xem gì?
A. Cỡ chữ hiển thị tên role trong hồ sơ.
B. Cơ chế làm mới principal và thời điểm thu hồi quyền.
C. Số lượng static file trang Account.
D. Cấu hình nén kết quả truy vấn trong DB.
Đáp án đúng: B
