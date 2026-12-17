Một trang quản lý đơn hàng chỉ cần tải khi người dùng mở tính năng; cách nào giảm kích thước bundle khởi đầu?
A. Import mọi màn hình vào entry point ứng dụng
B. Khởi tạo sẵn mọi component ở màn hình chính
C. Dùng loadComponent để lazy load tính năng
D. Dùng window.location để tải lại trang khi chọn
Đáp án đúng: C

Ứng dụng có layout chung và các màn hình chi tiết là route con; vị trí nội dung con nên được hiển thị ở đâu?
A. Trong router-outlet duy nhất của một service
B. Đặt router-outlet trong component layout cha
C. Trong interceptor xử lý trạng thái điều hướng
D. Trong resolver chạy sau khi route đã bị hủy
Đáp án đúng: B

Với URL /orders/42?tab=history, Angular Router nên lấy định danh 42 bằng nguồn nào?
A. Đọc id qua ActivatedRoute.paramMap của path
B. ActivatedRoute.queryParamMap theo khóa tab
C. Router.events theo sự kiện NavigationEnd
D. HttpParams theo chuỗi body của request
Đáp án đúng: A

Người chưa đăng nhập truy cập /admin và cần được chuyển tới /login trước khi vào trang; cơ chế phía client nào phù hợp?
A. HttpInterceptor đổi route sau khi response hoàn tất
B. Route resolver trả dữ liệu menu của người dùng
C. CanDeactivate guard kiểm tra khi rời trang hiện tại
D. CanActivate guard trả UrlTree tới route đăng nhập
Đáp án đúng: D

Hai tính năng dùng cùng mẫu URL nhưng chỉ một tính năng bật cho tài khoản; Router nên xét điều kiện chọn route bằng gì?
A. MatDialogRef quyết định route nào được chọn
B. CanDeactivate guard quyết định khi rời màn hình
C. HttpInterceptor quyết định route có được khớp
D. CanMatch guard quyết định route nào được khớp
Đáp án đúng: D

Một trang chi tiết phải có dữ liệu nền tảng trước khi route được kích hoạt; cấu hình nào dùng đúng vai trò của Router?
A. Route title tự tải danh sách từ HttpClient
B. CanDeactivate tự lấy thông tin của trang mới
C. Route resolver nạp dữ liệu trước kích hoạt
D. RouterLinkActive nạp dữ liệu trước khi render
Đáp án đúng: C

Khi đổi từ /orders/42 sang chi tiết đơn 43, cách điều hướng nào giữ ứng dụng hoạt động theo Angular Router?
A. Ghi lại window.location.href cho mọi lần chuyển
B. Tải HTML route mới bằng một yêu cầu HttpClient
C. Đổi chuỗi URL mà không phát sự kiện điều hướng
D. Gọi router.navigate với các path segment mới
Đáp án đúng: D

Trong thanh menu nhiều route, chỉ mục đang chọn cần tự đổi theo URL; cơ chế nào phù hợp?
A. Dùng HttpInterceptor để xác định mục menu active
B. Dùng routerLinkActive để phản ánh route đang khớp
C. Dùng AsyncValidator để kiểm tra đường dẫn hiện tại
D. Dùng ContentChild để đồng bộ URL với menu
Đáp án đúng: B

Khi gọi HttpClient.get() hai lần subscribe vào cùng một Observable chưa chia sẻ, điều gì thường xảy ra?
A. Mỗi subscription khởi tạo một HTTP request
B. HttpClient chỉ phát request ở lần gọi get đầu tiên
C. Mọi subscription tự dùng một response cache toàn cục
D. Observable chỉ chạy khi component được hủy
Đáp án đúng: A

API trả mã 404 và giao diện cần trạng thái not-found riêng; RxJS nên xử lý lỗi tại đâu?
A. Dùng finalize chuyển status code sang dữ liệu hợp lệ
B. Dùng tap ngăn mọi lỗi thoát khỏi observable chain
C. Dùng shareReplay coi lỗi là danh sách đã tải xong
D. Dùng catchError ánh xạ lỗi sang UiState thích hợp
Đáp án đúng: D

Ứng dụng cần thêm access token vào các request API; cách làm nào không sửa trực tiếp HttpRequest bất biến?
A. Interceptor gán trực tiếp thuộc tính headers gốc
B. Clone HttpRequest rồi thêm header token
C. Component ghi token vào cấu hình của mọi routerLink
D. Resolver thay token bằng tham số đường dẫn public
Đáp án đúng: B

Nhiều request cùng nhận 401 do token vừa hết hạn; cách xử lý nào tránh gọi refresh token nhiều lần song song?
A. Chạy một lần refresh riêng cho mọi request bị lỗi
B. Retry request mãi với token đã hết hiệu lực
C. Dùng một luồng refresh chung rồi retry request
D. Bỏ mọi response 401 rồi giữ dữ liệu cũ trong UI
Đáp án đúng: C

Ô tìm kiếm gọi API khi gõ liên tục; toán tử RxJS nào tránh kết quả truy vấn cũ ghi đè truy vấn mới?
A. concatMap giữ tất cả truy vấn theo hàng đợi
B. switchMap chuyển sang truy vấn mới, hủy lượt trước
C. exhaustMap bỏ truy vấn mới khi truy vấn cũ đang chạy
D. mergeMap chạy đồng thời mọi truy vấn và nhận hết
Đáp án đúng: B

API GET gặp lỗi mạng tạm thời; chiến lược retry nào phù hợp mà không tạo luồng request vô hạn?
A. Retry GET có giới hạn lần và tăng thời gian chờ
B. Lặp POST tạo đơn mới mỗi khi nhận lỗi mạng tạm
C. Retry vô thời hạn mọi response 400 và 403
D. Tạo thêm subscription mỗi khi timeout để tăng tốc
Đáp án đúng: A

Bộ lọc danh sách cần gửi page, sort và status trên URL truy vấn; HttpClient nên biểu diễn chúng bằng gì?
A. Ghép chuỗi query thủ công vào request body
B. Đưa tham số lọc vào request header Authorization
C. Dùng HttpParams tạo query parameters có encode
D. Đổi các tham số lọc thành router path mặc định
Đáp án đúng: C

Form đăng ký có nhiều điều kiện phụ thuộc và cần unit test quy tắc nhập; lựa chọn nào hợp lý?
A. Chỉ dùng hai chiều ngModel trong từng template
B. Reactive Forms với FormGroup và validators
C. Chỉ dùng thuộc tính disabled trên mọi input
D. Đưa toàn bộ kiểm tra vào lớp CSS của form
Đáp án đúng: B

Ô email cần báo lỗi khi bỏ trống hoặc sai cú pháp trước khi gửi; validator đồng bộ nào phù hợp?
A. Kết hợp Validators.min và Validators.max
B. Kết hợp Validators.minLength và Validators.max
C. Kết hợp Validators.nullValidator và Validators.min
D. Kết hợp Validators.required và Validators.email
Đáp án đúng: D

Tên người dùng cần kiểm tra trùng với server sau khi nhập; cách tổ chức nào đúng cho validation bất đồng bộ?
A. Http interceptor ghi lỗi trực tiếp lên DOM của input
B. Sync validator chỉ so độ dài tên với một ngưỡng
C. Route guard điều hướng mỗi khi tên nhập thay đổi
D. Async validator trả lỗi hoặc null từ lời gọi API
Đáp án đúng: D

Hai trường mật khẩu và xác nhận phải bằng nhau; validator nên được gắn ở cấp nào?
A. Validator required riêng cho mỗi FormControl
B. Validator FormGroup so khớp giá trị hai trường
C. Validator email trên trường xác nhận mật khẩu
D. Validator minLength ở trường tên người dùng
Đáp án đúng: B

Form hóa đơn cho phép thêm và xóa nhiều dòng sản phẩm cùng cấu trúc; mô hình nào phù hợp?
A. FormControl duy nhất chứa toàn bộ HTML của bảng
B. Router outlet lặp theo số dòng hóa đơn đang có
C. FormArray chứa các FormGroup của từng dòng
D. MatPaginator tự lưu giá trị của mọi dòng form
Đáp án đúng: C

Trường mã nhân viên đang disabled nhưng vẫn cần trong payload gửi đi; đọc dữ liệu Reactive Form bằng gì?
A. Đọc form.value để tự gồm mọi control disabled
B. Đọc control.errors để lấy mã của control
C. Đọc form.status để truy xuất giá trị của form
D. Gọi getRawValue để lấy cả control disabled
Đáp án đúng: D

Khi người dùng nhấn Submit lúc nhiều trường bắt buộc còn trống, thao tác nào hỗ trợ hiển thị lỗi hợp lý?
A. markAllAsTouched rồi kiểm tra form.invalid
B. Gọi reset để tất cả trường trở về rỗng
C. Gọi disable để ẩn các lỗi của input
D. Gọi setErrors(null) để kích hoạt báo lỗi
Đáp án đúng: A

MatTable hiển thị dữ liệu hàng triệu bản ghi từ API; cách phân trang nào phù hợp với dữ liệu phía server?
A. Gửi sự kiện sort/page thành tham số API
B. Tải toàn bộ bản ghi rồi chia trang trong trình duyệt
C. Chỉ lọc toàn bộ dữ liệu ở MatTableDataSource
D. Dùng change detection để tăng số hàng trong trang
Đáp án đúng: A

Danh sách lớn có chiều cao item ổn định, cần giảm số DOM node đang render; CDK hỗ trợ gì?
A. Dùng MatDialog để tạo mọi item ngoài màn hình
B. Dùng CdkVirtualScrollViewport cho danh sách lớn
C. Dùng MatSnackBar để thay thế vùng danh sách
D. Dùng DragDropModule để phân trang từng item
Đáp án đúng: B

Người dùng kéo thả thay đổi thứ tự danh mục; sau sự kiện CDK DragDrop cần làm gì?
A. Chỉ đổi vị trí DOM và coi dữ liệu đã lưu
B. Đổi thứ tự model theo ID rồi lưu thay đổi
C. Chỉ đổi CSS transform mà không cập nhật model
D. Gọi lại tất cả route để sắp xếp danh mục
Đáp án đúng: B

Form trong MatDialog cần trả dữ liệu vừa xác nhận cho trang cha; API nào thích hợp?
A. Dùng beforeOpened để đọc dữ liệu sau khi đóng
B. Dùng MatPaginator.page để lấy kết quả dialog
C. Dùng Router.events để nhận các trường trong dialog
D. Lắng nghe afterClosed của MatDialogRef khi đóng
Đáp án đúng: D

Một dialog chọn tác vụ phải dùng được bằng bàn phím và trình đọc màn hình; điều nào cần bảo đảm?
A. Chỉ gắn sự kiện click chuột cho mọi nút thao tác
B. Giữ focus tại phần nội dung phía sau dialog
C. Đặt nhãn dialog và quản lý vòng focus
D. Ẩn mọi nhãn truy cập để giảm phần tử trong DOM
Đáp án đúng: C

Ứng dụng có route quản trị đã được guard bảo vệ; hành động xóa người dùng vẫn cần kiểm tra ở đâu?
A. Route guard đủ để xác minh mọi thao tác phía server
B. MatMenu quyết định quyền trước khi ghi database
C. Ẩn nút xóa là đủ để chặn yêu cầu từ API client
D. API backend xác minh quyền của từng request xóa
Đáp án đúng: D

Tùy quyền người dùng, menu có thể ẩn tính năng không được phép; thiết kế nào đúng?
A. Ẩn UI theo quyền, API vẫn kiểm tra truy cập
B. Chỉ cần sửa link menu để vô hiệu hóa API xóa
C. Chỉ cần dùng CSS display:none để phân quyền
D. Chỉ cần ẩn menu là đảm bảo không thể truy cập
Đáp án đúng: A

Khi refresh token thất bại, interceptor đang gặp lỗi 401 lặp lại; hành vi nào phù hợp?
A. Dừng retry, xóa phiên và yêu cầu login
B. Tiếp tục refresh liên tục đến khi có mạng lại
C. Bỏ mọi lỗi xác thực và giữ quyền cũ của phiên
D. Gửi lại request bằng access token đã hết hạn
Đáp án đúng: A

Ứng dụng cần bản tiếng Việt và tiếng Anh cho các chuỗi giao diện; cách dùng Angular i18n nào phù hợp?
A. Ghi toàn bộ chuỗi vào tên class CSS của trang
B. Đánh dấu nội dung cần dịch và cung cấp locale
C. Đổi mọi chuỗi bằng DatePipe theo locale người dùng
D. Ghi bản dịch vào query parameter của Router
Đáp án đúng: B

Cùng một ngày và số tiền, hai vùng có cách hiển thị khác nhau; cần dùng cơ chế nào?
A. MatSort so lại các chuỗi theo tên trường hiện tại
B. HttpInterceptor đổi giá trị ngày theo header auth
C. Pipes định dạng ngày, số và tiền tệ theo locale
D. Route guard viết lại đơn vị tiền ở URL
Đáp án đúng: C

Khi mở giao diện ngôn ngữ viết từ phải sang trái, nhóm cần kiểm thử điều gì ngoài bản dịch?
A. Kiểm tra hướng layout, focus và thứ tự icon
B. Chỉ kiểm tra số lượng file dịch trong thư mục
C. Chỉ kiểm tra giá trị token ở HTTP response
D. Chỉ kiểm tra tốc độ gọi API tại thời điểm mở
Đáp án đúng: A

Unit test component đọc danh sách từ service; cách cô lập logic UI nào phù hợp?
A. Dùng TestBed và fake service cung cấp dữ liệu
B. Đọc cấu hình router thay cho dữ liệu danh sách
C. Chỉ so HTML tĩnh mà bỏ qua sự kiện tương tác
D. Kết nối trực tiếp API production trong mọi test
Đáp án đúng: A

Khi kiểm thử service dùng HttpClient, làm gì để xác nhận URL và response mà không gọi mạng thật?
A. Dùng RouterTestingHarness để phát HTTP response
B. Dùng MatDialogRef thay response của máy chủ
C. Dùng HttpTestingController để bắt và flush
D. Dùng ChangeDetectorRef để giả lập status code
Đáp án đúng: C

Muốn kiểm tra điều hướng đến route được guard bảo vệ; công cụ test nào sát Angular Router?
A. Dùng HttpTestingController để thay đổi URL route
B. Dùng MatSnackBar để xác nhận route đã được chọn
C. Dùng RouterTestingHarness với guard giả lập
D. Dùng FormArray để kích hoạt sự kiện NavigationEnd
Đáp án đúng: C

Kiểm thử quy trình tạo đơn hàng qua nhiều màn hình nên tập trung vào điều gì?
A. Hành vi từ nhập form tới xác nhận sau lưu
B. Chỉ snapshot màu sắc của nút gửi trên trang
C. Chỉ số dòng code của từng component màn hình
D. Chỉ thông số kích thước bundle khi chạy build
Đáp án đúng: A

Trước triển khai, nhóm định đưa API secret vào file environment của Angular; nhận định nào đúng?
A. Secret an toàn vì file environment được minify
B. Secret chỉ đọc được nếu đã đăng nhập Angular
C. Secret không lộ nếu được chuyển vào CSS variables
D. Secret không an toàn trong bundle tải về client
Đáp án đúng: D

Danh sách Angular có các hàng thường xuyên đổi thứ tự; kỹ thuật nào giữ identity mỗi hàng khi render?
A. Dùng index làm ID dù hàng thường bị di chuyển
B. Dùng ngẫu nhiên một ID mới ở mỗi lần render
C. Dùng track theo ID ổn định trong vòng lặp
D. Dùng số lượng bản ghi làm key cho toàn bộ hàng
Đáp án đúng: C

Người dùng làm mới trực tiếp URL /orders/42 trên máy chủ chứa SPA và nhận 404; cần cấu hình gì?
A. Chuyển toàn bộ route thành HTTP POST từ trình duyệt
B. Máy chủ fallback về index.html cho route ứng dụng
C. Tắt Angular Router để dùng duy nhất một trang
D. Bỏ mọi đường dẫn chi tiết khỏi bundle build
Đáp án đúng: B
