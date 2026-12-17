Câu 1: Trong tệp Razor component, khối @code thường dùng để khai báo nội dung nào?
A. Các endpoint HTTP ở máy chủ ứng dụng
B. Các tùy chọn kết nối đến cơ sở dữ liệu
C. Các thuộc tính và phương thức của component
D. Các bước biên dịch trong dự án máy chủ
Đáp án đúng: C

Câu 2: Directive @page trong Razor component đảm nhận vai trò chính nào?
A. Chọn giao thức truyền dữ liệu qua mạng
B. Tạo bảng định tuyến ở phía cơ sở dữ liệu
C. Khai báo tuyến URL đến component
D. Đăng ký dịch vụ trong vùng DI của ứng dụng
Đáp án đúng: C

Câu 3: Khi component con nhận dữ liệu từ component cha qua thuộc tính, nên dùng gì?
A. Biến local khai báo bên trong biểu thức Razor
B. Thuộc tính private đặt trong file code-behind
C. Trường static dùng chung mọi lần tương tác
D. Thuộc tính public được đánh dấu Parameter
Đáp án đúng: D

Câu 4: Component con cần báo người dùng chọn một mục cho component cha, nên dùng gì?
A. EventCallback với dữ liệu mục được chọn
B. CascadingParameter để phát sự kiện ngược
C. Giá trị static gán trực tiếp vào component cha
D. NavigationManager để thay đổi trạng thái cha
Đáp án đúng: A

Câu 5: Muốn component dạng thẻ chấp nhận phần markup đặt giữa hai thẻ, dùng kiểu nào?
A. EditContext của tham số ChildContent
B. RenderFragment của tham số ChildContent
C. NavigationManager của tham số ChildContent
D. EventCallback của tham số ChildContent
Đáp án đúng: B

Câu 6: CascadingValue trong cây Razor component chủ yếu truyền thông tin ra sao?
A. Ghi mọi thay đổi của state vào cơ sở dữ liệu
B. Cung cấp giá trị cho component hậu duệ
C. Tự sao chép state sang mọi trình duyệt khác
D. Đưa thuộc tính component vào query string
Đáp án đúng: B

Câu 7: Khi cha cung cấp tham số mới cho component đang tồn tại, hook nào thích hợp để xử lý?
A. OnAfterRender chỉ trong lần đầu hiển thị
B. Dispose để dọn component trước khi cập nhật
C. OnParametersSet hoặc OnParametersSetAsync
D. OnInitialized chỉ tại lần tạo ứng dụng mới
Đáp án đúng: C

Câu 8: Trong danh sách Razor thay đổi thứ tự, @key giúp giải quyết vấn đề gì?
A. Gắn danh tính component theo khóa item
B. Gộp mọi event handler thành một callback
C. Đặt lại toàn bộ state khi đổi vị trí item
D. Tự động lọc item trùng khỏi nguồn dữ liệu
Đáp án đúng: A

Câu 9: Khi dùng @ref để gọi phương thức trên component con, mốc nào thường an toàn?
A. Trong lúc Razor mới đang được biên dịch
B. Ngay khi constructor của component cha chạy
C. Sau khi component đã kết xuất để có tham chiếu
D. Trước khi tham số được cha truyền vào
Đáp án đúng: C

Câu 10: Với nút trong Razor component tương tác, @onclick thường liên kết với gì?
A. Truy vấn SQL chạy khi component được dựng
B. Hook xóa bộ nhớ khi component bị hủy
C. Phương thức xử lý sự kiện từ người dùng
D. Thuộc tính chuyển đổi chế độ kết xuất
Đáp án đúng: C

Câu 11: Khi dùng @bind cho trường nhập, ý nghĩa chính của cú pháp này là gì?
A. Đồng bộ giá trị hiển thị với state liên kết
B. Gửi biểu mẫu lên server ngay khi tạo component
C. Lưu giá trị vĩnh viễn vào bộ nhớ trình duyệt
D. Tự động kiểm tra toàn bộ quy tắc nghiệp vụ
Đáp án đúng: A

Câu 12: Một component cần nhận phần nội dung tùy biến của cha để hiển thị, nên chọn gì?
A. Tham số NavigationManager cho nội dung
B. Tham số CancellationToken cho vùng nội dung
C. Tham số RenderFragment cho vùng nội dung
D. Tham số EditContext cho vùng nội dung
Đáp án đúng: C

Câu 13: Trong Blazor Web App, Static Server Rendering mang đặc điểm nào?
A. Chạy mọi callback ở client bằng WebAssembly
B. Duy trì circuit SignalR cho mọi trang tĩnh
C. Tạo HTML trên server nhưng không tự bật sự kiện
D. Tự chuyển mọi component thành tương tác
Đáp án đúng: C

Câu 14: Interactive Server đưa việc thực thi mã tương tác của component đến đâu?
A. Chạy trong service worker không có kết nối
B. Chạy trong hệ quản trị dữ liệu của server
C. Chạy hoàn toàn trong trình duyệt bằng WASM
D. Chạy trên server qua kết nối circuit với client
Đáp án đúng: D

Câu 15: Với Interactive WebAssembly, mã tương tác của component thường chạy ở đâu?
A. Trong worker riêng của hệ quản trị dữ liệu
B. Trong tiến trình server của từng người dùng
C. Trong trình duyệt qua runtime WebAssembly
D. Trong job nền của dịch vụ lưu trữ
Đáp án đúng: C

Câu 16: Mục đích chọn Interactive Auto cho một Blazor Web App là gì?
A. Buộc mọi lần tải trang đều chạy Static SSR
B. Tắt yêu cầu tải runtime trên trình duyệt
C. Ép mọi component dùng cùng một circuit mãi
D. Cho phép khởi đầu Server rồi dùng WASM khi sẵn
Đáp án đúng: D

Câu 17: Directive @rendermode ở component dùng để chỉ định điều gì?
A. Kiểu chuyển đổi dữ liệu của Entity Framework
B. Chính sách timeout của kết nối database
C. Chế độ kết xuất và tương tác của component
D. Chế độ xác thực người dùng ở endpoint
Đáp án đúng: C

Câu 18: Trong prerendering, người dùng có thể nhìn thấy HTML trước khi nào?
A. Trước khi route của ứng dụng được ánh xạ
B. Trước khi server xử lý bất kỳ yêu cầu nào
C. Trước khi file Razor được biên dịch thành DLL
D. Trước khi runtime tương tác hoàn thành khởi chạy
Đáp án đúng: D

Câu 19: Vì sao OnInitializedAsync có thể gọi hai lần khi prerender được bật?
A. Một lần cho mỗi nút hiện diện trong trang
B. Một lần cho cả client và một lần cho database
C. Một lần cho mỗi event handler khai báo
D. Một lần prerender và một lần lúc tương tác
Đáp án đúng: D

Câu 20: Trong quá trình prerender tĩnh, OnAfterRenderAsync được thực thi như thế nào?
A. Được gọi đúng một lần trong mọi lần prerender
B. Được gọi khi server mới tạo HTTP response
C. Không gọi cho đến khi có lần render tương tác
D. Luôn gọi trước khi component khởi tạo dữ liệu
Đáp án đúng: C

Câu 21: Khi cần truy cập DOM bằng JavaScript interop, nên chọn mốc nào?
A. Ngay sau khi đăng ký dịch vụ ở Program
B. Trong OnInitialized của lần prerender tĩnh
C. Trong constructor trước khi render đầu tiên
D. Sau khi component đã render trong chế độ tương tác
Đáp án đúng: D

Câu 22: Khi cần mang dữ liệu tải ở prerender sang lần render tương tác, dùng gì?
A. Scoped service mới tạo mỗi lần kết xuất tĩnh
B. Biến cục bộ trong OnInitializedAsync
C. PersistentComponentState để chuyển state đã lưu
D. NavigationManager để truyền đối tượng lớn
Đáp án đúng: C

Câu 23: Vì sao delegate và RenderFragment khó truyền qua ranh giới render mode khác nhau?
A. Chúng chỉ hoạt động với trình duyệt cũ
B. Chúng bắt buộc phải lưu trong cookie
C. Chúng không phải tham số có thể tuần tự hóa
D. Chúng tự kích hoạt giao thức kết nối nền
Đáp án đúng: C

Câu 24: Component chỉ có Static SSR nhưng sử dụng @onclick sẽ gặp giới hạn nào?
A. Không xử lý sự kiện client khi chưa tương tác
B. Không thể hiển thị giá trị từ cơ sở dữ liệu
C. Không thể kết xuất nội dung HTML ra trình duyệt
D. Không thể nhận tham số route trên máy chủ
Đáp án đúng: A

Câu 25: Khi mất mạng với Interactive Server, điều gì ảnh hưởng trực tiếp đến sự kiện UI?
A. Sự kiện cần kết nối tới circuit trên server
B. Sự kiện luôn được xử lý ngoại tuyến bằng WASM
C. Sự kiện tự ghi lại vào dữ liệu trình duyệt
D. Sự kiện được ASP.NET chuyển thành HTTP POST
Đáp án đúng: A

Câu 26: Khi UI có prerender và tương tác sau đó, nên kiểm chứng điều gì với nút hành động?
A. Nút luôn chạy callback trong constructor
B. Nút chỉ hoạt động khi tính tương tác sẵn sàng
C. Nút tự phát lại mọi click từ HTML tĩnh
D. Nút luôn nhận click trong mọi giai đoạn prerender
Đáp án đúng: B

Câu 27: Tham số firstRender của OnAfterRenderAsync giúp nhận biết điều gì?
A. Lần build ứng dụng sau khi cập nhật code
B. Lần gửi HTTP response đầu tiên của máy chủ
C. Lần render tương tác đầu của component
D. Lần sử dụng cấu hình database đầu tiên
Đáp án đúng: C

Câu 28: Trong một Razor component, StateHasChanged chủ yếu tạo tác động nào?
A. Yêu cầu bộ kết xuất xem xét cập nhật UI
B. Khởi động lại toàn bộ ứng dụng ASP.NET Core
C. Ép browser tải lại tất cả tài nguyên JS
D. Ghi lại state vào storage của client
Đáp án đúng: A

Câu 29: Khi timer ngoài luồng renderer thay đổi state component, cách cập nhật nào phù hợp?
A. Gọi Dispose để tạo lại component mới
B. Chạy mã thay đổi UI bằng thread nền riêng
C. Thay trực tiếp DOM bằng thao tác reflection
D. Gọi InvokeAsync(StateHasChanged)
Đáp án đúng: D

Câu 30: Sau khi event handler Blazor cập nhật state, chuyện gì thường xảy ra với UI?
A. Bắt buộc tự gọi JavaScript để sửa DOM
B. Phải gọi NavigationManager cho mọi lần thay đổi
C. Phải hủy circuit rồi tạo kết nối mới
D. Blazor tự lên lịch render lại UI
Đáp án đúng: D

Câu 31: Component đăng ký event trên một dịch vụ sống lâu; khi bị hủy cần làm gì?
A. Hủy đăng ký handler để tránh giữ component
B. Tạo thêm handler thay thế trong hàm Dispose
C. Chuyển mọi handler sang biến static mới
D. Chờ bộ gom rác tự hủy dịch vụ đang sống
Đáp án đúng: A

Câu 32: Component cần giải phóng tài nguyên bất đồng bộ; giao diện nào thích hợp?
A. IFormattable với ToStringAsync
B. IAsyncDisposable với DisposeAsync
C. IEquatable với EqualsAsync
D. IComparable với CompareToAsync
Đáp án đúng: B

Câu 33: Khi component rời trang trong lúc đang gọi API, nên phòng rủi ro nào?
A. Chỉ tạo thêm thread để chờ phản hồi
B. Gọi API lại liên tục đến khi người dùng trở về
C. Hủy hoặc bỏ qua kết quả của tác vụ đã cũ
D. Giữ mọi kết quả trong một trường static
Đáp án đúng: C

Câu 34: Nếu tham số itemId đổi khi request cũ chưa trả về, ứng dụng cần tránh điều gì?
A. Tham số mới tự động làm đổi mọi route con
B. Kết quả item cũ ghi đè state của item mới
C. Trình duyệt bỏ toàn bộ thông tin đăng nhập
D. Build server tạo thêm component ở mọi lần gọi
Đáp án đúng: B

Câu 35: Khi circuit Interactive Server không khôi phục được sau mất kết nối, cần xử lý gì?
A. Khôi phục state khi circuit không còn
B. Khởi chạy JavaScript từ sự kiện chưa gửi
C. Tự coi trạng thái kết nối là dữ liệu bền vững
D. Giả định mọi state của component luôn còn nguyên
Đáp án đúng: A

Câu 36: Muốn giữ dữ liệu quan trọng qua reload trang và circuit mới, nên làm gì?
A. Chỉ đặt state trong biến local của hàm render
B. Chỉ lưu state trong trường private của component
C. Chỉ dùng Scoped service trên circuit hiện tại
D. Lưu state vào kho bền vững phù hợp ứng dụng
Đáp án đúng: D

Câu 37: Trong Interactive Server, scoped service thường gắn với vòng đời nào?
A. Theo vòng đời circuit của người dùng
B. Vòng đời từng lần recompute của component
C. Vòng đời một lời gọi @onclick riêng lẻ
D. Vòng đời một dòng dữ liệu trong biểu mẫu
Đáp án đúng: A

Câu 38: Nếu component cần điều hướng bằng mã C#, dịch vụ nào hỗ trợ chính?
A. RenderFragment điều hướng đến URI phù hợp
B. NavigationManager dẫn tới URI
C. PersistentComponentState thay đổi URI
D. EditContext điều hướng đến URI phù hợp
Đáp án đúng: B

Câu 39: EditForm thường dùng thuộc tính nào để liên kết dữ liệu chỉnh sửa?
A. Model hoặc EditContext của biểu mẫu
B. FormName hoặc CascadingValue
C. RenderFragment hoặc NavigationManager
D. CircuitId hoặc InteractiveAuto
Đáp án đúng: A

Câu 40: EditContext trong EditForm chủ yếu quản lý thông tin nào?
A. Bộ định tuyến và danh sách endpoint
B. Trường đã sửa và trạng thái validation
C. Kết nối SignalR giữa client và server
D. Bảng dữ liệu và cấu hình migration
Đáp án đúng: B

Câu 41: Để bật validation từ annotation trên model trong EditForm, dùng gì?
A. DataAnnotationsValidator bên trong form
B. NavigationManager để chạy các rule
C. RenderFragment để kiểm tra trường
D. CascadingValue để tự kiểm tra model
Đáp án đúng: A

Câu 42: Muốn hiển thị lỗi validation của riêng trường Email, nên dùng gì?
A. CascadingParameter gắn với Email
B. ValidationMessage gắn với trường Email
C. ValidationSummary chỉ riêng trường Email
D. OnValidSubmit gắn với trường Email
Đáp án đúng: B

Câu 43: Muốn hiển thị tập hợp lỗi validation của biểu mẫu, component nào phù hợp?
A. InputSelect trong vùng EditForm
B. ValidationSummary trong vùng EditForm
C. CascadingValue trong vùng EditForm
D. NavigationManager trong vùng EditForm
Đáp án đúng: B

Câu 44: Trong EditForm, OnValidSubmit được gọi trong trường hợp nào?
A. Biểu mẫu vừa tạo mà chưa có dữ liệu chỉnh sửa
B. Biểu mẫu có trạng thái validation chưa hợp lệ
C. Biểu mẫu có ít nhất một trường chưa được nhập
D. Khi model có validation hợp lệ
Đáp án đúng: D

Câu 45: Trong EditForm, OnInvalidSubmit được gọi trong trường hợp nào?
A. Biểu mẫu có các trường chưa đánh dấu sửa
B. Khi model có validation thất bại
C. Biểu mẫu có mọi trường đều hợp lệ khi gửi
D. Biểu mẫu bị tắt tương tác lúc khởi tạo
Đáp án đúng: B

Câu 46: Với InputText trong EditForm, cú pháp binding nào thường dùng?
A. @bind-Items liên kết thuộc tính của model
B. @bind-Value cho trường model
C. @bind-Model liên kết thuộc tính của form
D. @bind-Route liên kết thuộc tính của form
Đáp án đúng: B

Câu 47: Nếu cần trường nhập số có kiểm tra giá trị nhập, nên chọn component nào?
A. ValidationSummary với kiểu số nguyên
B. EditContext dùng trực tiếp làm input
C. InputText với các kiểu dữ liệu bất kỳ
D. InputNumber với kiểu dữ liệu số phù hợp
Đáp án đúng: D

Câu 48: Để nhập giá trị từ danh sách tùy chọn trong EditForm, nên dùng gì?
A. OnInvalidSubmit thay thế lựa chọn
B. InputNumber liên kết property trên model
C. ValidationMessage thay thế danh sách
D. InputSelect liên kết property trên model
Đáp án đúng: D

Câu 49: Với biểu mẫu được xử lý bằng static SSR, FormName dùng để làm gì?
A. Định danh biểu mẫu trong yêu cầu POST
B. Đặt tên cho vòng đời của circuit SignalR
C. Chọn namespace của component Razor
D. Đặt tên key của trường input cục bộ
Đáp án đúng: A

Câu 50: Trong static SSR, SupplyParameterFromForm hỗ trợ hành vi nào?
A. Chuyển toàn bộ biểu mẫu thành giao diện WASM
B. Thay thế validation phía server bằng JS
C. Tự tạo circuit cho mọi trường của biểu mẫu
D. Ánh xạ form POST vào tham số nhận
Đáp án đúng: D

Câu 51: Khi dùng OnSubmit của EditForm thay vì OnValidSubmit, ai chịu trách nhiệm validation?
A. CascadingValue tự chạy các thuộc tính
B. Handler cần chủ động gọi validate nếu cần
C. Framework luôn bỏ qua handler khi form hợp lệ
D. NavigationManager tự gọi validate trước
Đáp án đúng: B

Câu 52: Vì sao validation của form cần được thực thi ở máy chủ cho dữ liệu quan trọng?
A. Bởi vì mọi form đều chỉ gửi POST không có TLS
B. Bởi vì component không thể hiển thị lỗi ở client
C. Bởi vì JavaScript luôn sửa mọi giá trị hợp lệ
D. Không được tin chỉ kiểm tra ở phía trình duyệt
Đáp án đúng: D

Câu 53: Khi xử lý nút gửi biểu mẫu dẫn tới ghi dữ liệu, biện pháp nào giảm ghi trùng?
A. Chỉ ẩn ValidationSummary khi đang gửi
B. Chỉ đóng form ngay khi mở request HTTP
C. Chặn gửi lặp và xử lý idempotent ở server
D. Chỉ đổi màu nút gửi sau khi người dùng bấm
Đáp án đúng: C

Câu 54: Khi component đăng ký EditContext.OnFieldChanged, lúc Dispose cần làm gì?
A. Bật lại prerender cho toàn bộ ứng dụng
B. Thay toàn bộ Model bằng đối tượng rỗng mới
C. Gọi OnValidSubmit lần cuối để xóa state
D. Hủy đăng ký sự kiện trên EditContext đã dùng
Đáp án đúng: D

Câu 55: Khi cần thêm lỗi validation tùy chỉnh cho trường nhập, dùng thành phần nào?
A. ValidationMessageStore cùng với EditContext
B. NavigationManager cùng với RouteData
C. PersistentComponentState cùng với circuit
D. RenderFragment cùng với CascadingValue
Đáp án đúng: A

Câu 56: Trong kiểm thử component Razor cô lập, bUnit hỗ trợ kiểm tra điều gì?
A. Đường truyền SignalR trên mạng công cộng
B. Markup và callback sau tương tác
C. Chữ ký phát hành của mọi package server
D. Trạng thái CPU của mọi node sản xuất
Đáp án đúng: B

Câu 57: Khi kiểm thử luồng UI từ SSR đến lúc nút tương tác, loại test nào phù hợp?
A. Test end-to-end trên trình duyệt
B. Chỉ dùng log kết nối của cơ sở dữ liệu
C. Chỉ kiểm tra cú pháp file Razor qua build
D. Chỉ chạy unit test của model không render
Đáp án đúng: A

Câu 58: Danh sách rất dài trong Razor component có thể giảm chi phí render nhờ gì?
A. Virtualize chỉ render item đang xem
B. CascadingValue tự loại các item ít dùng
C. NavigationManager xóa các item khỏi server
D. DataAnnotationsValidator rút gọn danh sách
Đáp án đúng: A

Câu 59: Bài kiểm thử mất kết nối Interactive Server cần xác minh tình huống nào?
A. Mọi thao tác được đảm bảo chạy khi ngoại tuyến
B. Tái kết nối, mất circuit và phục hồi
C. Dữ liệu component luôn sống sau khi server đổi
D. Tự chuyển mọi sự kiện sang chế độ WebAssembly
Đáp án đúng: B

Câu 60: Khi một trang có cả vùng Static SSR và vùng Interactive Server, nút @onclick cần điều kiện nào để đáp ứng?
A. Có mặt trong route trước lúc server build
B. Nằm trong vùng đã kích hoạt tương tác
C. Đặt trong bất kỳ HTML tĩnh nào của trang
D. Được khai báo trong mọi file dịch vụ DI
Đáp án đúng: B
