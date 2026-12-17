Câu 1: Khi nhận POST JSON để tạo bản ghi, bước nào của serializer phải hoàn tất trước khi gọi save()?
A. Đọc serializer.data để xác nhận dữ liệu hợp lệ
B. Chỉ đọc serializer.initial_data để kết luận
C. Chạy is_valid() để kiểm tra rồi mới gọi save()
D. Gọi serializer.create() rồi mới kiểm tra lỗi
Đáp án đúng: C

Câu 2: Trong serializer đã chạy is_valid(), nguồn nào chứa dữ liệu đầu vào đã qua chuẩn hóa và kiểm tra?
A. Dùng validated_data sau khi chạy is_valid()
B. initial_data lúc request vừa được truyền vào
C. data sau khi đối tượng được biểu diễn thành JSON
D. errors sau khi cơ chế xử lý lỗi được gọi
Đáp án đúng: A

Câu 3: Khi cần biến một model instance có sẵn thành response JSON, cách khởi tạo nào phù hợp?
A. Dùng serializer(instance) cho bản ghi hiện có
B. Truyền instance qua tham số data để kiểm tra POST
C. Truyền instance vào errors để dựng dữ liệu phản hồi
D. Truyền instance vào partial để bỏ field bắt buộc
Đáp án đúng: A

Câu 4: Một trường password chỉ được phép nhận từ request, không xuất hiện trong response; nên cấu hình gì?
A. Đặt required=False cho trường password
B. Cấu hình write_only=True cho password
C. Đặt allow_null=True cho trường password
D. Đặt read_only=True cho trường password
Đáp án đúng: B

Câu 5: API trả về created_at nhưng không cho client quyết định timestamp; serializer nên khai báo thế nào?
A. Đặt created_at là read_only=True trong serializer
B. Đặt created_at ở chế độ required=True
C. Đặt created_at ở chế độ write_only=True
D. Đặt created_at ở chế độ allow_blank=True
Đáp án đúng: A

Câu 6: Trong Serializer, muốn kiểm tra riêng quy tắc định dạng mã bưu điện trước khi lưu, nên đặt logic ở đâu?
A. Trong phương thức get_success_headers()
B. Trong phương thức perform_destroy() chung
C. Dùng hook validate_postal_code() cho trường này
D. Trong phương thức to_representation() chung
Đáp án đúng: C

Câu 7: Khi ngày kết thúc phải lớn hơn ngày bắt đầu, hook nào thích hợp để kiểm tra quan hệ giữa hai trường?
A. Phương thức get_permissions(self) của view
B. Đặt quy tắc trong validate(self, attrs)
C. Phương thức to_representation(self, instance)
D. Phương thức get_queryset(self) của view
Đáp án đúng: B

Câu 8: Hai request đồng thời đăng ký cùng username vượt qua kiểm tra serializer trước khi insert; biện pháp nào giữ tính duy nhất?
A. Ràng buộc unique trong DB và bắt lỗi trùng
B. Chỉ bật phân trang cho endpoint tạo tài khoản
C. Chỉ thêm required=True trong serializer field
D. Chỉ chạy validate_username trên từng request
Đáp án đúng: A

Câu 9: Đối với PATCH chỉ thay số điện thoại, làm thế nào để không bắt buộc gửi lại các trường còn lại?
A. Khởi tạo serializer với many=True khi cập nhật
B. Khởi tạo serializer với allow_null=True cho tất cả
C. Dùng partial=True cho PATCH để bỏ các field thiếu
D. Khởi tạo serializer với read_only=True cho cả object
Đáp án đúng: C

Câu 10: Endpoint tạo đơn hàng kèm nhiều dòng chi tiết lồng nhau, ModelSerializer mặc định có hỗ trợ lưu nested writable tự động không?
A. Chỉ bật many=True cho serializer gốc là đủ
B. Tự triển khai create() để ghi dữ liệu con
C. Chỉ dùng read_only_fields để lưu dữ liệu con
D. Chỉ đặt depth=1 là đủ để lưu mọi quan hệ
Đáp án đúng: B

Câu 11: Khi model có nhiều field, ưu điểm chính của ModelSerializer so với Serializer cơ bản là gì?
A. Tự sinh fields và validators từ model
B. Tự tạo permission cho mọi bản ghi của người dùng
C. Tự sinh token truy cập cho mọi endpoint API
D. Tự phân trang queryset theo cấu hình database
Đáp án đúng: A

Câu 12: Trong ModelSerializer, muốn ngăn client sửa trường owner nhưng vẫn trả owner ra response, cách cấu hình nào đúng?
A. Đặt owner vào permission_classes của Meta
B. Đặt owner vào throttle_classes của Meta
C. Đưa owner vào write_only_fields của Meta
D. Dùng read_only_fields cho owner trong Meta
Đáp án đúng: D

Câu 13: Một field tùy biến nhận chuỗi định dạng đặc biệt và chuyển thành dữ liệu Python; nên triển khai phương thức nào?
A. perform_create() để biến đổi dữ liệu field
B. to_representation() để giải mã dữ liệu đầu vào
C. filter_queryset() để biến đổi dữ liệu field
D. Dùng to_internal_value() để giải mã giá trị
Đáp án đúng: D

Câu 14: Serializer cần xem request hiện tại để xử lý URL và thuộc tính liên quan người dùng; có thể nhận nó qua đâu?
A. Trường permission_classes ở serializer
B. Truyền request qua context của serializer
C. Trường filter_backends ở serializer
D. Trường lookup_field khi đăng ký router
Đáp án đúng: B

Câu 15: Một HyperlinkedModelSerializer trả URL tương đối thiếu host trong ngữ cảnh bất thường; cần xem điều gì?
A. Cấu hình pagination_class trong serializer
B. Tham số page_size được truyền vào serializer
C. Đưa request vào context khi tạo serializer
D. Cấu hình ordering_fields trong serializer
Đáp án đúng: C

Câu 16: Muốn hiển thị giá trị được tính bằng một phương thức không nhận từ client, có thể dùng trường nào?
A. ListField cho giá trị chỉ đọc từ method
B. HiddenField cho giá trị chỉ đọc từ method
C. PrimaryKeyRelatedField cho giá trị chỉ đọc
D. Dùng SerializerMethodField chỉ để đọc
Đáp án đúng: D

Câu 17: Một API trả về tập hợp model instances thay vì một instance; serializer cần cấu hình gì khi khởi tạo?
A. Đặt partial=True để serialize tập đối tượng
B. Đặt required=True để serialize tập đối tượng
C. Dùng many=True để serialize cả danh sách model
D. Đặt allow_empty=False để serialize tập đối tượng
Đáp án đúng: C

Câu 18: Lỗi validate của serializer trong APIView nên trở thành phản hồi chuẩn DRF thế nào?
A. Gọi errors(raise_exception=True) để phát 400
B. Gọi is_valid(raise_exception=True) trước save()
C. Gọi data(raise_exception=True) để phát 400
D. Gọi save(raise_exception=True) để phát 400
Đáp án đúng: B

Câu 19: Serializer đọc tên tác giả qua quan hệ ngoại trong danh sách bài viết và gây nhiều query; nên xem giải pháp nào?
A. Đổi serializer thành read_only để tải tác giả
B. Chỉ dùng partial=True để tải quan hệ tác giả
C. Dùng queryset.select_related() cho tác giả
D. Đổi lookup_field thành slug để tải tác giả
Đáp án đúng: C

Câu 20: Một field quan hệ nhận khóa ID từ client và cần kiểm tra model đích; trường nào phù hợp nhất?
A. SerializerMethodField với queryset phù hợp
B. PrimaryKeyRelatedField có queryset hợp lệ
C. ReadOnlyField với queryset phù hợp
D. StringRelatedField với queryset phù hợp
Đáp án đúng: B

Câu 21: Khi dùng APIView xử lý GET và POST theo cách trực tiếp, nên khai báo các phương thức nào?
A. Định nghĩa retrieve() và destroy() trên lớp APIView
B. Dùng get() và post() cho các HTTP method ở APIView
C. Định nghĩa list() và create() trên lớp APIView
D. Định nghĩa filter() và paginate() trên lớp APIView
Đáp án đúng: B

Câu 22: Một endpoint cần liệt kê tài nguyên bằng GET và tạo mới bằng POST với generic view; lớp nào phù hợp?
A. ListCreateAPIView cung cấp GET danh sách và POST
B. DestroyAPIView cho danh sách và tạo bản ghi
C. RetrieveAPIView cho danh sách và tạo bản ghi
D. UpdateAPIView cho danh sách và tạo bản ghi
Đáp án đúng: A

Câu 23: Endpoint chi tiết hỗ trợ đọc, sửa và xóa một bản ghi; generic view nào cung cấp các thao tác này?
A. CreateAPIView cho một đối tượng đã xác định
B. ListCreateAPIView cho toàn bộ đối tượng hiện có
C. ListAPIView cho tất cả các đối tượng hiện có
D. RetrieveUpdateDestroyAPIView cho một đối tượng
Đáp án đúng: D

Câu 24: Một API chỉ được trả đơn hàng thuộc người đang đăng nhập; vị trí nào nên lọc tập dữ liệu?
A. Lọc theo request.user trong get_queryset()
B. Chỉ ẩn các bản ghi khác trong React frontend
C. Chỉ dùng serializer để bỏ trường owner đầu ra
D. Chỉ kiểm tra role của người dùng tại router
Đáp án đúng: A

Câu 25: Client gửi owner ID của người khác trong POST tạo dự án; view nên gán chủ sở hữu bằng cách nào?
A. Tin owner do client truyền nếu request có token hợp lệ
B. Chỉ đặt allow_null=False trên trường owner trong model
C. Gọi save(owner=request.user) ở perform_create()
D. Lưu owner từ query parameter ở URL do client cung cấp
Đáp án đúng: C

Câu 26: Trong generic detail view, get_object() dùng cơ chế gì để kiểm quyền trên đối tượng đã tìm thấy?
A. Chỉ chạy has_permission() mà không xét đối tượng
B. Chỉ áp dụng authentication mà bỏ kiểm tra quyền
C. Dùng check_object_permissions() trong get_object()
D. Chỉ dùng serializer.validate() để kiểm tra chủ sở hữu
Đáp án đúng: C

Câu 27: Khi list endpoint phải loại bản ghi không thuộc người dùng, vì sao chỉ viết has_object_permission() chưa đủ?
A. List không tự kiểm tra quyền trên từng object trả về
B. List luôn dùng check_object_permissions cho từng dòng
C. Router tự lọc danh sách theo user từ JWT token
D. Serializer tự loại các bản ghi thiếu quyền đọc
Đáp án đúng: A

Câu 28: Một ViewSet chỉ khai báo get_queryset() động, không có queryset ở mức class; router cần khai báo thêm gì?
A. Đặt serializer_class khi register ViewSet
B. Truyền basename khi đăng ký router
C. Đặt lookup_url_kwarg khi register ViewSet
D. Đặt pagination_class khi register ViewSet
Đáp án đúng: B

Câu 29: Khi cần đủ list, retrieve, create, update và destroy với ít mã, nên kế thừa lớp nào?
A. GenericAPIView không thêm mixin để có CRUD
B. APIView mặc định tự sinh action CRUD
C. ReadOnlyModelViewSet để có đủ CRUD
D. ModelViewSet để có sẵn các action CRUD
Đáp án đúng: D

Câu 30: Muốn thêm URL hành động confirm cho riêng một đơn hàng trong ViewSet, cấu hình nào hợp lý?
A. Dùng @action(methods=[]) để xử lý mọi yêu cầu
B. Dùng @action(detail=False) cho hành động theo ID
C. Dùng @action(detail=True) cho hành động theo ID
D. Dùng @action(url_path=None) để tự bắt mọi ID
Đáp án đúng: C

Câu 31: Trong DRF, authentication và permission khác nhau chủ yếu ở điều gì?
A. Authentication chỉ áp dụng POST, permission chỉ GET
B. Authentication thay validator, permission thay serializer
C. Authentication xác định danh tính, permission xét quyền
D. Authentication lọc queryset, permission xử lý JSON
Đáp án đúng: C

Câu 32: Một API dùng SessionAuthentication và thao tác POST có phiên đăng nhập; yêu cầu bảo vệ bổ sung nào thường áp dụng?
A. Kiểm tra CSRF với POST có phiên đăng nhập
B. Chỉ cần CORS cho mọi domain gửi request kèm cookie
C. Chỉ cần bật pagination để tránh request nguy hiểm
D. Chỉ cần JWT query parameter để không phải gửi cookie
Đáp án đúng: A

Câu 33: Với TokenAuthentication mặc định của DRF, header nào thường dùng để gửi khóa?
A. Cookie với tiền tố Session và giá trị khóa
B. X-Authorization với tiền tố Bearer và giá trị khóa
C. Authorization với tiền tố Basic và giá trị khóa
D. Authorization với tiền tố Token và giá trị khóa
Đáp án đúng: D

Câu 34: Muốn người chưa đăng nhập được đọc nhưng phải đăng nhập để ghi, permission có sẵn nào phù hợp?
A. IsAuthenticated luôn mở đọc và chặn ghi nếu ẩn danh
B. IsAuthenticatedOrReadOnly cho method an toàn
C. AllowAny tự buộc đăng nhập khi có POST hoặc PATCH
D. IsAdminUser tự mở GET mà không cần đăng nhập
Đáp án đúng: B

Câu 35: Trong custom permission, hook nào nhận cả request, view và obj để quyết định quyền chi tiết?
A. perform_update() cho đối tượng cụ thể
B. Dùng hook has_object_permission() để xét obj
C. filter_queryset() cho đối tượng cụ thể
D. has_permission() cho đối tượng cụ thể
Đáp án đúng: B

Câu 36: Một danh sách tài liệu có object permission riêng nhưng view không lọc queryset; DRF có tự gọi object permission cho từng item không?
A. Có, pagination tự lọc item không đủ quyền đọc
B. Có, serializer tự gọi kiểm quyền trên từng item
C. Có, router tự gọi object permission với mọi item
D. Không, list phải tự lọc theo quyền của mỗi user
Đáp án đúng: D

Câu 37: Một ModelViewSet yêu cầu quyền khác nhau giữa list và destroy; có thể chọn permission theo action ở đâu?
A. Ghi đè get_paginated_response() theo method
B. Dùng get_permissions() theo self.action
C. Ghi đè get_renderer_context() theo queryset
D. Ghi đè get_serializer() dựa trên self.data
Đáp án đúng: B

Câu 38: Một detail endpoint giới hạn get_queryset() theo owner; request của người khác tới ID có thật sẽ thường nhận gì?
A. Bỏ qua get_queryset() và luôn trả serializer instance
B. Tự động cấp quyền đọc tạm thời và trả HTTP 200
C. Đổi quyền owner của bản ghi để cho phép truy cập
D. Không thấy trong queryset có quyền nên trả 404
Đáp án đúng: D

Câu 39: Một API đã cấu hình throttle theo user; tại sao vẫn cần permission kiểm tra người dùng?
A. Throttle tự tạo mã thông báo an toàn cho mỗi user
B. Throttle tự bảo vệ mọi đối tượng khi list dữ liệu
C. Throttle thay thế quyền đọc nếu request dưới hạn mức
D. Throttle hạn chế tần suất, không cấp quyền dữ liệu
Đáp án đúng: D

Câu 40: Một API bật CORS đúng nguồn browser nhưng bỏ permission theo đối tượng; rủi ro nào vẫn tồn tại?
A. CORS tự giới hạn mọi user vào queryset riêng của họ
B. CORS tự xác thực Bearer token mà server không cần xét
C. Client đã xác thực vẫn đọc dữ liệu vượt quyền sở hữu
D. CORS tự chặn truy cập từ mọi HTTP client ngoài browser
Đáp án đúng: C

Câu 41: API cho phép lọc hóa đơn theo trạng thái và ngày từ query string, dùng django-filter; cấu hình nào phù hợp?
A. DjangoFilterBackend cùng filterset_fields hoặc FilterSet
B. PageNumberPagination cùng page_size để lọc ngày
C. OrderingFilter cùng ordering_fields để lọc ngày
D. SearchFilter cùng search_fields để lọc chính xác
Đáp án đúng: A

Câu 42: Muốn tìm kiếm từ khóa trong title và description của bài viết bằng DRF, nên cấu hình gì?
A. OrderingFilter và khai báo danh sách search_fields
B. LimitOffsetPagination và khai báo search_fields
C. SearchFilter và khai báo danh sách search_fields
D. SessionAuthentication và khai báo search_fields
Đáp án đúng: C

Câu 43: API cho phép client sắp xếp theo giá nhưng không muốn mở sắp xếp mọi cột; nên cấu hình gì?
A. CursorPagination với permission_classes giới hạn
B. OrderingFilter với ordering_fields giới hạn
C. DjangoFilterBackend với filterset_fields giới hạn
D. SearchFilter với search_fields giới hạn
Đáp án đúng: B

Câu 44: Trong generic list view, bộ lọc và phân trang nên áp dụng lên tập dữ liệu theo thứ tự nào?
A. Lọc queryset trước, rồi phân trang tập kết quả
B. Serialize toàn bộ tập, rồi lọc JSON trong Python
C. Phân trang trước, rồi lọc trong từng trang đã lấy
D. Chỉ sắp xếp serializer mà không lọc queryset
Đáp án đúng: A

Câu 45: Một ứng dụng cần đánh số trang bằng query parameter page; lớp phân trang nào phù hợp nhất?
A. SearchFilter sử dụng tham số page
B. LimitOffsetPagination sử dụng tham số page
C. PageNumberPagination sử dụng tham số page
D. CursorPagination sử dụng tham số page
Đáp án đúng: C

Câu 46: Client muốn chỉ định số bản ghi và vị trí bắt đầu bằng limit và offset; nên dùng lớp nào?
A. LimitOffsetPagination cho limit, offset
B. CursorPagination cho limit và offset
C. PageNumberPagination cho limit và offset
D. OrderingFilter cho limit và offset
Đáp án đúng: A

Câu 47: Feed sự kiện thêm bản ghi mới liên tục, cần giảm lỗi trùng hoặc bỏ sót khi duyệt trang; cách nào phù hợp?
A. CursorPagination với ordering nhất quán
B. PageNumberPagination với page index tăng dần
C. Không phân trang và trả toàn bộ mỗi lần
D. LimitOffsetPagination với offset cố định
Đáp án đúng: A

Câu 48: Danh sách có bản ghi mới chèn lên đầu, client dùng offset và thấy một hàng lặp ở trang kế; nên xem xét gì?
A. Tăng offset thêm một để tránh lặp khi chèn
B. Bỏ ordering để truy vấn giữ thứ tự gốc
C. Tăng page_size cho đến khi hết bản ghi
D. Dùng cursor và ordering ổn định cho feed
Đáp án đúng: D

Câu 49: API cho phép client đổi page_size nhưng phải giới hạn tải lớn; cấu hình nào kiểm soát mức tối đa?
A. page_size_query_param kết hợp max_page_size
B. page_size_query_param kết hợp lookup_field
C. page_size_query_param kết hợp serializer_context
D. page_size_query_param kết hợp permission_classes
Đáp án đúng: A

Câu 50: Muốn đưa phiên bản API thành một phần của URL như /v1/orders/, nên chọn cơ chế nào?
A. AcceptHeaderVersioning với version ở URL path
B. QueryParameterVersioning với version trong path
C. URLPathVersioning với version trong URL path
D. NamespaceVersioning với version ở header
Đáp án đúng: C

Câu 51: Ứng dụng dùng Accept header có tham số version để phân biệt hợp đồng API; lớp nào phù hợp?
A. NamespaceVersioning theo media type request
B. URLPathVersioning theo media type của request
C. QueryParameterVersioning theo media type request
D. AcceptHeaderVersioning nhận version ở Accept
Đáp án đúng: D

Câu 52: Một endpoint phải dùng serializer khác theo phiên bản đã thương lượng; view có thể đọc phiên bản ở đâu?
A. Lấy request.user để chọn phiên bản hiện hành
B. Lấy phiên bản từ request.version trong view
C. Lấy request.method để chọn phiên bản hiện hành
D. Lấy request.path_info làm số phiên bản mặc định
Đáp án đúng: B

Câu 53: Tài liệu OpenAPI hiện bỏ sót yêu cầu xác thực cho endpoint thanh toán; phần mô tả nào cần bổ sung?
A. Tên trường tìm kiếm và bộ lọc của operation
B. Pagination schema và page_size của operation
C. Thứ tự sắp xếp và trường ordering của operation
D. Security scheme và yêu cầu bảo vệ của operation
Đáp án đúng: D

Câu 54: Schema OpenAPI ghi response 200 là một object, nhưng list endpoint thực tế trả cấu trúc có phân trang; nên sửa gì?
A. Chỉ khai báo request body trong response schema
B. Chỉ thêm example một object vào response schema
C. Mô tả response phân trang và item schema
D. Chỉ thay operationId không thay response schema
Đáp án đúng: C

Câu 55: API đổi khóa tài nguyên từ ID số sang slug và breaking client cũ; cách quản lý thay đổi nào phù hợp?
A. Chỉ đổi lookup_field trên server, giữ schema cũ
B. Chỉ thêm filter_backends mà không đổi hợp đồng
C. Chỉ đổi response 200 thành 201 cho mọi client
D. Phát hành version hợp đồng và hỗ trợ chuyển tiếp
Đáp án đúng: D

Câu 56: Danh sách sách có quan hệ ForeignKey đến tác giả, mỗi sách cần tên tác giả; tối ưu ORM nào phù hợp?
A. defer để luôn tải đầy đủ quan hệ tác giả
B. Dùng select_related cho quan hệ tác giả
C. annotate để tự join mọi field của tác giả
D. prefetch_related chỉ dành cho trường số nguyên
Đáp án đúng: B

Câu 57: Danh sách nhóm có nhiều thành viên quan hệ ManyToMany; muốn giảm số query khi serialize thành viên nên dùng gì?
A. prefetch_related cho quan hệ nhiều thành viên
B. select_related cho quan hệ ManyToMany trực tiếp
C. distinct để tự nạp thành viên vào bộ nhớ
D. only cho quan hệ nhiều thành viên bắt buộc
Đáp án đúng: A

Câu 58: SerializerMethodField truy vấn số bình luận riêng cho từng bài trong trang list; cách giảm N+1 nào phù hợp?
A. Dùng request.query_params để tính số bình luận
B. Annotate Count trong queryset rồi sử dụng
C. Chuyển mỗi bài qua serializer mới có depth=3
D. Gọi Model.objects.count() cho mỗi bài riêng
Đáp án đúng: B

Câu 59: Một serializer đọc thông tin quan hệ và gây N+1 mặc dù đã bật pagination; điểm nào cần tối ưu?
A. Tên biến response.data của serializer được trả
B. Số lượng router được đăng ký trong ứng dụng
C. Tối ưu queryset của view theo quan hệ
D. Thứ tự authentication_classes của endpoint
Đáp án đúng: C

Câu 60: Một API liệt kê hàng nghìn đơn và muốn đo số query sau khi thêm nested serializer; kiểm thử nào có ích?
A. Chỉ xem tổng số file Python được import vào view
B. Chỉ đo thời gian tải CSS của trang quản trị
C. Chỉ đo số dòng JSON trả về mà không đo database
D. Đo số query của endpoint trên dữ liệu đại diện
Đáp án đúng: D

Câu 61: Đội phát triển cần kiểm thử endpoint DRF có truy cập database và xác thực, lớp test nào thuận tiện?
A. SerializerMethodField tạo request thử ở mỗi test
B. SimpleTestCase tự mở database và gửi request DRF
C. APIView tự chạy test khi router được khởi tạo
D. APITestCase với APIClient để gọi endpoint
Đáp án đúng: D

Câu 62: Muốn thử endpoint với APIClient mà không đi qua đăng nhập thật trong mỗi case, phương thức nào hỗ trợ?
A. APIClient.force_authenticate(user=...)
B. APIClient.get_permissions(user=...) trong test
C. APIClient.get_queryset(user=...) trong test
D. APIClient.perform_create(user=...) trong test
Đáp án đúng: A

Câu 63: Khi dùng APIRequestFactory gọi view trong unit test, cách nào gán user đã xác thực vào request?
A. Gọi force_authenticate(request, user=...)
B. Gọi serializer.is_valid(request, user=...)
C. Gọi router.register(request, user=...)
D. Gọi pagination.paginate(request, user=...)
Đáp án đúng: A

Câu 64: API chỉ cho phép đọc tài liệu của chủ sở hữu; tập test nào phát hiện rõ lỗi IDOR?
A. Chỉ xác nhận endpoint không bị lỗi HTTP 500
B. Chỉ kiểm tra client nhận JSON có đúng schema
C. Chỉ thử user A đọc tài liệu do A tạo
D. Thử user A xem của A và user B xem của A
Đáp án đúng: D

Câu 65: Một detail endpoint che giấu tài nguyên bằng queryset theo user và trả 404 cho người khác; test nên xác nhận gì?
A. Mọi request có token đều nhận cùng dữ liệu
B. Mọi request bị cấm phải trả dữ liệu rỗng với 200
C. Tên tài liệu không cần bảo vệ trong response lỗi
D. Không rò rỉ nội dung khi truy cập trái phép
Đáp án đúng: D

Câu 66: Để gửi TokenAuthentication credential qua APIClient trong test, có thể cấu hình header bằng gì?
A. credentials(HTTP_HOST="Token ...")
B. credentials(HTTP_CONTENT_TYPE="Token ...")
C. Gọi credentials(HTTP_AUTHORIZATION=...)
D. credentials(HTTP_ACCEPT="Token ...")
Đáp án đúng: C

Câu 67: Client POST JSON chuẩn nhưng view không đọc được request.data như dự kiến; yếu tố nào cần kiểm tra?
A. Lookup field và pagination_class của view
B. Content-Type và parser_classes của view DRF
C. OrderingFilter và ordering_fields của view
D. Renderer context và schema view của API
Đáp án đúng: B

Câu 68: Client gửi Accept: application/json và DRF hỗ trợ nhiều kiểu phản hồi; thành phần nào quyết định biểu diễn?
A. Permission tương thích qua content negotiation
B. Renderer tương thích qua content negotiation
C. Throttle tương thích qua content negotiation
D. Parser tương thích qua content negotiation
Đáp án đúng: B

Câu 69: Endpoint tải tệp multipart/form-data cần parser nào để nhận tệp trong request.FILES?
A. MultiPartParser cho dữ liệu multipart có file
B. FormParser đơn lẻ cho dữ liệu multipart có file
C. JSONParser cho dữ liệu multipart có file
D. FileUploadParser bắt buộc cho mọi form multipart
Đáp án đúng: A

Câu 70: Tạo đơn hàng kèm dòng chi tiết, nếu ghi parent thành công rồi ghi child thất bại thì nên làm gì?
A. Chỉ đặt lookup_field trước khi lưu bản ghi
B. Chỉ gọi serializer.data trước khi lưu bản ghi
C. Chỉ bật pagination_class cho endpoint tạo
D. Bọc hai lệnh ghi bằng transaction.atomic()
Đáp án đúng: D

Câu 71: Hai request cùng thanh toán một đơn do client retry sau timeout; cơ chế nào giảm tạo giao dịch trùng?
A. Chỉ tăng serializer.depth để tái dùng transaction
B. Dùng idempotency key và lưu dấu xử lý request
C. Chỉ đổi GET thành POST ở endpoint thanh toán
D. Chỉ vô hiệu schema OpenAPI của endpoint
Đáp án đúng: B

Câu 72: Một view ghi xong bản ghi rồi phát sinh exception chưa được xử lý; biện pháp nào giữ toàn vẹn thao tác?
A. Quản lý transaction và rollback phần ghi thất bại
B. Chỉ thay JSONRenderer bằng TemplateHTMLRenderer
C. Chỉ giảm thời gian timeout của client API
D. Chỉ đặt DEFAULT_PAGINATION_CLASS trong settings
Đáp án đúng: A

Câu 73: Một API bị throttling theo cấu hình DRF và client đã vượt ngưỡng; mã HTTP nào thông thường được trả?
A. 403 Forbidden cho yêu cầu vượt hạn mức
B. 409 Conflict cho yêu cầu vượt hạn mức
C. 429 Too Many Requests cho yêu cầu vượt hạn mức
D. 412 Precondition Failed cho yêu cầu vượt hạn mức
Đáp án đúng: C

Câu 74: API chạy trên bốn worker nhưng throttle dùng cache memory từng process; cấu hình nào hợp lý để chia sẻ lượt đếm?
A. Dùng cache local riêng cho mỗi worker ứng dụng
B. Dùng serializer context để đồng bộ lượt đếm
C. Dùng biến Python toàn cục tại từng worker riêng
D. Dùng cache chung cho nhiều worker ứng dụng
Đáp án đúng: D

Câu 75: Một API mới không cấu hình permission mặc định và nhiều view quên khai báo permission_classes; cách siết mặc định nào phù hợp?
A. Đặt DEFAULT_PERMISSION_CLASSES theo chính sách đăng nhập
B. Đặt DEFAULT_PARSER_CLASSES theo chính sách đăng nhập
C. Đặt DEFAULT_RENDERER_CLASSES theo chính sách đăng nhập
D. Đặt DEFAULT_FILTER_BACKENDS theo chính sách đăng nhập
Đáp án đúng: A

Câu 76: Log reverse proxy hiện ghi giá trị Authorization của request DRF khi xảy ra lỗi; xử lý vận hành phù hợp là gì?
A. Tăng độ dài token rồi vẫn ghi đầy đủ vào log
B. Ẩn token và thông tin nhạy cảm trong log hệ thống
C. Lưu thêm toàn bộ refresh token để điều tra dễ hơn
D. Ghi credential của mọi request vào audit công khai
Đáp án đúng: B

Câu 77: Báo cáo phân trang cho phép client gửi ordering theo mọi field, kể cả cột quan hệ rất tốn query; nên làm gì?
A. Chỉ đổi paginator sang PageNumberPagination mặc định
B. Giới hạn ordering_fields hợp lệ, kiểm tra chi phí
C. Chỉ ghi response JSON thành văn bản không cấu trúc
D. Chỉ bật AllowAny để mọi user đều sắp xếp được
Đáp án đúng: B

Câu 78: API cache response danh sách của từng user nhưng chỉ dùng path làm cache key; nguy cơ nào có thể xảy ra?
A. TokenAuthentication tự xóa mọi cache theo phiên
B. Tất cả response trở thành HTTP 204 không nội dung
C. Lộ dữ liệu user này sang user khác qua cache
D. Mọi request tự chuyển về query của user hiện tại
Đáp án đúng: C

Câu 79: Khi nâng cấp API và database không thể deploy cùng lúc, chiến lược migration nào an toàn hơn?
A. Tắt authorization trong giai đoạn chuyển phiên bản
B. Bắt buộc deploy database và app trong một transaction
C. Đổi schema tương thích ngược trước khi deploy app
D. Xóa field cũ trước khi cập nhật các bản ứng dụng
Đáp án đúng: C

Câu 80: Trước phát hành phiên bản API mới, bộ kiểm tra nào chứng minh hợp đồng và an toàn truy cập?
A. Chỉ kiểm tra router đã đăng ký đủ số endpoint
B. Chỉ đọc file OpenAPI mà không gửi thử request
C. Chỉ chạy test serializer cho một dữ liệu hợp lệ
D. Test hợp đồng, xác thực và quyền object
Đáp án đúng: D
