Một bảng Product liên kết Category; yêu cầu không cho xóa Category nếu vẫn có Product. Cấu hình ForeignKey nào đúng?
A. on_delete=models.PROTECT để chặn xóa danh mục
B. on_delete=models.CASCADE để xóa luôn sản phẩm
C. on_delete=models.SET_NULL để bỏ liên kết sản phẩm
D. on_delete=models.DO_NOTHING để bỏ qua kiểm tra ORM
Đáp án đúng: A

Sau khi sửa trường của Django model, cặp lệnh nào thể hiện đúng hai bước cập nhật schema cơ sở dữ liệu?
A. migrate sinh tệp, makemigrations áp dụng vào DB
B. runserver sinh tệp, migrate áp dụng vào DB
C. makemigrations sinh tệp, migrate áp dụng vào DB
D. check sinh tệp, makemigrations cập nhật vào DB
Đáp án đúng: C

Một migration cần điền giá trị mặc định từ các bản ghi hiện có bằng ORM lịch sử. Thao tác nào phù hợp?
A. Dùng RunPython với apps lấy model lịch sử
B. Dùng AlterField để tự tính dữ liệu bằng ORM
C. Dùng CreateModel để đọc dữ liệu ở bảng cũ
D. Dùng AddIndex để điền dữ liệu vào từng dòng
Đáp án đúng: A

Khi tạo hóa đơn và các dòng hàng, lỗi ở dòng cuối phải hoàn tác cả hóa đơn. Dùng cơ chế nào?
A. Gọi save() riêng rồi chỉ bắt lỗi cuối cùng
B. Bọc thao tác ghi trong transaction.atomic()
C. Gọi refresh_from_db() cho từng dòng vừa tạo
D. Gọi select_related() trên hóa đơn trước khi lưu
Đáp án đúng: B

Trang danh sách Order hiển thị tên Customer qua ForeignKey và gặp N+1 query. Tối ưu ORM nào đúng?
A. Dùng prefetch_related chỉ trên trường số tiền
B. Dùng bulk_create cho từng dòng của danh sách
C. Dùng values_list chỉ lấy khóa chính của Order
D. Dùng select_related cho quan hệ ForeignKey
Đáp án đúng: D

Trang Product cần hiển thị nhiều Tag qua ManyToManyField và bị N+1 query. Nên dùng gì?
A. Dùng select_related trực tiếp trên ManyToManyField
B. Dùng defer để lấy toàn bộ Tag trong một join
C. Dùng prefetch_related cho quan hệ nhiều-nhiều
D. Dùng refresh_from_db cho Tag sau mỗi sản phẩm
Đáp án đúng: C

Một QuerySet được tạo nhưng chưa lặp, chuyển list hoặc gọi phép đánh giá. Nhận định nào đúng?
A. QuerySet luôn truy vấn ngay lúc gọi filter đầu tiên
B. QuerySet luôn lưu kết quả toàn cục cho mọi request
C. QuerySet tự commit giao dịch sau mỗi lần filter
D. QuerySet thường chỉ truy vấn khi được đánh giá
Đáp án đúng: D

Cần đếm số Order của mỗi Customer trong cùng truy vấn ORM. Cách xây dựng nào phù hợp?
A. Dùng annotate với Count trên quan hệ orders
B. Dùng aggregate Count để giữ từng Customer riêng
C. Dùng select_for_update để tính tổng theo từng dòng
D. Dùng refresh_from_db để cộng Order vào Customer
Đáp án đúng: A

Cặp (warehouse, sku) phải duy nhất nhưng sku có thể lặp giữa các kho. Ràng buộc nào phù hợp?
A. UniqueConstraint chỉ trên trường sku của sản phẩm
B. CheckConstraint buộc sku khác chuỗi rỗng
C. Index thông thường trên hai trường warehouse, sku
D. UniqueConstraint trên hai trường warehouse, sku
Đáp án đúng: D

Một danh sách tìm Product theo sku với tần suất cao và bảng đã lớn. Bước tối ưu schema nào hợp lý?
A. Thêm migration dữ liệu để tạo lại mọi bản ghi
B. Chuyển mọi ForeignKey thành chuỗi văn bản
C. Thêm index phù hợp rồi kiểm tra query plan
D. Bỏ điều kiện lọc để truy vấn toàn bộ sản phẩm
Đáp án đúng: C

Đường dẫn `/orders/27/` cần truyền 27 vào view dưới dạng int. Cách khai báo URL nào đúng?
A. Dùng path('orders/<int:pk>/', view, name=...)
B. Dùng path('orders/<str:pk>/', view, name=...)
C. Dùng path('orders/<slug:pk>/', view, name=...)
D. Dùng path('orders/<path:pk>/', view, name=...)
Đáp án đúng: A

Template cần tạo liên kết chi tiết Order bằng URL name thay vì hard-code đường dẫn. Dùng gì?
A. Dùng thẻ {% static 'orders:detail' order.pk %}
B. Dùng thẻ {% include 'orders:detail' order.pk %}
C. Dùng thẻ {% url 'orders:detail' order.pk %}
D. Dùng thẻ {% load 'orders:detail' order.pk %}
Đáp án đúng: C

View chi tiết không tìm thấy bản ghi theo id; cách nào trả HTTP 404 đúng chuẩn Django?
A. Gọi get_object_or_404(Order, pk=order_id)
B. Gọi Order.objects.first() rồi trả status 200
C. Gọi Order.objects.create() với id yêu cầu
D. Gọi Order.objects.all() và trả template rỗng
Đáp án đúng: A

Class-based view chỉ cho người dùng đăng nhập xem trang cá nhân. Cách kết hợp nào phù hợp?
A. Dùng PermissionRequiredMixin không khai báo permission
B. Dùng CsrfViewMiddleware riêng cho trang GET
C. Dùng LoginRequiredMixin trước lớp View
D. Dùng StaffMemberRequiredMixin cho mọi tài khoản
Đáp án đúng: C

Sau POST lưu form thành công, cách xử lý nào giúp refresh trang không gửi lại dữ liệu POST?
A. Render lại form bằng cùng response của POST
B. Gọi lại save() rồi trả về trang hiện tại
C. Redirect sang GET theo mẫu Post/Redirect/Get
D. Để browser giữ nguyên POST trên URL hiện tại
Đáp án đúng: C

Nhiều template có header/footer giống nhau nhưng phần nội dung khác nhau. Mẫu kế thừa nào đúng?
A. Template con extends base và điền block
B. Template con include base vào từng block
C. Template con load base như một thư viện filter
D. Template con static base ở cuối nội dung
Đáp án đúng: A

Cần dùng lại đoạn HTML hiển thị thẻ sản phẩm trong nhiều template mà không dùng layout mới. Cách nào phù hợp?
A. Dùng {% extends 'product_card.html' %}
B. Dùng {% include 'product_card.html' %}
C. Dùng {% csrf_token 'product_card.html' %}
D. Dùng {% static 'product_card.html' %}
Đáp án đúng: B

Một tên hiển thị do người dùng nhập chứa ký tự `<script>`. Django template mặc định xử lý thế nào?
A. Tự đánh dấu nội dung là safe trước khi render
B. Tự chạy script trong trình duyệt từ template
C. Tự escape nội dung khi render biến thông thường
D. Tự chuyển dữ liệu sang file tĩnh trước khi render
Đáp án đúng: C

Template cần URL tới tệp CSS nằm trong staticfiles; cách viết nào phù hợp?
A. Dùng {% load media %} và {% media 'app.css' %}
B. Dùng {% load static %} và {% static 'app.css' %}
C. Dùng {% load url %} và {% url 'app.css' %}
D. Dùng {% load csrf %} và {% csrf 'app.css' %}
Đáp án đúng: B

ModelForm cập nhật hồ sơ chỉ cho phép sửa display_name và phone. Cách giảm nguy cơ overposting nào đúng?
A. Khai báo fields rõ ràng trong Meta của form
B. Đặt fields='__all__' rồi chỉ ẩn trường admin
C. Chỉ ẩn input admin bằng CSS ở biểu mẫu
D. Bỏ ModelForm và gán mọi trường từ POST
Đáp án đúng: A

Sau form.is_valid() trả True, nguồn nào chứa dữ liệu đã được kiểm tra và chuẩn hóa?
A. Đọc dữ liệu từ form.errors trực tiếp
B. Đọc dữ liệu từ form.cleaned_data
C. Đọc dữ liệu từ form.initial trực tiếp
D. Đọc dữ liệu từ form.media trực tiếp
Đáp án đúng: B

Muốn chuẩn hóa và kiểm tra giá trị riêng trường email trong Django Form. Nên viết phương thức nào?
A. Khai báo save_email và trả QuerySet đã sửa
B. Khai báo clean_email và trả giá trị hợp lệ
C. Khai báo render_email và trả HTML đã format
D. Khai báo error_email và trả dữ liệu ban đầu
Đáp án đúng: B

Form có start_date và end_date, cần kiểm tra start_date không sau end_date. Đặt logic ở đâu?
A. Ghi đè clean_start_date chỉ dùng một trường
B. Ghi đè widget attrs để so thứ tự thời gian
C. Ghi đè get_initial() để bỏ các lỗi đầu vào
D. Ghi đè clean() để kiểm tra liên trường
Đáp án đúng: D

Biểu mẫu POST sử dụng phiên đăng nhập, cần bảo vệ khỏi CSRF. Template nên chứa gì?
A. Chèn {% static %} trong form POST
B. Chèn {% url %} trong form POST
C. Chèn {% csrf_token %} trong form POST
D. Chèn {% include %} trong form POST
Đáp án đúng: C

Trang Django Admin cần thấy các cột tên, trạng thái và ngày tạo trong danh sách. Cấu hình nào đúng?
A. Đặt list_filter thay cho danh sách cột
B. Đặt search_fields thay cho danh sách cột
C. Đặt list_display trong lớp ModelAdmin
D. Đặt readonly_fields thay cho danh sách cột
Đáp án đúng: C

Nhân viên quản trị muốn tìm đơn theo mã đơn bằng ô tìm kiếm trong Django Admin. Nên cấu hình gì?
A. Đặt list_display với trường mã đơn
B. Đặt list_filter với trường mã đơn
C. Đặt ordering với trường mã đơn
D. Đặt search_fields với trường mã đơn
Đáp án đúng: D

Dự án Django mới muốn dùng custom User model trước khi có migration đầu tiên. Cần cấu hình gì?
A. Đặt LOGIN_URL trỏ tới đường dẫn custom User
B. Đặt SESSION_ENGINE trỏ tới model User
C. Đặt STATIC_ROOT trỏ tới app chứa User
D. Đặt AUTH_USER_MODEL trỏ tới model riêng
Đáp án đúng: D

Nhiều nhân viên có cùng tập quyền add/change/view trên model. Cách quản lý nào phù hợp?
A. Gán is_superuser=True cho tất cả nhân viên
B. Gán permissions cho Group rồi thêm thành viên
C. Gán is_staff=False để nhận mọi quyền model
D. Ghi các quyền thành biến trong template
Đáp án đúng: B

View chỉ cho người có quyền change_order sửa đơn. Cách kiểm tra phía server nào phù hợp?
A. Dùng login_required mà không kiểm tra permission
B. Dùng staff_member_required thay cho mọi quyền riêng
C. Dùng template if để chặn POST chỉnh sửa
D. Dùng permission_required('app.change_order')
Đáp án đúng: D

Muốn cookie phiên chỉ được truyền qua HTTPS trong production. Setting nào phù hợp?
A. Đặt SESSION_COOKIE_SECURE = True
B. Đặt SESSION_COOKIE_HTTPONLY = False
C. Đặt SESSION_COOKIE_SAMESITE = None
D. Đặt CSRF_COOKIE_HTTPONLY = False
Đáp án đúng: A

DRF nhận JSON tạo Product; bước nào kiểm tra serializer trước khi ghi dữ liệu?
A. Gọi serializer.data trước khi nhập dữ liệu
B. Gọi serializer.is_valid(raise_exception=True)
C. Gọi serializer.save() trước khi gọi is_valid
D. Gọi serializer.instance để bỏ qua kiểm tra
Đáp án đúng: B

API CRUD dùng DRF ModelViewSet cần sinh các route list/detail theo quy tắc chung. Cách nào phù hợp?
A. Đăng ký ViewSet vào Django Admin site
B. Đăng ký ModelSerializer thành middleware
C. Đăng ký QuerySet làm template context
D. Đăng ký ViewSet vào DRF Router
Đáp án đúng: D

API endpoint chỉ người đã xác thực mới được truy cập; thành phần DRF nào quyết định quyền này?
A. Khai báo authentication_classes với AllowAny
B. Khai báo permission_classes với IsAuthenticated
C. Khai báo serializer_class với IsAuthenticated
D. Khai báo pagination_class với AllowAny
Đáp án đúng: B

API danh sách Order không được lộ đơn của người dùng khác. Nên giới hạn dữ liệu ở đâu?
A. Chỉ ẩn đơn người khác ở React frontend
B. Chỉ đặt throttle rate thấp cho API
C. Chỉ cắt các trường serializer khi trả list
D. Lọc get_queryset theo request.user
Đáp án đúng: D

Một API detail phải kiểm tra quyền riêng trên từng Order sau khi đã xác thực. Cơ chế nào phù hợp?
A. Chỉ dùng AllowAny và kiểm tra nút giao diện
B. Khai báo permission lớp có has_object_permission
C. Chỉ dùng Pagination để tránh lộ từng bản ghi
D. Chỉ đặt authentication_classes mà bỏ permissions
Đáp án đúng: B

API danh sách nhiều nghìn bản ghi cần giới hạn số phần tử trả trong một response. Cơ chế nào đúng?
A. Dùng renderer_classes để tự giới hạn số hàng
B. Dùng parser_classes để phân trang dữ liệu
C. Dùng pagination_class thích hợp của DRF
D. Dùng throttle_classes để chia các dòng dữ liệu
Đáp án đúng: C

Kiểm thử ORM có tạo và sửa bản ghi, đồng thời cần cô lập dữ liệu giữa các test. Nên kế thừa lớp nào?
A. Dùng django.test.SimpleTestCase không truy cập DB
B. Dùng django.test.RequestFactory làm test case
C. Dùng django.test.Client để thay lớp test case
D. Dùng django.test.TestCase với test database
Đáp án đúng: D

Muốn kiểm tra GET trang và POST form từ góc nhìn request/response mà không mở trình duyệt. Dùng gì?
A. Dùng Django test Client gọi endpoint
B. Dùng Django ModelAdmin để gửi request
C. Dùng Django AppConfig để gửi request
D. Dùng Django migration để gửi request
Đáp án đúng: A

Khi triển khai Django công khai, thiết lập nào cần áp dụng cho host và lỗi production?
A. Đặt DEBUG=True và ALLOWED_HOSTS=['*']
B. Đặt DEBUG=False và ALLOWED_HOSTS phù hợp
C. Đặt DEBUG=True và tắt kiểm tra host
D. Đặt DEBUG=False và bỏ khai báo host
Đáp án đúng: B

Ứng dụng dùng CSS và JS qua staticfiles; bước thu thập tài nguyên trước khi máy chủ static phục vụ là gì?
A. Chạy collectstatic vào STATIC_ROOT
B. Chạy makemigrations vào MEDIA_ROOT
C. Chạy runserver làm bước gom static production
D. Chạy flush để tạo bundle trong staticfiles
Đáp án đúng: A
