Với route MVC `{controller=Home}/{action=Index}/{id?}`, URL `/Orders/Details/7` khớp đích nào?
A. OrdersController.Details, id = 7
B. OrdersController.Index với id bằng 7
C. HomeController.Details với id bằng 7
D. OrdersController.Create với id bằng 7
Đáp án đúng: A

Trong MVC, người dùng mở biểu mẫu tạo sản phẩm bằng GET; action nào phù hợp cho bước này?
A. Action [HttpPost] Create ghi bản ghi mới
B. Action [HttpDelete] Create trả về danh sách
C. Action GET Create trả về View biểu mẫu
D. Action [HttpPut] Create cập nhật sản phẩm
Đáp án đúng: C

Sau khi người dùng POST biểu mẫu sai dữ liệu, MVC nên phản hồi thế nào để giữ giá trị nhập và hiện lỗi?
A. Trả lại View với model và ModelState hiện tại
B. Redirect về GET và xóa mọi lỗi trong ModelState
C. Lưu dữ liệu lỗi rồi trả RedirectToAction
D. Chuyển người dùng tới trang lỗi 500 mặc định
Đáp án đúng: A

Trong file Razor MVC `.cshtml`, chỉ thị `@model ProductViewModel` dùng để làm gì?
A. Khai báo URL GET mặc định cho controller
B. Khai báo kiểu dữ liệu cho Model của view
C. Đăng ký toàn bộ service vào DI container
D. Chỉ định middleware thực thi trước action
Đáp án đúng: B

Trong form Razor, `input asp-for="Email"` mang lợi ích chính nào cho model binding?
A. Tự đổi mọi dữ liệu đầu vào thành JSON body
B. Tự gửi POST sau mỗi lần thay đổi giá trị
C. Bỏ qua validation được định nghĩa trên model
D. Sinh thuộc tính name khớp với trường Email
Đáp án đúng: D

Biểu mẫu có lỗi ở riêng trường Email; Tag Helper nào hiển thị thông báo cạnh trường đó?
A. Dùng div với asp-validation-summary="All"
B. Dùng form với asp-action="Create"
C. Dùng span với asp-validation-for="Email"
D. Dùng input với asp-route-id="Email"
Đáp án đúng: C

Biểu mẫu có `[Required]` trên tên khách; kiểm tra quyết định có lưu dữ liệu ở server dựa vào đâu?
A. Chỉ đọc thuộc tính required trong HTML form
B. Chỉ kiểm tra sự kiện blur ở trình duyệt
C. Chỉ đếm số input mà trình duyệt đã gửi
D. Đọc ModelState.IsValid sau khi model binding
Đáp án đúng: D

Trong Razor Pages, handler mặc định nào xử lý POST biểu mẫu tới đúng trang hiện tại?
A. Phương thức OnPost hoặc OnPostAsync của PageModel
B. Phương thức OnGet hoặc OnGetAsync của PageModel
C. Phương thức Index của controller bất kỳ
D. Phương thức Configure của Program khi khởi động
Đáp án đúng: A

Một form Razor Pages cần gọi handler `OnPostApprove`; thuộc tính Tag Helper nào định tuyến chính xác?
A. Đặt asp-controller="Approve" trên form
B. Đặt asp-route-id="Approve" trên form
C. Đặt asp-validation-for="Approve" trên form
D. Đặt asp-page-handler="Approve" trên form
Đáp án đúng: D

Trong Razor Pages, thuộc tính của PageModel cần tự nhận dữ liệu POST từ form; cách cấu hình nào phù hợp?
A. Gắn [FromServices] vào thuộc tính cần nhận
B. Gắn [ViewComponent] vào thuộc tính cần nhận
C. Gắn [BindProperty] vào thuộc tính cần nhận
D. Gắn [Authorize] vào thuộc tính cần nhận
Đáp án đúng: C

Một Razor Page muốn bind một thuộc tính từ query string của GET; `[BindProperty]` cần thay đổi gì?
A. Bật SupportsGet = true trong BindProperty
B. Đặt HttpPost = true cho thuộc tính đó
C. Đặt Validate = false cho thuộc tính đó
D. Đặt Required = false cho thuộc tính đó
Đáp án đúng: A

Nhiều MVC view cần dùng `@using` và đăng ký Tag Helpers; nên đặt cấu hình chung ở đâu?
A. Trong _ViewStart.cshtml chỉ để chọn layout
B. Trong _Layout.cshtml tại khu vực RenderBody
C. Đặt trong file _ViewImports.cshtml
D. Trong wwwroot/index.html của thư mục tĩnh
Đáp án đúng: C

Nhiều view MVC dùng chung bố cục trang; file nào thường xác lập thuộc tính Layout cho chúng?
A. Dùng _ViewStart.cshtml để đặt Layout chung
B. Dùng _ViewImports.cshtml để chọn layout động
C. Dùng _ValidationScriptsPartial để đặt layout
D. Dùng appsettings.json để viết khung HTML
Đáp án đúng: A

Trong `_Layout.cshtml`, lời gọi nào chèn nội dung chính của view đang được kết xuất?
A. Dùng @RenderSection() không truyền tên section
B. Dùng @Html.Raw() để kết xuất toàn trang con
C. Dùng @RenderBody() tại vị trí nội dung chính
D. Dùng @Url.Action() để kết xuất HTML của view
Đáp án đúng: C

Layout có vùng Scripts mà chỉ vài view cung cấp; cách khai báo nào tránh lỗi với view không có section?
A. Dùng RenderSection("Scripts", required: true)
B. Dùng RenderBody("Scripts", required: false)
C. Dùng RenderSection("Scripts", required: false)
D. Dùng RenderPartial("Scripts", required: true)
Đáp án đúng: C

Một khối HTML hiển thị địa chỉ khách, không tự truy vấn dữ liệu, được dùng lại trong nhiều view; nên chọn gì?
A. Partial view nhận model cần hiển thị từ cha
B. View component tự gọi service ở mỗi lần render
C. Controller action mới trả một trang đầy đủ
D. Middleware ghi HTML trước mọi request MVC
Đáp án đúng: A

Widget giỏ hàng dùng chung cần gọi service để lấy số món và render tại nhiều trang; nên dùng gì?
A. Partial view chỉ nhận HTML đã dựng sẵn
B. View component có logic lấy dữ liệu độc lập
C. Tag Helper chỉ kiểm tra route hiện tại
D. Action filter chỉ chuyển trạng thái ModelState
Đáp án đúng: B

Một bình luận do người dùng nhập có ký tự HTML; cách nào giúp Razor chống XSS khi hiển thị bình thường?
A. Dùng Html.Raw(Model.Comment) để hiện nguyên bản
B. Nối bình luận vào chuỗi HTML rồi trả Content
C. Dùng @Model.Comment để Razor mã hóa HTML
D. Tắt HTML encoding cho các trường từ người dùng
Đáp án đúng: C

Trong Razor view, một liên kết cần trỏ tới `Details` của `OrdersController`; Tag Helper nào phù hợp?
A. Dùng asp-for và asp-validation-for trên thẻ a
B. Dùng asp-controller và asp-action trên thẻ a
C. Dùng asp-page-handler và asp-items trên thẻ a
D. Dùng asp-append-version và asp-src trên thẻ a
Đáp án đúng: B

Sau khi POST tạo đơn thành công, MVC nên đáp ứng thế nào để người dùng refresh không gửi lại form?
A. RedirectToAction sang GET xem đơn vừa tạo
B. Trả View ngay trong POST mà giữ nguyên URL
C. Gọi lại POST nội bộ rồi trả HTML hoàn tất
D. Để trình duyệt tự gửi form khi tải lại trang
Đáp án đúng: A

Cần hiển thị thông báo thành công sau POST rồi redirect sang GET; cơ chế nào hợp với dữ liệu dùng một lần?
A. Ghi thông báo vào ViewBag của POST ban đầu
B. Ghi thông báo vào TempData trước redirect
C. Ghi thông báo vào ViewData của POST ban đầu
D. Ghi thông báo vào ModelState của GET sau đó
Đáp án đúng: B

Form sửa khách hàng chỉ cho đổi tên và số điện thoại; làm gì để tránh overposting trường IsAdmin?
A. Bind trực tiếp entity rồi chỉ ẩn input IsAdmin
B. Dùng ViewModel chỉ chứa trường được sửa
C. Nhận entity từ POST rồi tin mọi trường người gửi
D. Đọc toàn bộ request body và ánh xạ mọi property
Đáp án đúng: B

Form POST cần chống CSRF ở máy chủ; kết hợp nào phù hợp với MVC và Razor?
A. Dùng thuộc tính [AllowAnonymous] ở action POST
B. Chỉ kiểm tra header Origin khi kết xuất GET
C. Chỉ dùng [ResponseCache] để vô hiệu hóa cache
D. Dùng antiforgery token cùng xác minh khi POST
Đáp án đúng: D

Form upload ảnh cần nhận `IFormFile` ở action; thuộc tính HTML form nào hỗ trợ truyền tệp?
A. Dùng enctype="application/json" cho form
B. Dùng enctype="text/plain" cho form
C. Dùng enctype="multipart/form-data" cho form
D. Dùng method="get" với body nhiều phần
Đáp án đúng: C

Danh sách dòng hóa đơn trong model có phần tử Quantity; tên input nào khớp binder cho phần tử đầu tiên?
A. Dùng Items.Quantity trong thuộc tính name
B. Dùng Items.Quantity[0] trong thuộc tính name
C. Dùng Items[0].Quantity trong thuộc tính name
D. Dùng Items_0_Quantity trong thuộc tính name
Đáp án đúng: C

Controller nhận POST model hợp lệ nhưng thiếu một trường cần kiểm tra nghiệp vụ; cách thêm lỗi trước khi trả view là gì?
A. Gọi ModelState.Clear rồi lưu luôn dữ liệu
B. Gọi RedirectToAction rồi thêm lỗi vào ViewBag
C. Gọi ModelState.Remove rồi trả kết quả thành công
D. Gọi ModelState.AddModelError rồi trả View
Đáp án đúng: D

Một Razor Page ở `/Orders/Edit` xử lý POST thành công và cần về `/Orders/Details` với id; nên trả gì?
A. RedirectToAction("Details") không kèm controller
B. Page() rồi đổi URL thông qua ViewData
C. Content("/Orders/Details") cho trình duyệt
D. RedirectToPage("/Orders/Details", new { id })
Đáp án đúng: D

Trang `/Products/Details/8` cần bind `id` từ đoạn URL vào OnGet(int id); trong Razor Pages khai báo route bằng gì?
A. Dùng @model "{id:int}" ở đầu trang Razor
B. Dùng @page "{id:int}" ở đầu trang Razor
C. Dùng @inject "{id:int}" ở đầu trang Razor
D. Dùng @section "{id:int}" ở đầu trang Razor
Đáp án đúng: B

Trong MVC Areas, liên kết từ giao diện thường tới action của khu Admin nên khai báo Tag Helper nào?
A. Thêm asp-fragment="Admin" vào đường dẫn
B. Thêm asp-page-handler="Admin" vào đường dẫn
C. Thêm asp-validation-for="Admin" vào thẻ a
D. Thêm asp-area="Admin" cùng action/controller
Đáp án đúng: D

Controller cần lấy đơn hàng qua service có thể giả lập khi kiểm thử; nên cung cấp service theo cách nào?
A. Inject service qua constructor controller
B. Tạo service mới bằng new trong mỗi action
C. Đọc service qua biến static trong Razor view
D. Khởi tạo service từ session của trình duyệt
Đáp án đúng: A

Action MVC lấy danh sách qua EF Core trong yêu cầu web; cách tránh chặn luồng khi chờ I/O là gì?
A. Gọi ToListAsync().Result ngay trong action
B. Dùng await ToListAsync cho truy vấn EF Core
C. Gọi Thread.Sleep sau khi chạy truy vấn SQL
D. Dùng vòng lặp bận chờ dữ liệu trả về
Đáp án đúng: B

Chỉ người có role Admin được truy cập action quản trị; thuộc tính nào thể hiện kiểm tra quyền ở server?
A. Gắn [AllowAnonymous] vào action quản trị
B. Gắn [ResponseCache] vào action quản trị
C. Gắn [ValidateAntiForgeryToken] vào GET
D. Dùng [Authorize(Roles="Admin")] tại action
Đáp án đúng: D

Sau đăng nhập, ứng dụng nhận returnUrl từ query; làm gì trước khi chuyển hướng để tránh open redirect?
A. Gọi Redirect(returnUrl) không kiểm tra địa chỉ
B. Kiểm tra URL cục bộ trước khi LocalRedirect
C. Chỉ kiểm tra URL có dấu gạch chéo ở đầu
D. Luôn dùng RedirectPermanent với returnUrl
Đáp án đúng: B

Form đăng nhập MVC sử dụng `method="post"`; Form Tag Helper mặc định hỗ trợ thêm gì để bảo vệ yêu cầu?
A. Tự xác thực password với hệ thống Identity
B. Tự cấp token truy cập API sau khi gửi form
C. Tự thêm role người dùng vào cookie phiên
D. Sinh trường antiforgery token trong form POST
Đáp án đúng: D

Màn hình sửa hồ sơ cần hiển thị nhãn tương ứng với input; Tag Helper nào kết nối nhãn với property của model?
A. Dùng label asp-action="DisplayName" cùng input
B. Dùng label asp-for="DisplayName" cùng input
C. Dùng label asp-page="DisplayName" cùng input
D. Dùng label asp-route="DisplayName" cùng input
Đáp án đúng: B

Action tìm sản phẩm theo id không có kết quả; HTTP response nào thể hiện đúng tài nguyên không tồn tại?
A. Trả Ok() cùng model null cho mọi trường hợp
B. Trả Redirect() tới action tạo sản phẩm
C. Trả NotFound() thay vì View chi tiết rỗng
D. Trả StatusCode(500) khi không tìm thấy id
Đáp án đúng: C

Trong unit test MVC controller có service giả, cần xác nhận action trả view đúng model; nên kiểm tra gì?
A. Kiểm tra kích thước bundle JavaScript lúc build
B. Kiểm tra header của máy chủ production thật
C. Kiểm tra số file trong thư mục wwwroot
D. Kiểm tra ViewResult và Model được trả về
Đáp án đúng: D

Muốn kiểm tra toàn luồng GET form, POST sai và redirect sau POST đúng qua HTTP; công cụ kiểm thử nào phù hợp?
A. Dùng WebApplicationFactory với HTTP test client
B. Chỉ gọi trực tiếp method controller trong unit test
C. Chỉ kiểm tra class ViewModel bằng reflection
D. Chỉ gọi hàm HTML encode ở Razor view
Đáp án đúng: A

Form có lỗi nhiều trường, cần danh sách lỗi ở đầu trang thay vì từng trường; Tag Helper nào đúng?
A. Dùng asp-validation-for="All" trên mỗi input
B. Đặt asp-validation-summary="All" ở vùng lỗi
C. Dùng asp-controller="All" trên vùng tổng
D. Dùng asp-page-handler="All" trên vùng tổng
Đáp án đúng: B

Ứng dụng ASP.NET Core phục vụ cả MVC conventional routes và Razor Pages; cần đăng ký endpoint tương ứng bằng gì?
A. Dùng MapControllerRoute và MapRazorPages
B. Chỉ MapGet cho mọi controller và Razor Page
C. Chỉ UseStaticFiles cho trang và action MVC
D. Chỉ MapFallbackToFile cho mọi action và page
Đáp án đúng: A
