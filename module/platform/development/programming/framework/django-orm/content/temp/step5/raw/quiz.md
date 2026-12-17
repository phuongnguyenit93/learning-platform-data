Câu 1: Model cần cho phép để trống trên form nhưng cột văn bản vẫn NOT NULL. Cặp thiết lập nào phù hợp?
A. blank=True và null=False
B. blank=False và null=True
C. blank=True và null=True
D. blank=False và null=False
Đáp án đúng: A

Câu 2: Không được xóa tác giả nếu còn sách đang tham chiếu qua ForeignKey. on_delete nào đáp ứng yêu cầu?
A. models.CASCADE trên ForeignKey
B. models.SET_NULL trên ForeignKey
C. models.DO_NOTHING trên ForeignKey
D. models.PROTECT trên ForeignKey
Đáp án đúng: D

Câu 3: Dùng on_delete=models.SET_NULL cho ForeignKey khi xóa bản ghi cha. Field con cần hỗ trợ điều gì?
A. Đặt null=True cho ForeignKey này
B. Đặt blank=False cho ForeignKey này
C. Đặt unique=True cho ForeignKey này
D. Đặt db_index=False cho ForeignKey này
Đáp án đúng: A

Câu 4: Muốn truy cập author.books.all() từ ForeignKey Book.author, khai báo nào phù hợp?
A. related_query_name="books" trên ForeignKey
B. related_name="books" trên ForeignKey
C. db_column="books" trên ForeignKey
D. verbose_name="books" trên ForeignKey
Đáp án đúng: B

Câu 5: Quan hệ thành viên nhóm cần lưu thêm vai trò và ngày gia nhập trên từng cặp người–nhóm. Cấu trúc nào phù hợp?
A. ManyToManyField với tùy chọn blank
B. ForeignKey với tùy chọn db_index
C. ManyToManyField với model through
D. OneToOneField với related_name
Đáp án đúng: C

Câu 6: Mỗi cửa hàng không được dùng trùng SKU nhưng hai cửa hàng khác nhau có thể cùng SKU. Ràng buộc nào phù hợp?
A. UniqueConstraint cho cặp shop và sku
B. UniqueConstraint riêng trên trường sku
C. Index cho cặp shop và sku mà không unique
D. CheckConstraint giới hạn độ dài sku
Đáp án đúng: A

Câu 7: Cột số lượng không được âm kể cả khi được sửa bằng SQL ngoài Django. Cơ chế nào phù hợp?
A. Validator chỉ chạy trong biểu mẫu Django
B. Thuộc tính help_text trên model field
C. Phương thức clean chỉ gọi từ admin
D. CheckConstraint ở tầng cơ sở dữ liệu
Đáp án đúng: D

Câu 8: Model.clean kiểm tra quy tắc nghiệp vụ, nhưng save() trực tiếp vẫn ghi dữ liệu chưa hợp lệ. Nguyên nhân nào đúng?
A. save() tự bỏ qua mọi database constraint
B. save() không tự gọi full_clean() mặc định
C. clean() chỉ được gọi sau commit transaction
D. full_clean() chỉ hoạt động với QuerySet
Đáp án đúng: B

Câu 9: Cần DB tự ngăn email trùng, không chỉ tăng tốc truy vấn lọc theo email. Thiết lập field nào phù hợp?
A. db_index=True trên trường email
B. blank=False trên trường email
C. unique=True trên trường email
D. editable=False trên trường email
Đáp án đúng: C

Câu 10: Ứng dụng kế toán cần lưu số tiền thập phân với số chữ số chính xác. Model field nào phù hợp?
A. FloatField với giá trị mặc định
B. DecimalField với decimal_places
C. IntegerField dùng làm số thập phân
D. CharField lưu tiền thành chuỗi ký tự
Đáp án đúng: B

Câu 11: Vừa tạo một object chưa được save và muốn gọi tags.add() trên ManyToManyField của nó. Bước nào cần trước?
A. Lưu object để có khóa chính hợp lệ
B. Gọi select_related cho object hiện tại
C. Gọi refresh_from_db cho object mới
D. Tắt bộ kiểm tra database constraints
Đáp án đúng: A

Câu 12: Model đặt Meta.ordering theo created_at nhưng truy vấn cần sắp theo priority. Cách nào phù hợp?
A. Gọi values("priority") trên QuerySet
B. Gọi distinct("priority") trên QuerySet
C. Gọi aggregate("priority") trên QuerySet
D. Gọi order_by("priority") trên QuerySet
Đáp án đúng: D

Câu 13: Manager mặc định chỉ trả bản ghi chưa xóa mềm làm một số bản ghi không hiện trong truy vấn. Nên kiểm tra gì?
A. get_queryset của manager mặc định
B. db_table trên Meta của model
C. verbose_name trong định nghĩa field
D. app_label ở cấu hình model
Đáp án đúng: A

Câu 14: Khi gọi filter() liên tiếp nhưng chưa lặp hay ép lấy dữ liệu, QuerySet thường ở trạng thái nào?
A. Đã thực thi SQL ở mỗi lần filter
B. Chưa thực thi SQL do đánh giá lười
C. Đã khóa tất cả hàng phù hợp điều kiện
D. Đã tự tải mọi quan hệ bằng JOIN
Đáp án đúng: B

Câu 15: Muốn tìm đơn hàng thỏa trạng thái đã trả hoặc trạng thái đang xử lý trong cùng một filter. Công cụ nào phù hợp?
A. Q expression kết hợp bằng toán tử OR
B. F expression cộng trên trường số lượng
C. OuterRef trỏ tới hàng của subquery
D. Case expression dùng trong phép gán
Đáp án đúng: A

Câu 16: Hai request cùng tăng lượt xem sản phẩm và bản ghi đôi khi mất một lần tăng. Thao tác nào phù hợp?
A. Đọc views vào Python rồi save lại
B. Dùng count để tính views hiện có
C. Dùng select_related để tải product
D. update với F("views") + 1 trong DB
Đáp án đúng: D

Câu 17: Cần mỗi khách hàng kèm số lượng đơn đặt hàng trong cùng QuerySet khách hàng. Công cụ nào phù hợp?
A. aggregate với Count toàn bộ đơn hàng
B. values_list chỉ trả khóa chính đơn
C. annotate với Count theo quan hệ đơn
D. select_for_update khóa bảng đơn
Đáp án đúng: C

Câu 18: Một API chỉ cần một dict tổng doanh thu toàn bộ các đơn hàng phù hợp điều kiện. Phương thức nào phù hợp?
A. annotate với Sum theo mỗi đơn hàng
B. aggregate với Sum trên QuerySet
C. prefetch_related trước khi dùng Sum
D. values_list với flat để cộng tự động
Đáp án đúng: B

Câu 19: Cần lấy danh sách các khóa chính dưới dạng giá trị scalar, không phải tuple một phần tử. Cách nào phù hợp?
A. values("id", flat=True)
B. values_list("id", named=True)
C. values_list("id", flat=True)
D. only("id", flat=True)
Đáp án đúng: C

Câu 20: JOIN qua nhiều nhãn làm cùng một sản phẩm xuất hiện lặp trong kết quả lọc. Cách nào thường áp dụng?
A. defer trên QuerySet kết quả
B. distinct trên QuerySet kết quả
C. select_for_update trên QuerySet
D. bulk_update trên QuerySet kết quả
Đáp án đúng: B

Câu 21: Duyệt đơn hàng và truy cập order.customer.name làm phát sinh một truy vấn cho mỗi đơn. Tối ưu nào phù hợp?
A. prefetch_related("total") trên đơn
B. defer("customer_id") trên đơn
C. distinct("customer") trên đơn
D. select_related("customer") trên đơn
Đáp án đúng: D

Câu 22: Duyệt khách hàng rồi lấy customer.orders.all() ở từng dòng gây N+1 truy vấn. Cách nào phù hợp?
A. prefetch_related cho quan hệ orders
B. select_related cho quan hệ orders
C. only cho trường orders trực tiếp
D. defer cho trường orders trực tiếp
Đáp án đúng: A

Câu 23: Chỉ cần biết QuerySet có ít nhất một bản ghi, không cần số lượng chính xác. Cách nào phù hợp?
A. count() trên QuerySet chưa đánh giá
B. list() trên toàn bộ QuerySet
C. exists() trên QuerySet chưa đánh giá
D. aggregate() tính số phần tử
Đáp án đúng: C

Câu 24: Cần đếm chính xác số bản ghi trong DB mà không tải toàn bộ object về Python. Cách nào phù hợp?
A. count() trên QuerySet chưa đánh giá
B. len(list(qs)) sau khi tải đầy đủ
C. sum(1 for x in qs) khi duyệt
D. list(qs) rồi đo độ dài mảng
Đáp án đúng: A

Câu 25: Gọi QuerySet.update(status="done") trên nhiều đơn nhưng logic trong save() không chạy. Nhận định nào đúng?
A. update luôn gọi save của từng model
B. update tự phát post_save cho từng hàng
C. update gọi full_clean cho từng bản ghi
D. update không gọi save của từng model
Đáp án đúng: D

Câu 26: Dùng bulk_create để nhập nghìn object nhưng hook save và signal không chạy. Nhận định nào đúng?
A. bulk_create luôn gọi save cho mỗi object
B. bulk_create bỏ qua save và save signals
C. bulk_create luôn gọi pre_save của từng hàng
D. bulk_create chạy full_clean cho từng object
Đáp án đúng: B

Câu 27: Muốn lọc sản phẩm có giá bán lớn hơn giá vốn trong chính hàng dữ liệu đó. Biểu thức nào phù hợp?
A. Q expression thay mọi tham chiếu cột
B. Count expression so số hàng liên quan
C. Value expression tự lấy cột giá vốn
D. F expression so sánh hai cột model
Đáp án đúng: D

Câu 28: Cần lấy thời điểm thanh toán mới nhất của từng đơn qua correlated subquery. Cặp công cụ nào phù hợp?
A. Prefetch kết hợp RelatedManager
B. Aggregate kết hợp select_for_update
C. BulkCreate kết hợp unique_together
D. Subquery kết hợp OuterRef của đơn
Đáp án đúng: D

Câu 29: Cần prefetch chỉ các đơn đã hoàn thành và lưu vào thuộc tính riêng trên customer. Cách nào phù hợp?
A. select_related có queryset và to_attr
B. defer có queryset lọc và to_attr
C. Prefetch có queryset lọc và to_attr
D. values có queryset lọc và to_attr
Đáp án đúng: C

Câu 30: JOIN hai quan hệ nhiều-nhiều khiến Count của một quan hệ lớn hơn thực tế. Điều gì cần kiểm tra?
A. Select_for_update và việc khóa row
B. Only và số trường tạm bị trì hoãn
C. Count distinct và số hàng do JOIN nhân lên
D. Get_or_create và khóa ngoại không có
Đáp án đúng: C

Câu 31: QuerySet dùng only("name") nhưng template truy cập thêm trường description. Hậu quả nào có thể xảy ra?
A. description luôn có sẵn mà không cần SQL
B. Django tự từ chối truy cập description
C. only tự thêm mọi trường vào SELECT ban đầu
D. Phát sinh truy vấn phụ để lấy trường bị hoãn
Đáp án đúng: D

Câu 32: Dự án cần filter_active() dùng được sau nhiều phép filter liên tiếp trong chuỗi QuerySet. Nên đặt phương thức ở đâu?
A. Method save của từng object trong model
B. Custom QuerySet và expose qua manager
C. Signal post_save của các model liên quan
D. Hàm ready trong cấu hình ứng dụng
Đáp án đúng: B

Câu 33: Hai worker xử lý cùng một phiếu và cần khóa bản ghi trước khi cập nhật trên PostgreSQL. Cách nào phù hợp?
A. select_related ngoài transaction.atomic
B. prefetch_related trong transaction.atomic
C. select_for_update trong transaction.atomic
D. defer trước khi gọi Model.save
Đáp án đúng: C

Câu 34: Hai tiến trình cùng gọi get_or_create theo email và đôi khi tạo hai tài khoản. Biện pháp nền tảng nào phù hợp?
A. Đổi get_or_create thành filter().first()
B. Ràng buộc unique trên email ở database
C. Thêm select_related cho truy vấn email
D. Gọi refresh_from_db sau khi tạo
Đáp án đúng: B

Câu 35: Bên trong transaction.atomic có exception chưa được xử lý và block kết thúc. Hệ quả thông thường nào đúng?
A. Các thay đổi trong block luôn được commit
B. Chỉ bản ghi đầu tiên được rollback
C. Các thay đổi trong block được rollback
D. Mọi thay đổi ngoài transaction cũng rollback
Đáp án đúng: C

Câu 36: Cần chỉ đưa công việc vào hàng đợi sau khi dữ liệu đơn hàng đã commit thành công. API nào phù hợp?
A. transaction.set_rollback(False) ngay
B. transaction.savepoint_commit ngay lập tức
C. transaction.get_autocommit để phát job
D. transaction.on_commit cho callback
Đáp án đúng: D

Câu 37: Hai tác vụ chuyển tiền khóa cùng hai tài khoản theo thứ tự ngược nhau, gây deadlock. Thực hành nào hữu ích?
A. Luôn khóa tài khoản nhận tiền trước tiên
B. Khóa các tài khoản theo thứ tự nhất quán
C. Bỏ tất cả ràng buộc khóa ngoại khi chuyển
D. Dùng select_related để khóa mọi bảng liên quan
Đáp án đúng: B

Câu 38: Một transaction DB rollback nhưng email xác nhận đã được gửi trong block. Nhận định nào đúng?
A. Rollback DB không tự thu hồi email đã gửi
B. Rollback DB luôn xóa email từ hộp thư
C. atomic tự hủy tác vụ mạng ngoài cơ sở dữ liệu
D. select_for_update hoàn tác mọi email bên ngoài
Đáp án đúng: A

Câu 39: Một IntegrityError được bắt ngay bên trong atomic và code tiếp tục truy vấn trên transaction đã lỗi. Nguy cơ nào đúng?
A. Transaction bị đánh dấu broken cho tới rollback
B. Lỗi được xóa nên mọi SQL sau đó hợp lệ
C. Các truy vấn sau tự thực hiện commit độc lập
D. Lỗi chỉ ảnh hưởng object đã được lưu cuối
Đáp án đúng: A

Câu 40: Dùng update_or_create đồng thời cho một khóa nghiệp vụ không có unique constraint. Rủi ro nào có thể xảy ra?
A. Mọi transaction được tự tuần tự hóa
B. Mọi bản ghi có khóa đó bị khóa tự động
C. Hai tiến trình cùng tạo bản ghi trùng khóa
D. Django tự thêm unique index khi cập nhật
Đáp án đúng: C

Câu 41: Cập nhật bản ghi chỉ nếu version hiện tại trùng version client đọc, tránh ghi đè đồng thời. Cách nào phù hợp?
A. save thẳng object đã đọc từ trước giao dịch
B. prefetch_related mọi bản ghi cùng bảng
C. aggregate version lớn nhất rồi insert mới
D. filter theo id và version rồi update có điều kiện
Đáp án đúng: D

Câu 42: Sau khi sửa định nghĩa model, lệnh nào thường tạo tệp mô tả migration mới?
A. python manage.py makemigrations
B. python manage.py migrate
C. python manage.py showmigrations
D. python manage.py sqlmigrate
Đáp án đúng: A

Câu 43: Đã có các tệp migration nhưng schema database chưa cập nhật. Lệnh nào áp dụng migration?
A. python manage.py makemigrations
B. python manage.py migrate
C. python manage.py inspectdb
D. python manage.py check
Đáp án đúng: B

Câu 44: Trong RunPython data migration, cần truy cập phiên bản model theo lịch sử migration. Cách nào đúng?
A. apps.get_model trong hàm migration
B. Import trực tiếp model từ models.py hiện tại
C. Gọi Model.objects từ mã view hiện tại
D. Đọc serializer của API trong migration
Đáp án đúng: A

Câu 45: Bảng dữ liệu lớn cần thêm cột không null mà chưa có dữ liệu cũ. Kế hoạch nào giảm rủi ro triển khai?
A. Thêm cột bắt buộc rồi sửa dữ liệu khi có lỗi
B. Xóa toàn bộ hàng cũ rồi thêm cột không null
C. Khóa mọi giao dịch cho tới khi backfill xong
D. Thêm cột tương thích rồi backfill và ràng buộc
Đáp án đúng: D

Câu 46: Data migration đổi trạng thái nhiều bản ghi và có yêu cầu rollback. Điều gì cần xác định trước?
A. Chỉ đặt dependencies bất kỳ giữa các app
B. Chỉ đổi verbose_name của các trạng thái
C. Chạy makemigrations lại ở lúc rollback
D. Hàm reverse phù hợp hoặc giới hạn khả năng đảo
Đáp án đúng: D

Câu 47: Khi triển khai cuốn chiếu, code cũ và mới cùng chạy trên database. Chiến lược migration nào phù hợp?
A. Xóa cột cũ trước khi mọi code được triển khai
B. Đổi tên cột trực tiếp khi mọi pod vẫn dùng cũ
C. Expand–migrate–contract theo các lần phát hành
D. Gộp thay schema và đổi API vào một bước
Đáp án đúng: C

Câu 48: Truy vấn lọc theo nhiều cột chậm dù đã có index riêng. Công cụ nào giúp đánh giá đường chạy SQL?
A. QuerySet.explain() để xem query plan
B. QuerySet.values() để đổi dạng dict
C. QuerySet.defer() để không lấy một cột
D. QuerySet.iterator() để duyệt Python
Đáp án đúng: A

Câu 49: Kiểm thử cần chặn hồi quy số SQL truy vấn khi render trang danh sách đơn. Công cụ nào phù hợp?
A. assertContains cho nội dung response HTML
B. assertNumQueries cho đoạn code được kiểm thử
C. assertRedirects cho tuyến URL của trang
D. assertTemplateUsed cho template giao diện
Đáp án đúng: B

Câu 50: Kiểm thử hành vi khóa bản ghi thực sự giữa nhiều transaction trên database. Test base nào phù hợp hơn TestCase?
A. SimpleTestCase không cần kết nối DB
B. TestCase chỉ dùng transaction bọc ngầm
C. TransactionTestCase với transaction độc lập
D. LiveServerTestCase chỉ dùng DOM browser
Đáp án đúng: C

Câu 51: TestCase của Django bọc test trong transaction khiến callback on_commit không tự chạy trước khi test xong. Cách kiểm thử nào phù hợp?
A. assertNumQueries với đoạn code đồng bộ
B. captureOnCommitCallbacks của TestCase
C. assertRedirects trên route vừa điều hướng
D. assertContains với HTML của trang kết quả
Đáp án đúng: B

Câu 52: Một migration lỗi giữa chừng trên production và trạng thái schema không rõ. Bước xử lý nào an toàn hơn?
A. Chạy migrate --fake toàn bộ mà không kiểm tra
B. Xóa lịch sử django_migrations rồi chạy lại
C. Đối chiếu schema và lịch sử migration trước phục hồi
D. Xóa mọi migration file và tạo initial mới
Đáp án đúng: C
