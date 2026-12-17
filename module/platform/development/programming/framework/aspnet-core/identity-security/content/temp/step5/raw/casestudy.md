Một ứng dụng ASP.NET Core đã có bảng khách hàng riêng và muốn bật Identity; hai mô hình người dùng chứa email, trạng thái hoạt động và khóa khác nhau, khiến nhóm chưa biết cách liên kết tài khoản mà không mất lịch sử nghiệp vụ.
Một sản phẩm đang dùng IdentityUser mặc định, sau đó cần bổ sung tenant ID, trạng thái xác minh pháp lý và tùy chọn ngôn ngữ; migration dự kiến ảnh hưởng hàng triệu tài khoản đang hoạt động.
Nhóm phát triển tự đổi kiểu khóa người dùng từ string sang GUID trong dự án đã phát hành; các bảng IdentityRole, UserLogin và audit log vẫn dùng khóa cũ nên các đợt migration bị lỗi quan hệ.
Ứng dụng tạo tài khoản quản trị đầu tiên qua seed dữ liệu với mật khẩu cố định; pipeline chạy lại trên nhiều môi trường và nhóm cần kiểm soát việc tạo quyền đặc biệt trong ngày triển khai.
Một cổng đăng ký cho phép đăng nhập ngay sau khi gửi email xác nhận; khách hàng có thể dùng địa chỉ email không thuộc quyền sở hữu của họ để truy cập tính năng nhạy cảm.
Một khách nhận liên kết xác nhận email sau ba ngày, nhưng token đã hết hạn và giao diện chỉ hiển thị thông báo lỗi chung; đội hỗ trợ cần xử lý gửi lại liên kết mà không lộ tài khoản tồn tại.
Hai người đồng thời đăng ký cùng địa chỉ email viết hoa và viết thường; dữ liệu sinh hai tài khoản vì ứng dụng kiểm tra trùng ở tầng giao diện nhưng thiếu quy tắc chuẩn hóa nhất quán.
Ứng dụng cho phép đổi địa chỉ email chính mà không xác thực lại danh tính; một phiên trình duyệt bỏ quên có thể chuyển quyền nhận email đặt lại mật khẩu sang hộp thư khác.
Người dùng yêu cầu đổi tên đăng nhập chứa ký tự Unicode; Identity đã lưu normalized username, còn hệ thống tìm kiếm thành viên dùng phép so sánh phân biệt dấu và tạo kết quả không đồng nhất.
Một doanh nghiệp chuyển từ đăng nhập bằng username sang email; nhiều tài khoản cũ dùng chung email liên hệ và bảng UserManager không có ràng buộc duy nhất phù hợp.
Luồng quên mật khẩu gửi thông báo khác nhau khi email có và không có trong hệ thống; nhóm bảo mật phát hiện kẻ tấn công có thể suy ra danh sách nhân viên qua endpoint công khai.
Khách hàng yêu cầu đặt lại mật khẩu hai lần liên tiếp và sử dụng liên kết đầu tiên sau khi đặt thành công bằng liên kết thứ hai; chính sách hiện tại chưa nêu rõ hiệu lực của token cũ.
Sau khi người dùng đổi mật khẩu, phiên đã đăng nhập trên máy tính công cộng vẫn truy cập được nhiều giờ; nhóm phải xác định khi nào cần làm mới hoặc vô hiệu phiên qua SecurityStamp.
Ứng dụng tích hợp PasswordSignInAsync nhưng quên xử lý trạng thái LockedOut và RequiresTwoFactor; mọi kết quả không thành công được hiển thị như sai mật khẩu và gây vòng đăng nhập.
Một nhóm đặt ngưỡng khóa tài khoản sau ba lần nhập sai nhưng không có cách mở khóa hợp lệ; nhân viên bán hàng bị ngừng truy cập hàng loạt khi bot thử đăng nhập vào email công khai.
Một hệ thống có hàng nghìn lần thử mật khẩu vào các username khác nhau từ cùng nguồn; chính sách lockout theo từng tài khoản không giúp hạn chế số request và làm tăng tải cơ sở dữ liệu.
Một cổng nội bộ áp dụng chính sách mật khẩu quá nghiêm ngặt khi tạo tài khoản, nhưng tài khoản được import từ hệ thống cũ bỏ qua kiểm tra; nhóm cần đánh giá quyền truy cập của người dùng chuyển đổi.
Ứng dụng sử dụng PasswordHasher chuẩn khi tạo tài khoản mới, nhưng bảng người dùng nhập từ hệ thống cũ chứa hash theo thuật toán khác; đăng nhập thất bại dù mật khẩu khách nhập đúng.
Một ứng dụng đổi cấu hình password hashing sau khi đã có dữ liệu nhiều năm; nhóm muốn nâng dần độ mạnh hash khi người dùng đăng nhập mà vẫn đảm bảo xác thực tài khoản cũ.
Đội chăm sóc khách hàng muốn xem mật khẩu hiện tại của khách để hỗ trợ qua điện thoại; thiết kế đang lưu hash thay vì mật khẩu thuần, còn quy trình khôi phục tài khoản chưa được hoàn thiện.
Một sản phẩm bật TOTP cho quản trị viên nhưng cho phép tắt MFA chỉ bằng mật khẩu trong phiên đã đăng nhập lâu; kịch bản mất thiết bị và chiếm đoạt phiên chưa được phân biệt.
Khách hàng dùng ứng dụng tạo mã xác thực nhưng đồng hồ điện thoại lệch nhiều phút; hệ thống xác thực nhiều yếu tố trả lỗi không rõ nguyên nhân và gây tăng yêu cầu hỗ trợ.
Một người dùng mất điện thoại chứa authenticator và không còn recovery code; bộ phận hỗ trợ đang đề xuất tắt MFA theo yêu cầu email mà không có bước xác minh đủ mạnh.
Một ứng dụng cấp nhiều recovery code cho MFA nhưng không ghi nhận việc sử dụng một lần; một mã bị lộ có thể được dùng lặp lại trên nhiều thiết bị.
Tài khoản quản trị chuyển sang thiết bị mới; người dùng yêu cầu cấp lại authenticator key nhưng hệ thống không rà soát các thiết bị đã được ghi nhớ và phiên đang hoạt động.
Một khách đăng nhập bằng Google trước khi đăng ký bằng email mật khẩu; hai hồ sơ trùng email nhưng khác external login ID và nhóm muốn liên kết mà không cho phép chiếm quyền tài khoản.
Sau khi nhà cung cấp OAuth/OIDC thay đổi thông tin email trả về, hệ thống tạo thêm tài khoản mới cho một người dùng cũ; nhóm đang dùng email thay vì định danh ổn định của provider.
Một nhân viên bị thu hồi tài khoản tại nhà cung cấp đăng nhập ngoài nhưng cookie Identity trong ứng dụng vẫn hợp lệ; tổ chức chưa thống nhất cách phản ánh trạng thái danh tính từ hệ thống ngoài.
Một ứng dụng có hai nhà cung cấp đăng nhập ngoài, mỗi nhà cung cấp dùng callback path riêng; sau khi cấu hình proxy ngược, một callback bị trả 404 chỉ trên môi trường production.
Nhóm phát triển tự động liên kết tài khoản ngoài khi email đã được xác thực ở provider; một số provider có claim email_verified không đáng tin cậy hoặc không cung cấp claim đó.
Một công ty mời cộng tác viên qua đường liên kết có hạn sử dụng; người nhận chuyển tiếp thư mời khiến một người khác đăng ký và nhận quyền dự án không thuộc về họ.
Một tài khoản người dùng bị vô hiệu hóa bởi quản trị viên, nhưng SignInManager vẫn cho đăng nhập vì logic mới chỉ cập nhật trường trạng thái mà không thực thi kiểm tra ở nơi xác thực.
Một dự án tạo role Admin, Auditor và Operator qua migration; môi trường staging thiếu một role trong khi production có bản role cũ, làm policy theo role trả kết quả khác nhau.
Nhóm vận hành cho phép sửa tên role trực tiếp trong giao diện quản trị, nhưng ứng dụng kiểm tra tên role bằng chuỗi cứng; một lần đổi tên khiến quyền truy cập biến mất trên toàn hệ thống.
Một tài khoản vừa được thêm role Manager trong cơ sở dữ liệu nhưng cookie đang dùng vẫn mang claims cũ; người dùng phải đăng xuất đăng nhập lại mới truy cập được trang được cấp quyền.
Quản trị viên thu hồi quyền tải dữ liệu từ nhân viên đã nghỉ việc, nhưng các phiên hiện hành và API token đã cấp vẫn chứa vai trò cũ cho đến khi hết hạn.
Một ứng dụng tạo claims quyền thao tác khi đăng nhập dựa trên dữ liệu nhân sự, nhưng phòng ban của nhân viên đổi giữa phiên; dữ liệu claim trở nên lỗi thời trong các quyết định truy cập.
Nhóm sản phẩm muốn cho người dùng mới xem tài nguyên công khai, còn các tính năng giao dịch yêu cầu xác nhận email và MFA; logic hiện dùng một điều kiện IsAuthenticated cho mọi luồng.
Một chức năng hỗ trợ tạm khóa tài khoản của khách hàng, nhưng nhân viên hỗ trợ có thể khóa luôn tài khoản quản trị cấp cao mà không có quy tắc thẩm quyền.
Một nhân viên yêu cầu xóa tài khoản nhưng vẫn là chủ sở hữu của các tài liệu được chia sẻ; quy trình hiện xóa trực tiếp bản ghi Identity và làm lỗi khóa ngoại của dữ liệu nghiệp vụ.
Trong đợt nâng cấp, nhóm quyết định thay trang đăng ký mặc định bằng giao diện riêng; các luồng email confirmation, reset password, external login và MFA chưa có bộ kiểm thử hồi quy.
Một bảng người dùng được phân trang cho quản trị viên và cho phép tìm kiếm theo email; phản hồi API đang trả cả password hash và security stamp vì sử dụng trực tiếp entity IdentityUser.
Một API quản lý hợp đồng dùng [Authorize] để kiểm tra đăng nhập nhưng cho phép người dùng thay contractId trong URL để xem hợp đồng của người khác; nhóm chưa có cơ chế kiểm tra quyền trên từng tài nguyên.
Một controller MVC trả danh sách hóa đơn có lọc theo tenant, còn action tải PDF chỉ kiểm tra role Accountant; một nhân viên có thể đoán ID hóa đơn của tenant khác và tải tài liệu.
Một yêu cầu cấp quyền cho phép trưởng nhóm xem báo cáo của nhân viên trực thuộc, nhưng role Manager ở nhiều chi nhánh không phản ánh quan hệ cấp dưới cụ thể giữa người dùng và báo cáo.
Một endpoint PUT cho phép sửa đơn hàng và kiểm tra chủ sở hữu trước khi cập nhật; ngay sau lần kiểm tra, đơn hàng được chuyển chủ do quy trình khác khiến quyết định truy cập dựa trên dữ liệu cũ.
Một hệ thống dùng policy dựa trên claim CanEditInvoice nhưng quyền còn phụ thuộc hóa đơn chưa khóa; đội lập trình đưa điều kiện trạng thái vào controller khác nhau giữa API và MVC.
Một dịch vụ có API read và write của cùng tài nguyên; nhóm định nghĩa một policy chung kiểm tra role Editor khiến người có quyền xem cũng vô tình được phép sửa dữ liệu nhạy cảm.
Một nhân viên hỗ trợ có quyền xem hồ sơ khách nhưng không được thay trường định danh; endpoint PATCH nhận một JSON object chung và áp dụng mọi trường được gửi mà không kiểm tra quyền theo thuộc tính.
Một API trả HTTP 200 với dữ liệu rỗng cho mọi tình huống thất bại quyền, trong khi frontend cần phân biệt chưa đăng nhập, đã đăng nhập nhưng bị từ chối và tài nguyên thật sự không tồn tại.
Một dashboard Angular gọi API ASP.NET Core qua Bearer token, còn trang MVC dùng cookie; sau khi đặt default authentication scheme, một số endpoint chấp nhận nhầm cookie browser ở đường dành riêng cho API.
Một ứng dụng cấu hình UseAuthorization trước UseAuthentication; route có policy theo claim bị từ chối với tất cả tài khoản dù cookie đã được trình duyệt gửi thành công.
Một dự án áp dụng FallbackPolicy yêu cầu đăng nhập cho mọi endpoint, nhưng thêm màn hình xác nhận email công khai; trang chỉ hoạt động sau khi developer bỏ toàn bộ fallback policy.
Một nhóm gắn AllowAnonymous vào controller để mở trang giới thiệu, sau đó thêm action quản trị nhạy cảm vào cùng controller và tưởng rằng [Authorize] ở cấp action luôn thắng mọi metadata.
Một endpoint Minimal API được gom vào route group yêu cầu role Admin; một route con cần cho phép mọi nhân viên đã đăng nhập nhưng cấu hình metadata chồng lên nhau chưa được kiểm thử.
Một thư viện dùng custom IAuthorizationRequirement để cho phép sửa hồ sơ khi người dùng là owner hoặc delegate; các handler khác nhau ghi kết quả success và failure không nhất quán theo từng trường hợp.
Một hệ thống đánh dấu tài liệu đã bị xóa mềm nhưng authorization handler vẫn cho phép tải file vì chỉ kiểm tra owner ID; bộ lọc truy vấn và logic quyền dùng hai trạng thái tài nguyên khác nhau.
Một nhân viên được thêm vào nhóm dự án sau khi cache quyền đã được tạo; API đọc danh sách tài liệu vẫn trả 403 trong nhiều phút dù hệ thống quản trị đã hiển thị cấp quyền thành công.
Một người vừa bị loại khỏi nhóm dự án vẫn tải được tài liệu từ URL CDN đã cấp trước đó; nhóm phân quyền chỉ kiểm tra endpoint tạo link chứ chưa quản lý thời hạn và khả năng thu hồi URL.
Một API hỗ trợ download nhiều file theo danh sách ID; controller kiểm tra quyền trên file đầu tiên nhưng không kiểm tra lại từng file còn lại trong batch.
Một trang tìm kiếm tài liệu kiểm tra quyền khi người dùng mở chi tiết, nhưng kết quả tìm kiếm vẫn hiển thị tên, email người tạo và metadata bí mật của tài liệu họ không được xem.
Một hệ thống phân quyền theo chi nhánh dùng claim BranchId trong cookie; nhân viên chuyển chi nhánh giữa ngày nhưng truy vấn API vẫn dựa trên claim cũ thay vì quyền hiệu lực hiện tại.
Một tài khoản quản trị hệ thống có thể gán role SuperAdmin cho người khác qua API; endpoint chỉ cần role Admin thông thường và không có kiểm soát quyền cấp quyền cao hơn chính mình.
Một sản phẩm đa tenant dùng một database chứa mọi đơn hàng; truy vấn báo cáo kiểm tra tenant ID ở service chính nhưng job xuất CSV bỏ điều kiện tenant và tạo file có dữ liệu chéo khách hàng.
Một hệ thống có chính sách người dùng chỉ được xem hồ sơ của chính mình, còn cha mẹ được quyền xem hồ sơ trẻ dưới 18 tuổi; nhóm cần xử lý quan hệ giám hộ đã hết hiệu lực.
Một ứng dụng áp dụng resource-based authorization cho yêu cầu sửa tài nguyên, nhưng truy vấn database để lấy tài nguyên xảy ra trước khi chặn request và ghi log có dữ liệu riêng tư.
Một route API hỗ trợ cả tài khoản nội bộ và token máy-máy; policy dựa trên role nhân viên khiến job tự động có quyền rộng nếu tự khai báo role dưới dạng claim.
Một đội phát triển kiểm tra claim scope đọc dữ liệu trong JWT mà không xét audience; token của dịch vụ khác cũng mang scope cùng tên và được chấp nhận ở API tài chính.
Một trang Blazor ẩn nút Delete nếu AuthorizationView cho rằng người dùng thiếu role, nhưng handler phía server vẫn thực thi lệnh xóa khi request được gửi trực tiếp.
Một ứng dụng Blazor WebAssembly lấy quyền user từ state cục bộ để ẩn menu; người dùng chỉnh state trong browser và gọi API, khiến đội sản phẩm phải phân biệt UX gating với kiểm tra bảo mật ở server.
Một Blazor Server circuit giữ AuthenticationState cũ sau khi nhân viên bị khóa tài khoản; component vẫn nhìn thấy dữ liệu và sự kiện tương tác chưa bị kiểm tra lại với server.
Một Razor Page có handler OnPostApproveAsync nằm trong trang chỉ dành cho auditor nhưng chưa có policy riêng cho hành động phê duyệt; người chỉ có quyền xem cũng gửi POST thành công.
Một controller MVC dùng filter tự viết để kiểm tra membership dự án nhưng endpoint Minimal API tương đương không dùng filter đó; cùng thao tác được bảo vệ khác nhau tùy đường truy cập.
Một ứng dụng có endpoint SignalR Hub cho trò chuyện dự án; kết nối được xác thực lúc bắt đầu nhưng phương thức tham gia room chỉ tin room ID do client gửi và không kiểm tra membership.
Một policy yêu cầu tài khoản đã xác thực MFA khi duyệt chi tiền; token của người dùng mang claim MFA từ phiên nhiều ngày trước nhưng thao tác nhạy cảm cần xác thực lại gần thời điểm duyệt.
Một tổ chức định nghĩa quyền theo department và clearance level; chính sách hiện dùng nhiều role tên ghép và phình thành hàng trăm role khi thêm tổ hợp bộ phận.
Một hệ thống dùng tên role viết cứng bằng tiếng Anh trong policy; khi bộ phận quản trị muốn hiển thị tên theo tiếng Việt, nhóm phải quyết định tách tên hiển thị và mã định danh quyền.
Một API cung cấp endpoint export cho hàng chục nghìn bản ghi; việc kiểm tra quyền từng bản ghi làm truy vấn rất chậm và nhóm cần thiết kế lọc dữ liệu theo phạm vi ủy quyền mà vẫn tránh lọt bản ghi.
Một báo cáo hoạt động có thể truy cập qua link share do chủ tài liệu tạo; người tạo link bị thu hồi quyền nhưng link vẫn hoạt động vì hệ thống không xét quyền hiện hành của người cấp.
Một endpoint cho phép chủ doanh nghiệp mời cộng tác viên và chọn các quyền con; người mời có thể chọn quyền họ chưa sở hữu vì backend không so sánh tập quyền được phép ủy quyền.
Một policy dùng IAuthorizationService được gọi trong service xử lý nghiệp vụ; nhóm nhận thấy một số background job không có HttpContext hoặc ClaimsPrincipal nhưng vẫn cần xác định danh tính tác vụ.
Một thiết bị IoT gọi API bằng thông tin xác thực ứng dụng, không có user tương tác; policy hiện chỉ chấp nhận role User, khiến đội backend cân nhắc phân biệt quyền người dùng và quyền workload.
Một dự án lưu dữ liệu phân quyền trong database và dùng AuthorizationHandler phụ thuộc scoped service; tại một số pipeline, handler được tạo từ singleton chứa dữ liệu cũ giữa các request.
Một action hiển thị file ảnh người dùng thuộc vùng public/uploads; nhóm chỉ bảo vệ controller tải ảnh, nhưng static file middleware có thể phát trực tiếp file mà không qua policy.
Một policy cho phép đọc tài liệu nếu người dùng thuộc tổ chức chia sẻ; tổ chức bị xóa hoặc thu hồi chia sẻ giữa lúc tạo URL tải và lúc truy cập file, dẫn đến khoảng trống kiểm soát quyền.
Một hệ thống chuyển từ vai trò đơn giản sang permissions theo tài nguyên; báo cáo kiểm toán cần giải thích vì sao một quyết định 403 xảy ra ở thời điểm cụ thể, nhưng log chỉ ghi chữ Forbidden.
Một cổng MVC dùng cookie xác thực và chấp nhận POST đổi email từ trình duyệt; trang ngoài có thể khiến người dùng đang đăng nhập gửi request thay đổi mà form hiện tại không có cơ chế chống CSRF.
Một ứng dụng cho phép API thay đổi thông tin tài khoản bằng cookie đăng nhập, nhưng API chỉ kiểm tra [Authorize] và không yêu cầu antiforgery token trong request từ browser.
Một nhóm cấu hình authentication cookie với SameSite=Strict cho mọi luồng; người dùng đăng nhập bằng nhà cung cấp OIDC bên ngoài rồi bị mất correlation cookie khi quay về callback của ứng dụng.
Một cổng đăng nhập dùng SameSite=None để hỗ trợ luồng cross-site nhưng quên yêu cầu Secure; trình duyệt hiện đại không lưu cookie và người dùng bị đưa trở lại trang đăng nhập liên tục.
Một ứng dụng chạy sau reverse proxy chấm dứt TLS; server ASP.NET Core nhận request nội bộ HTTP và tạo redirect hoặc cookie với scheme sai, gây lỗi đăng nhập chỉ trên production.
Một giao diện Razor Pages có form đăng xuất dùng liên kết GET; trình thu thập liên kết tự động kích hoạt logout của người dùng dù họ chưa chủ động chọn thoát.
Một hệ thống MVC đặt cookie đăng nhập có thời gian tồn tại ba mươi ngày và không dùng sliding expiration; sau khi người dùng nghỉ việc, trình duyệt cũ vẫn vào được trang riêng cho đến ngày hết hạn.
Một app ngân hàng sử dụng sliding expiration không giới hạn cho phiên cookie; chỉ cần tab nền liên tục request là phiên tồn tại rất lâu mà không cần xác thực lại.
Một hệ thống muốn đăng xuất mọi thiết bị khi bị lộ mật khẩu, nhưng logout hiện chỉ xóa cookie trên trình duyệt đang sử dụng; điện thoại và phiên trên máy khác tiếp tục gọi API.
Một người dùng đã bị khóa tài khoản bởi Identity nhưng bearer access token có hiệu lực một giờ vẫn được API chấp nhận; đội cần đánh giá ranh giới xác thực token và kiểm tra trạng thái tài khoản.
Một SPA lưu access token và refresh token trong localStorage; sau khi một thư viện UI bị chèn script, token bị đọc và dùng để gọi API từ thiết bị khác.
Một ứng dụng phát refresh token dài hạn, nhưng không lưu quan hệ token family hoặc trạng thái sử dụng; cùng một token bị đánh cắp có thể xin nhiều access token trong các lần làm mới.
Một thiết bị phát request refresh token đồng thời từ ba tab; token rotation đánh dấu lần đầu thành công nhưng hai request tiếp theo làm hệ thống hiểu nhầm tài khoản bị đánh cắp.
Một hệ thống chỉ kiểm tra chữ ký JWT mà không kiểm tra issuer và audience; access token hợp lệ của một dịch vụ khác được API nội bộ chấp nhận ngoài dự kiến.
Một API chấp nhận JWT do nhiều đối tác phát hành nhưng cấu hình key selection không gắn đúng issuer; token của nhà cung cấp A đôi khi được diễn giải bằng quyền của nhà cung cấp B.
Một service chấp nhận clock skew rất lớn để tránh lỗi lệch giờ; token đã quá hạn vẫn có thể được sử dụng thêm một khoảng đáng kể trên nhiều máy chủ.
Một nhà cung cấp thay đổi signing key định kỳ, nhưng API cache khóa xác minh quá lâu; sau rotation, một nhóm request mới bị lỗi 401 còn request với key cũ vẫn tiếp tục qua.
Một app dùng claim role trong JWT với tên đường dẫn dài khác so với role claim type mà ASP.NET Core mong đợi; [Authorize(Roles=...)] luôn trả 403 dù payload token có thông tin role.
Một hệ thống lấy quyền từ trường email trong JWT vì provider không gửi user ID ổn định; sau khi người dùng đổi email, token cũ và dữ liệu tài khoản mới bị ghép nhầm.
Một API cần phân biệt token do con người đăng nhập với token client credentials từ dịch vụ tự động; hai loại token có quyền hành động khác nhau nhưng policy hiện dựa vào IsAuthenticated chung.
Một hệ thống dùng nhiều authentication scheme cho cookie, JWT và external provider; sau một refactor, default challenge scheme đổi sang OIDC và request API hết hạn bị redirect HTML thay vì trả 401.
Một login form lưu tham số returnUrl và redirect thẳng sau khi đăng nhập; kẻ tấn công gửi liên kết có URL đích ngoài tổ chức để dẫn người dùng qua trang đăng nhập hợp lệ rồi sang site giả.
Một app MVC có nhiều điểm đăng nhập theo tenant, nhưng returnUrl từ tenant A được chấp nhận trong callback tenant B; người dùng được dẫn sang không gian dữ liệu không đúng tenant.
Một endpoint đổi mật khẩu có kiểm tra cookie Identity nhưng không yêu cầu nhập mật khẩu hiện tại hoặc xác thực tăng cường; một phiên còn mở trên máy dùng chung có thể thay đổi thông tin đăng nhập.
Một service dùng antiforgery token nhưng trang SPA gửi token bằng header không đúng cấu hình server; lỗi 400 chỉ xuất hiện khi browser gửi cookie, trong khi Postman gọi Bearer vẫn hoạt động.
Một ứng dụng frontend và backend đặt ở hai subdomain khác nhau, team bật CORS cho mọi origin với credentials; request từ website ngoài có thể được trình duyệt gửi kèm cookie đăng nhập.
Một hệ thống gọi API cross-origin với cookie nhưng quên cấu hình credentials trên client; developer thêm chính sách AllowAnyOrigin toàn cục dù nguyên nhân nằm ở cách gửi request.
Một đội backend dùng CORS như biện pháp bảo vệ API khỏi truy cập trái phép; kẻ tấn công gọi trực tiếp từ script máy chủ và vẫn nhận dữ liệu do API không kiểm tra quyền tài nguyên.
Hai instance ASP.NET Core chạy sau load balancer dùng khóa Data Protection lưu cục bộ; cookie được tạo ở instance A không giải mã được tại instance B và người dùng đăng xuất ngẫu nhiên.
Một nhóm chuyển ứng dụng Identity sang Kubernetes nhưng không lưu key ring Data Protection bền vững; mỗi lần pod được tạo lại, tất cả cookie đã cấp trước đó không còn dùng được.
Một ứng dụng sử dụng chung Data Protection key ring giữa nhiều service không liên quan; các nhóm chưa thống nhất application isolation và phạm vi có thể giải mã cookie của nhau.
Một dự án thay tên application discriminator của Data Protection trong quá trình đổi đường dẫn host; các phiên cookie hiện hữu không thể được giải mã dù khóa vật lý vẫn còn.
Một cổng nhiều subdomain muốn chia sẻ đăng nhập, nhưng cookie domain và key ring được cấu hình khác nhau; chỉ một số subdomain nhận diện phiên trong khi logout không đồng bộ.
Một nhóm bật chức năng Remember this machine cho MFA và không giới hạn vòng đời thiết bị tin cậy; laptop bị thất lạc vẫn đăng nhập tài khoản quản trị mà không phải xác minh yếu tố thứ hai.
Một lần đăng nhập thông qua OIDC bị lỗi correlation ngay sau khi nâng cấp proxy; developer đề xuất tắt kiểm tra state để cho đăng nhập trở lại, trong khi nguyên nhân có thể từ cookie và callback URL.
Một hệ thống tích hợp OIDC qua authorization code nhưng chưa thống nhất kiểm tra nonce, state và PKCE; chương trình thử nghiệm chạy tốt nhưng kiến trúc chưa có mô hình đe dọa cho redirect callback.
Một dịch vụ nhận access token qua query string để kết nối SignalR; URL đầy đủ bị reverse proxy ghi vào access log và có thể làm lộ token cho nhân viên không liên quan.
Một ứng dụng đăng nhập cho nhiều tab và muốn hiển thị trạng thái logout ngay trên mọi tab; sau khi signout ở tab đầu, các tab khác vẫn hiện hồ sơ cá nhân trong bộ nhớ client.
Một hệ thống thực hiện logout ở ASP.NET Core nhưng phiên đăng nhập tại nhà cung cấp OIDC vẫn còn; khi truy cập lại, người dùng được đăng nhập tự động mà tưởng rằng đã thoát mọi nơi.
Một ứng dụng hiện thông báo lỗi đăng nhập kèm đường dẫn exception đầy đủ và các claim nhận từ Identity provider; log tập trung đang thu cả token lẫn dữ liệu nhận dạng người dùng.
Một tính năng yêu cầu xác minh lại danh tính trước khi xem số tài khoản đầy đủ, nhưng server chỉ dựa vào thời điểm cookie được tạo từ hôm trước; thiết kế chưa có dấu mốc reauthentication gần nhất.
Một hệ thống có nhiều client mobile ngoại tuyến dài ngày; khi truy cập trở lại, refresh token cũ bị thu hồi và UI lặp retry không ngừng, tạo thêm tải cho endpoint xác thực.
Một ứng dụng bảo vệ API nội bộ bằng JWT nhưng để khóa ký trong appsettings của source repository; nhiều môi trường triển khai dùng cùng khóa và quy trình rotation chưa được kiểm soát.
Một cửa hàng trực tuyến cho khách duy trì giỏ hàng ẩn danh rồi đăng nhập để thanh toán; quá trình chuyển phiên giữ lại session identifier cũ và đội bảo mật muốn đánh giá rủi ro chiếm phiên.
Một ứng dụng có quy trình đăng nhập qua hai hostname public khác nhau; forwarded headers từ proxy không được giới hạn nguồn tin cậy và callback URL đôi khi lấy Host header do client gửi.
Một trang Blazor Server hiển thị thông tin người dùng từ AuthenticationStateProvider, nhưng circuit còn tồn tại sau khi role bị thu hồi; các event handler vẫn nhận lệnh thao tác không kiểm tra lại quyền tài nguyên.
Một ứng dụng Blazor WebAssembly hiển thị tên và role dựa trên claims phía client, rồi gửi yêu cầu xóa dữ liệu tới API; nhóm QA mới chỉ kiểm thử việc ẩn nút theo role mà chưa gọi endpoint trực tiếp.
Một trang Blazor kết hợp prerender và tương tác sau kết nối; thành phần hiển thị quyền của user chưa có trạng thái xác thực ở lần render server, sau đó nháy nội dung nhạy cảm khi client khởi tạo.
Một cổng Razor Pages dùng handler OnPostDeleteUserAsync nhưng chỉ áp policy chung cho GET trang quản trị; khi có nhiều handler khác quyền, nhóm chưa có cách tổ chức kiểm soát chi tiết.
Một action MVC dành cho nhân viên hỗ trợ tải tệp xuất thông tin cá nhân; tên đường dẫn chứa user ID và cache trung gian vô tình lưu nội dung giữa những người đăng nhập.
Một ứng dụng dùng endpoint kết xuất hồ sơ cá nhân theo account ID; sau khi người dùng bị khóa, background export vẫn tạo tệp và gửi link tới email cũ mà không xác minh người nhận.
Một hệ thống Identity quản lý một tài khoản cho nhiều tenant, trong đó cùng người giữ role Admin ở tenant A và Viewer ở tenant B; cookie hiện mang một claim role tổng quát không có ngữ cảnh tenant.
Một nhân viên chuyển đổi tenant bằng dropdown trên trang Blazor; frontend đổi tenant ID nhưng server vẫn sử dụng tenant lấy từ claim cũ, tạo dữ liệu tổng hợp từ hai tổ chức trong cùng giao diện.
Một ứng dụng dùng global query filter theo tenant trên DbContext nhưng một câu lệnh SQL thô trong báo cáo không áp filter; kiểm thử phân quyền API vẫn pass trong các action thông thường.
Một doanh nghiệp có dữ liệu nhân sự và khách hàng trong cùng bảng user Identity; nhóm dự định cho tất cả người có role Support truy cập hồ sơ nhưng quy định nội bộ yêu cầu tách phạm vi dữ liệu cá nhân.
Một endpoint đọc hồ sơ cho phép user truy cập chính mình, còn nhân viên an ninh được xem khi có ticket hợp lệ; hệ thống chưa lưu căn cứ truy cập và mã ticket trong audit trail.
Một quản trị viên dùng chức năng impersonate để tái hiện lỗi của khách hàng; nhật ký chỉ ghi danh tính khách bị giả lập nên không thể truy ai thực sự thực hiện thao tác.
Một ứng dụng bổ sung chức năng hỗ trợ tạm thời cho quản trị viên trong 30 phút, nhưng quyền nâng cao không tự hết hiệu lực trên cookie đã phát khi thời gian được cấp kết thúc.
Một tổ chức yêu cầu mỗi lần xuất dữ liệu nhạy cảm phải có bước phê duyệt hai người; role Admin hiện cho phép cùng một người yêu cầu, phê duyệt và tải file trong một phiên.
Một nhân viên từng được truy cập dữ liệu người dùng theo dự án cũ; sau khi dự án kết thúc, nhóm quản lý không có đợt rà soát định kỳ các role và permission đã cấp.
Một hệ thống cấp quyền quản trị bằng claims do nhân viên hỗ trợ nhập vào form; endpoint lưu claims không xác minh danh sách loại quyền hợp lệ nên một giá trị mới có thể vượt quyền.
Một ứng dụng muốn lưu thông tin consent marketing trong bảng IdentityUser; người dùng rút consent nhưng các service tiếp tục xử lý dựa trên dữ liệu cache từ lần đăng nhập trước.
Một cổng khách hàng nhận yêu cầu xuất toàn bộ dữ liệu cá nhân; hồ sơ nằm ở Identity, lịch sử đơn hàng, file đính kèm và audit log, nhưng quy trình xuất chưa có cách đối chiếu đủ nguồn.
Một người yêu cầu xóa dữ liệu cá nhân sau khi đóng tài khoản; một số bản ghi phải lưu vì nghĩa vụ pháp lý còn logs và backups đang chứa dữ liệu định danh chưa có thời hạn giữ.
Một dự án ẩn email và số điện thoại trong giao diện quản trị nhưng log lỗi ứng dụng ghi nguyên request body khi thao tác thất bại, khiến dữ liệu cá nhân xuất hiện ở hệ thống giám sát.
Một nhóm dùng email làm khóa liên kết các hệ thống; người dùng đổi email và việc đồng bộ bất đồng bộ làm bản ghi ở service thanh toán bị gán sang một tài khoản mới.
Một ứng dụng xác thực OTP qua SMS nhưng gửi mã và số điện thoại vào telemetry đầy đủ; nhân viên trực hệ thống có quyền xem log không tương xứng với mức nhạy cảm của OTP.
Một hệ thống lưu external access token của nhà cung cấp trong bảng IdentityUserLogins mở rộng; quyền truy cập database và chính sách mã hóa khi lưu chưa được rà soát.
Một nhóm xác minh tài khoản bằng đường link gửi email qua dịch vụ ngoài; link đầy đủ có token xuất hiện trong analytics URL và trong referrer khi người dùng bấm liên kết sang website khác.
Một quản trị viên có quyền reset MFA cho người dùng, nhưng quy trình hiện chỉ cần biết username và số điện thoại ghi trong hồ sơ; bộ phận bảo mật muốn phân tích rủi ro social engineering.
Một công ty sử dụng đăng nhập một lần cho nhân viên và tài khoản cục bộ dự phòng; khi identity provider gặp sự cố, nhóm chưa quy định ai được dùng tài khoản dự phòng và cách kiểm toán truy cập.
Một ứng dụng có cổng quản trị chạy trên subdomain riêng, còn tài khoản người dùng dùng chung Identity store; cookie admin và cookie khách hàng không được phân biệt rõ phạm vi và chính sách bảo vệ.
Một ứng dụng dùng Identity nhưng các API cấp quyền trên bearer token riêng; hệ thống ghi thành công tạo user nhưng một service phụ tải role cache chậm khiến yêu cầu đầu tiên bị từ chối ngẫu nhiên.
Một dự án cần deploy migration thêm index duy nhất cho normalized email; cơ sở dữ liệu production chứa nhiều bản ghi trùng đã tồn tại nên migration dừng giữa ca phát hành.
Một team thay đổi chính sách role và triển khai API mới trước khi cập nhật dữ liệu quyền cũ; hàng nghìn tài khoản được xác thực nhưng không đáp ứng policy do claims chưa được di trú.
Một hệ thống nhiều instance liên tục tạo và thu hồi refresh token; hai request đồng thời cập nhật trạng thái token không có kiểm soát concurrency, khiến một token cũ còn được chấp nhận.
Một đội áp dụng rate limiting cho login, reset password và gửi mã MFA; các endpoint đằng sau proxy dùng IP của load balancer nên nhiều khách hợp lệ bị chặn chung một ngưỡng.
Một tổ chức yêu cầu xác thực lại khi thay thông tin ngân hàng nhận tiền; ứng dụng chỉ kiểm tra login cookie còn hiệu lực nên một tab bỏ quên có thể phê duyệt thay đổi quan trọng.
Một tester đăng nhập cùng tài khoản từ hai trình duyệt rồi lần lượt đổi mật khẩu và thu hồi role; test tự động chưa kiểm tra trạng thái cookie, JWT và refresh token ở phiên còn lại.
Một dashboard bảo mật chỉ đếm số lần đăng nhập thất bại tổng thể; đợt tấn công password spraying phân tán trên nhiều IP không được phát hiện vì thiếu phân tích theo tài khoản và mẫu hành vi.
Một người dùng có hàng trăm failed login do bot thử mật khẩu; tài khoản bị khóa lặp lại dù người thật đã đổi mật khẩu, khiến tổ chức cần đánh giá cân bằng bảo vệ và khả năng sử dụng.
Một ứng dụng ghi audit sự kiện login, đổi role và xuất dữ liệu nhưng không gắn correlation ID; điều tra viên không thể nối quyết định cấp quyền với request tải dữ liệu về sau.
Một nhóm bảo mật phát hiện thời điểm và lý do từ chối quyền không được ghi log, còn log ứng dụng chứa toàn bộ claim và token; chính sách quan sát hiện vừa thiếu dấu vết vừa thừa dữ liệu nhạy cảm.
Một website thương mại có quy trình kết nối tài khoản Google với tài khoản mật khẩu; kịch bản kiểm thử chỉ dùng tài khoản mới, chưa bao phủ việc đăng nhập hai đường đồng thời và hủy liên kết.
Một trang Razor cho phép đổi mật khẩu trong khi request tạo phiên mới từ tab khác đến cùng lúc; hệ thống chưa có test xác định token, cookie và security stamp còn hợp lệ ra sao.
Một dịch vụ chịu yêu cầu phục hồi truy cập khi email chủ tài khoản bị mất; nhân viên hỗ trợ đang xác nhận qua lịch sử mua hàng, nhưng bộ phận gian lận cảnh báo dữ liệu đó có thể dễ bị lộ.
Một nhóm muốn triển khai passkey/WebAuthn cạnh đăng nhập mật khẩu hiện tại; mô hình tài khoản và khôi phục chưa xử lý trường hợp mất mọi thiết bị và mối liên kết giữa credential với user.
Một doanh nghiệp đổi giải pháp Identity provider theo từng giai đoạn; cả tài khoản cũ và mới cùng tồn tại, nhưng id người dùng ở token mới có thể bị nhầm với id cũ khi đồng bộ hồ sơ.
Một ứng dụng dùng hàng chục policy và authorization handler; sau một refactor, một nhánh API được gắn AllowAnonymous ngoài ý muốn, trong khi các bài test chỉ kiểm tra response 200 của tài khoản hợp lệ.
Một hội đồng phát hành yêu cầu chứng minh quyền theo role, ownership, tenant, trạng thái tài khoản và MFA trên API, MVC, Razor Pages và Blazor; bộ test hiện chỉ chạy happy path của login.
Một đội nâng cấp ASP.NET Core Identity và middleware xác thực, nhưng pipeline release chỉ có unit test service; bản staging cho thấy cookie không đọc được và 403 tăng sau thay đổi cấu hình.
Một cơ quan cần kiểm toán mọi quyết định truy cập tài nguyên nhạy cảm qua nhiều dịch vụ; các hệ thống log actor, subject, resource và policy version theo cách khác nhau nên không thể tái tạo hành trình.
