Khi một yêu cầu HTTP đi qua Django rồi tới Django REST Framework, bạn sẽ giải thích thứ tự authentication, permission, throttle, parser và xử lý view như thế nào?
Đối với một API trả JSON nhưng cũng có thể nhận form-data, bạn sẽ lựa chọn parser và renderer theo hợp đồng dữ liệu và nhu cầu client ra sao?
Khi client gửi body có Content-Type không được API hỗ trợ, bạn sẽ phân biệt lỗi media type với lỗi trường dữ liệu trong serializer như thế nào?
Nếu một endpoint cần trả các mã 200, 201, 400 và 404, bạn sẽ thống nhất ý nghĩa và cấu trúc response trước khi viết view ra sao?
Đối với tài nguyên đơn hàng có định danh ổn định, bạn sẽ thiết kế URI, method và quan hệ giữa collection với detail endpoint như thế nào?
Khi client gửi lại một lệnh tạo tài nguyên sau timeout, bạn sẽ quyết định chính sách idempotency để không tạo dữ liệu trùng như thế nào?
Trong API cập nhật đơn hàng, bạn sẽ phân biệt ngữ nghĩa PUT và PATCH với cơ chế partial update của serializer ra sao?
Nếu một endpoint xóa tài nguyên nhưng vẫn trả toàn bộ representation cũ, bạn sẽ xem xét status code và tính nhất quán hợp đồng HTTP như thế nào?
Khi cần phân biệt tài nguyên không tồn tại với tài nguyên không được phép truy cập, bạn sẽ cân nhắc chính sách trả 404 và 403 sao cho không lộ dữ liệu ra sao?
Đối với API có client trên nhiều phiên bản ứng dụng, bạn sẽ xác định thay đổi nào là breaking change và cách bảo trì hợp đồng phản hồi như thế nào?
Khi serializer có trường chỉ xuất hiện ở response và trường bí mật chỉ được nhận lúc tạo mới, bạn sẽ thiết lập read_only và write_only thế nào để tránh rò rỉ?
Một ModelSerializer tự suy ra trường từ Django model nhưng model bổ sung thuộc tính nội bộ mới, bạn sẽ giới hạn tập trường công khai để tránh overexposure như thế nào?
Đối với serializer của tài nguyên đơn hàng chứa giá trị tổng tiền do server tính, bạn sẽ ngăn client tự ghi đè trường này mà vẫn trả được giá trị ở response ra sao?
Khi phải nhận dữ liệu từ hệ thống ngoài với cấu trúc không tương ứng trực tiếp model, bạn sẽ chọn Serializer thuần hay ModelSerializer theo tiêu chí nào?
Nếu serializer nhận số lượng hàng hóa âm hoặc vượt giới hạn, bạn sẽ phân biệt field-level validation với object-level validation ra sao?
Đối với khoảng đặt chỗ có start_time và end_time, bạn sẽ kiểm tra điều kiện liên trường ở serializer và quy tắc nghiệp vụ ở service thế nào?
Khi một serializer nhận dữ liệu dạng chuỗi thời gian có múi giờ, bạn sẽ xác định cách chuẩn hóa và bảo toàn ý nghĩa thời điểm giữa client và server như thế nào?
Nếu client gửi chuỗi rỗng cho trường có thể null, bạn sẽ kiểm tra sự khác biệt giữa blank, null và giá trị không được gửi trong DRF ra sao?
Trong thao tác PATCH, bạn sẽ phân biệt một thuộc tính bị bỏ qua hoàn toàn với thuộc tính được gửi explicit null để tránh xóa nhầm dữ liệu như thế nào?
Khi serializer thực hiện update một tài nguyên có quan hệ nhiều-nhiều, bạn sẽ xác định ý nghĩa thay thế toàn bộ danh sách so với thêm bớt từng phần ra sao?
Nếu client gửi danh sách các mục con lồng nhau và muốn tạo cả cha lẫn con, bạn sẽ thiết kế writable nested serializer và transaction để tránh lưu dở dang như thế nào?
Đối với quan hệ giữa bài viết và tác giả, bạn sẽ so sánh PrimaryKeyRelatedField, SlugRelatedField và nested representation theo hợp đồng client ra sao?
Khi một API trả nested dữ liệu rất sâu, bạn sẽ đánh giá ảnh hưởng tới kích thước response, số truy vấn và khả năng thay đổi schema như thế nào?
Nếu client được phép chọn trường nào cần trả về, bạn sẽ xây danh sách field được phép để tránh lộ trường nhạy cảm hoặc làm phát sinh truy vấn không kiểm soát ra sao?
Trong serializer có SerializerMethodField gọi cơ sở dữ liệu cho từng dòng, bạn sẽ nhận diện N+1 query và đưa phép tính sang truy vấn tổng hợp thế nào?
Khi cần trả một trường được định dạng khác nhau theo locale của client, bạn sẽ truyền context cho serializer mà không gắn trạng thái dùng chung giữa request ra sao?
Nếu một serializer cần biết request.user để lọc tập lựa chọn khóa ngoại, bạn sẽ phân biệt kiểm tra ở validation với kiểm soát quyền ở queryset như thế nào?
Đối với dữ liệu nhập có số thập phân là giá tiền, bạn sẽ cấu hình độ chính xác DecimalField và tránh mất chính xác do số thực như thế nào?
Khi một API nhận ngày theo định dạng do đối tác quy định, bạn sẽ quản lý input_formats và thông báo lỗi để không làm sai dữ liệu lịch như thế nào?
Nếu một trường có nhiều giá trị lựa chọn nhưng mỗi phiên bản client chỉ hỗ trợ một số giá trị, bạn sẽ quản lý ChoiceField và khả năng tương thích như thế nào?
Trong serializer tạo tài khoản, bạn sẽ xử lý mật khẩu để không lưu thẳng giá trị raw và không trả lại dữ liệu bí mật trong response ra sao?
Khi client gửi ID của một object tồn tại nhưng thuộc tenant khác, bạn sẽ thiết kế validation relation để ngăn liên kết chéo tenant như thế nào?
Nếu cập nhật partial làm serializer kiểm tra uniqueness theo cách khác tạo mới, bạn sẽ xử lý ngữ cảnh instance và các trường định danh như thế nào?
Đối với bản ghi có quy tắc duy nhất trên cặp hai trường, bạn sẽ phối hợp validator và ràng buộc database để tránh race condition ra sao?
Khi serializer trả lỗi nested field rất dài, bạn sẽ chuẩn hóa mã lỗi, đường dẫn trường và thông điệp theo hợp đồng API để client hiểu được như thế nào?
Nếu một hành động bulk create có 200 phần tử nhưng 3 phần tử sai, bạn sẽ xác định ngữ nghĩa thành công toàn bộ hay một phần và cách trả lỗi như thế nào?
Đối với ảnh upload trong serializer, bạn sẽ phân biệt xác thực kích thước tệp, kiểu nội dung khai báo và nội dung tệp thực tế để bảo vệ hệ thống ra sao?
Khi một trường đầu vào chứa HTML do người dùng soạn, bạn sẽ phân biệt validation, sanitization và output escaping theo ngữ cảnh sử dụng như thế nào?
Nếu hai serializer dùng chung thông tin người dùng nhưng một endpoint chỉ cần bản tóm tắt, bạn sẽ tổ chức serializer tái sử dụng mà không phình response như thế nào?
Khi chuyển định dạng model nội bộ sang JSON công khai, bạn sẽ giữ hợp đồng API ổn định trong lúc refactor schema cơ sở dữ liệu như thế nào?
Đối với quy trình tạo object có bước gửi email sau khi lưu, bạn sẽ quyết định việc ghi dữ liệu, transaction và thời điểm phát side effect như thế nào?
Khi cần chọn giữa APIView và generic class-based view cho một endpoint CRUD đơn giản, bạn sẽ đánh giá lượng boilerplate, hook và khả năng tùy chỉnh ra sao?
Đối với danh sách tài nguyên có serializer và queryset chuẩn, bạn sẽ tận dụng ListAPIView thay vì viết lại toàn bộ logic trong APIView như thế nào?
Nếu RetrieveUpdateDestroyAPIView phải dùng serializer khác giữa đọc và ghi, bạn sẽ lựa chọn get_serializer_class theo HTTP method và hợp đồng API ra sao?
Khi ViewSet phục vụ cả list, retrieve, create, update và delete, bạn sẽ mô tả cách action được xác định và liên hệ với router như thế nào?
Trong một ViewSet có custom action để đánh dấu đơn hàng đã giao, bạn sẽ chọn detail action, method và ràng buộc quyền cho endpoint như thế nào?
Nếu một custom action của ViewSet trả dữ liệu từ nhiều nguồn nhưng vẫn bị áp serializer mặc định dành cho model, bạn sẽ thiết kế serializer riêng ở đúng điểm như thế nào?
Khi một router sinh đường dẫn detail dựa vào lookup_field, bạn sẽ điều chỉnh lookup URL và truy vấn để dùng public slug thay cho primary key ra sao?
Nếu hai ViewSet tạo ra route trùng nhau do đăng ký prefix giống nhau, bạn sẽ kiểm tra router registration và namespace theo thứ tự nào?
Trong API có nested URL dạng projects/{project_id}/tasks/{id}, bạn sẽ ràng buộc task với project ngay trong get_queryset và get_object như thế nào?
Khi một generic view dùng get_queryset theo request.user, bạn sẽ giải thích vì sao không nên giữ queryset đã đánh giá sẵn trên thuộc tính lớp ra sao?
Nếu endpoint detail ghi đè get_object nhưng quên bước kiểm tra object permission, bạn sẽ phát hiện và sửa lỗ hổng phân quyền như thế nào?
Đối với ViewSet dùng get_permissions khác nhau cho list và destroy, bạn sẽ xây quy tắc lựa chọn permission theo action và kiểm thử như thế nào?
Khi endpoint list có thể trả hàng nghìn object nhưng detail chỉ trả một object, bạn sẽ thiết kế get_queryset với select_related và prefetch_related theo từng action ra sao?
Nếu APIView phải xử lý cùng một lỗi ở nhiều method, bạn sẽ cân nhắc chuyển logic dùng chung sang service, mixin hoặc exception handler thế nào?
Khi một endpoint thực hiện công việc lâu như xuất báo cáo, bạn sẽ thiết kế phản hồi khởi tạo job và endpoint theo dõi tiến độ thay vì giữ request đồng bộ ra sao?
Trong một ViewSet, bạn sẽ phân biệt perform_create và create khi cần gắn owner từ request.user nhưng vẫn giữ logic HTTP response mặc định như thế nào?
Nếu một API có form multipart chứa file và JSON metadata, bạn sẽ cấu hình parser và serializer để xử lý đồng nhất trên các view ra sao?
Khi action detail yêu cầu đặt hàng ở trạng thái nhất định trước khi thực thi, bạn sẽ tách kiểm tra nghiệp vụ khỏi phân quyền object như thế nào?
Đối với một route nội bộ có thể chưa ổn định, bạn sẽ quyết định dùng riêng ViewSet/router hoặc APIView để không tạo thêm các HTTP method ngoài ý muốn như thế nào?
Khi cần trả URL của tài nguyên liên quan bằng HyperlinkedModelSerializer, bạn sẽ kiểm tra request context, route name và reverse URL như thế nào?
Nếu client yêu cầu sắp xếp theo thuộc tính không được expose, bạn sẽ tránh truyền thẳng tên field từ query string vào ORM như thế nào?
Khi một ViewSet có danh sách và custom action đều dùng filter backend, bạn sẽ kiểm tra tác động của lọc lên việc lấy object detail như thế nào?
Nếu hệ thống yêu cầu ghi audit theo từng thao tác cập nhật, bạn sẽ chọn ranh giới ghi log nghiệp vụ quanh serializer.save và database transaction ra sao?
Đối với API có nhiều cấu hình phân quyền mặc định và riêng từng view, bạn sẽ xác định độ ưu tiên giữa global REST_FRAMEWORK settings với thuộc tính lớp như thế nào?
Khi client gửi credentials ở request, bạn sẽ giải thích quá trình authentication_classes thiết lập request.user và request.auth trước khi permission được đánh giá ra sao?
Nếu hệ thống vừa hỗ trợ SessionAuthentication vừa hỗ trợ token, bạn sẽ xem xét thứ tự authenticator và hành vi khi một cơ chế trả lỗi như thế nào?
Đối với ứng dụng web dùng SessionAuthentication, bạn sẽ giải thích vai trò CSRF trong những request thay đổi trạng thái và cách kiểm thử bảo vệ ra sao?
Khi API dùng token truy cập qua header, bạn sẽ xác định yêu cầu kiểm tra thời hạn, chữ ký và scope ở tầng xác thực tương ứng như thế nào?
Nếu request không có thông tin xác thực nhưng endpoint chỉ dành cho thành viên, bạn sẽ phân biệt 401 và 403 theo authenticator và header phản hồi ra sao?
Trong hệ thống có các vai trò thành viên, quản trị viên và chủ sở hữu, bạn sẽ tổ chức BasePermission để không phân tán điều kiện vai trò ở từng serializer như thế nào?
Khi quyền xem object phụ thuộc owner, bạn sẽ triển khai has_object_permission cùng cách lấy object sao cho kiểm tra được kích hoạt như thế nào?
Nếu một user không được xem object nhưng endpoint list trả tất cả object từ model, bạn sẽ giải thích vì sao object permission không tự lọc mọi dòng của queryset như thế nào?
Đối với dữ liệu theo tenant, bạn sẽ đặt lọc queryset theo tenant tại tầng nào để tránh lộ số lượng và ID object ở list endpoint ra sao?
Khi một endpoint create cần gắn tổ chức của người dùng hiện tại, bạn sẽ kiểm tra giới hạn quyền trước lúc lưu và ngăn client tự chọn tenant khác như thế nào?
Nếu người dùng đổi owner_id trong request PATCH, bạn sẽ thiết kế field read-only và kiểm tra quyền cập nhật để tránh chiếm quyền tài nguyên như thế nào?
Trong một endpoint nested có task thuộc project, bạn sẽ xác thực quyền trên cả project và task trước khi cập nhật như thế nào?
Khi một người có quyền đọc hồ sơ nhưng không được sửa thông tin nhạy cảm, bạn sẽ tách serializer field-level restriction và permission nghiệp vụ theo thao tác ra sao?
Đối với thao tác bulk delete nhiều object, bạn sẽ áp object permission cho từng phần tử thay vì chỉ kiểm tra quyền ở endpoint chung như thế nào?
Nếu một custom action trong ViewSet không gọi get_object mà tự truy vấn model, bạn sẽ kiểm tra lỗ hổng bỏ qua object-level permission ra sao?
Khi dữ liệu liên quan được đưa vào nested serializer, bạn sẽ ngăn việc lộ thông tin của object mà user không có quyền xem như thế nào?
Đối với endpoint search trả gợi ý tên khách hàng, bạn sẽ áp giới hạn tenant và quyền tìm kiếm trước khi đánh giá từ khóa như thế nào?
Nếu client dò các ID liên tiếp và quan sát 403 khác 404, bạn sẽ phân tích rủi ro tiết lộ sự tồn tại của tài nguyên và chính sách phản hồi như thế nào?
Khi một user có nhiều nhóm quyền chồng lấn, bạn sẽ định nghĩa quy tắc AND/OR cho permission classes để kết quả không phụ thuộc thứ tự kiểm tra như thế nào?
Đối với API dành cho nhân viên hỗ trợ, bạn sẽ thiết kế cơ chế cấp quyền tạm, audit và giới hạn dữ liệu xem được khi hỗ trợ người dùng khác ra sao?
Nếu ứng dụng cho phép thay đổi mật khẩu qua API, bạn sẽ tách xác thực người dùng hiện tại, kiểm tra mật khẩu cũ và bảo vệ thông tin trả về như thế nào?
Khi cần giới hạn số request theo user để công bằng tài nguyên, bạn sẽ lựa chọn throttle scope và key phù hợp với danh tính đã xác thực ra sao?
Nếu nhiều người dùng đi qua cùng một proxy và chỉ dùng IP làm khóa throttle, bạn sẽ phân tích hệ quả chia sẻ hạn mức và cách xác định client IP đáng tin cậy như thế nào?
Đối với DRF throttling chạy trên cache có nhiều worker, bạn sẽ đánh giá giới hạn về độ chính xác và vì sao throttle không phải biện pháp chống tấn công duy nhất ra sao?
Khi hai endpoint có mức chi phí rất khác nhau, bạn sẽ thiết kế throttle riêng cho endpoint nặng mà không làm chặn toàn bộ thao tác nhẹ như thế nào?
Nếu API nhận request từ trình duyệt qua miền khác, bạn sẽ phân biệt cấu hình CORS với authentication và object-level authorization như thế nào?
Đối với endpoint gửi dữ liệu cá nhân, bạn sẽ kiểm tra TLS, cache control và log field để giảm rủi ro lộ dữ liệu ngoài quyền truy cập như thế nào?
Khi có nhiều authentication backend trong Django và DRF, bạn sẽ phân biệt bước đăng nhập tạo user với bước xác thực từng request API như thế nào?
Nếu một endpoint công khai dùng AllowAny nhưng dữ liệu truy vấn lại chứa bản ghi nội bộ, bạn sẽ kiểm tra phạm vi dữ liệu trả về ngoài permission class như thế nào?
Khi một serializer cho phép ghi quan hệ khóa ngoại bằng ID, bạn sẽ xác thực quyền đối với object đích chứ không chỉ kiểm tra ID tồn tại như thế nào?
Đối với API truy cập dữ liệu theo người dùng, bạn sẽ xây kịch bản kiểm thử chứng minh hai tài khoản không thể đọc hoặc sửa chéo tài nguyên ra sao?
Khi sản phẩm yêu cầu API search theo tên, ngày và trạng thái, bạn sẽ chọn DjangoFilterBackend hoặc filterset để kiểm soát tham số hợp lệ như thế nào?
Nếu client truyền một tham số lọc không được hỗ trợ, bạn sẽ quyết định chính sách phản hồi và khả năng theo dõi lỗi client như thế nào?
Trong API có lọc theo khoảng ngày, bạn sẽ chuẩn hóa múi giờ và ranh giới khoảng trước khi biến tham số thành ORM filter ra sao?
Khi client yêu cầu nhiều giá trị trạng thái trong một tham số query, bạn sẽ thiết kế cú pháp filter và validation để tránh hiểu khác giữa các client như thế nào?
Đối với SearchFilter trên dữ liệu văn bản lớn, bạn sẽ đánh giá tác động của lookup trên nhiều trường và giới hạn phạm vi tìm kiếm ra sao?
Nếu OrderingFilter cho phép chọn mọi field, bạn sẽ xác định tập trường có thể sắp xếp và rủi ro sắp xếp theo dữ liệu nhạy cảm như thế nào?
Khi một list endpoint trả kết quả theo created_at nhưng có nhiều dòng cùng timestamp, bạn sẽ bổ sung tie-breaker để phân trang ổn định như thế nào?
Đối với PageNumberPagination, bạn sẽ kiểm soát page size tối đa và chi phí count query trên bảng dữ liệu lớn như thế nào?
Khi client dùng LimitOffsetPagination và dữ liệu thay đổi liên tục giữa các request, bạn sẽ giải thích nguy cơ lặp hoặc thiếu dòng và biện pháp giảm sai lệch ra sao?
Nếu API dùng CursorPagination trên dữ liệu liên tục ghi mới, bạn sẽ lựa chọn trường ordering và điều kiện tính ổn định của cursor như thế nào?
Đối với tài nguyên có nhiều người dùng cùng truy cập, bạn sẽ xác định cách giữ tổng số bản ghi không làm lộ dữ liệu ngoài bộ lọc quyền như thế nào?
Khi list endpoint áp filtering và pagination theo thứ tự không nhất quán, bạn sẽ phân tích hậu quả đối với page count và tính đầy đủ dữ liệu như thế nào?
Nếu API cung cấp query search theo người dùng và status, bạn sẽ kiểm tra việc lọc quyền được áp trước kết quả trả về ở mọi trang như thế nào?
Khi giới hạn kích thước trang ở 100 bản ghi, bạn sẽ xử lý request yêu cầu page_size âm, không phải số hoặc cực lớn như thế nào?
Đối với API versioning theo path hoặc Accept header, bạn sẽ chọn chiến lược sao cho route và schema phản hồi rõ ràng với client như thế nào?
Nếu serializer đầu ra đổi tên một trường bắt buộc ở phiên bản mới, bạn sẽ tổ chức get_serializer_class và regression test cho client cũ ra sao?
Khi một endpoint cũ phải ngừng hỗ trợ, bạn sẽ xây thông báo deprecation, thời hạn ngừng và hướng dẫn migration trong OpenAPI như thế nào?
Đối với endpoint dùng schema đầu vào khác schema đầu ra, bạn sẽ mô tả cả hai trong tài liệu OpenAPI để generator phía client không nhầm như thế nào?
Khi ViewSet có custom action và serializer tùy biến theo action, bạn sẽ bảo đảm OpenAPI liệt kê đúng path, method và response schema như thế nào?
Nếu tài liệu OpenAPI không thể hiện các response 400, 401, 403 và 404, bạn sẽ bổ sung metadata và ví dụ lỗi giúp client xử lý các tình huống như thế nào?
Trong API dùng token-based authentication, bạn sẽ khai báo security scheme của OpenAPI và giới hạn endpoint công khai khác endpoint cần quyền như thế nào?
Khi schema OpenAPI được xuất từ runtime nhưng khách hàng dựa vào bản đã công bố, bạn sẽ thiết kế kiểm tra schema diff trong CI để phát hiện breaking change như thế nào?
Đối với DRF serializer có field tùy biến, bạn sẽ kiểm chứng kiểu dữ liệu OpenAPI phản ánh đúng định dạng JSON thực tế như thế nào?
Nếu pagination của một endpoint dùng cấu trúc envelope riêng, bạn sẽ cập nhật mô tả response và generated client để không giả định trả một mảng đơn giản như thế nào?
Khi một endpoint chấp nhận cả JSON và multipart, bạn sẽ mô tả media types của request body trong OpenAPI và kiểm tra công cụ sinh client ra sao?
Đối với API cần giữ tài liệu nhất quán khi đổi route trong router, bạn sẽ dùng kiểm thử snapshot schema và contract test để phát hiện đường dẫn bị mất như thế nào?
Nếu một serializer dùng SerializerMethodField truy cập quan hệ tác giả cho mỗi item, bạn sẽ phát hiện truy vấn N+1 khi list endpoint trả hàng trăm item như thế nào?
Khi trả danh sách đơn hàng kèm khách hàng và danh sách dòng sản phẩm, bạn sẽ quyết định dùng select_related và prefetch_related cho từng loại quan hệ ra sao?
Đối với API chỉ cần tên và ID của object, bạn sẽ so sánh projection values hoặc serializer DTO với tải đầy đủ Django model như thế nào?
Nếu serializer nested lấy nhiều level quan hệ và response chậm dù queryset ban đầu nhanh, bạn sẽ đo tổng số query và thời gian serialize ở đâu như thế nào?
Khi client yêu cầu bộ lọc trên cột không có index, bạn sẽ xác định nhu cầu tạo index từ kế hoạch truy vấn và phân bố dữ liệu thực tế ra sao?
Đối với danh sách có nhiều trang và count query quá nặng, bạn sẽ đánh giá lựa chọn pagination và hợp đồng có cần tổng số bản ghi chính xác như thế nào?
Khi dữ liệu được cache theo URL nhưng quyền xem khác nhau giữa người dùng, bạn sẽ xây cache key và quy tắc invalidation tránh trả response sai quyền như thế nào?
Nếu cùng một request xử lý ghi vào hai bảng liên quan và phát thông báo, bạn sẽ phối hợp transaction.atomic với on_commit để không phát sự kiện cho giao dịch đã rollback ra sao?
Khi hai request đồng thời cùng trừ một số lượng tồn kho, bạn sẽ đánh giá F expression, khóa hàng và điều kiện cập nhật nguyên tử để ngăn ghi đè như thế nào?
Nếu hai giao dịch cùng tạo bản ghi có cặp khóa duy nhất và serializer đều pass validation, bạn sẽ dựa vào constraint database và xử lý IntegrityError như thế nào?
Trong API có hỗ trợ partial_update, bạn sẽ bảo vệ trường quan trọng trước lost update bằng điều kiện phiên bản hoặc optimistic concurrency như thế nào?
Khi bulk update phải xử lý hàng nghìn bản ghi, bạn sẽ phân biệt chi phí gọi save từng model, bulk operations và tác động tới signals hoặc validation như thế nào?
Nếu request tạo dữ liệu mất nhiều giây do gọi dịch vụ ngoài trong transaction, bạn sẽ phân tích thời gian giữ khóa database và cách tách side effect như thế nào?
Đối với các thao tác đọc tăng nhanh khi lưu lượng cao, bạn sẽ thiết kế cache có phạm vi theo tenant và kiểm tra cache miss đồng thời như thế nào?
Khi một API cần trả số lượng object liên quan cho từng hàng, bạn sẽ dùng annotate hoặc aggregate thay vì query riêng mỗi item như thế nào?
Nếu endpoint truyền queryset qua nhiều lớp rồi đánh giá nó nhiều lần, bạn sẽ giải thích tính lazy của Django ORM và cách phát hiện truy vấn lặp ra sao?
Khi test thấy query count không ổn định vì serializer truy cập thuộc tính property có truy vấn, bạn sẽ xác định vị trí gọi dữ liệu và sửa kế hoạch prefetch như thế nào?
Đối với endpoint trả trang dữ liệu lớn, bạn sẽ xem xét streaming và giới hạn bộ nhớ nhưng vẫn giữ schema lỗi cùng quyền truy cập như thế nào?
Nếu production dùng PostgreSQL còn môi trường test dùng SQLite, bạn sẽ xác định khác biệt transaction, kiểu dữ liệu và constraint cần kiểm thử với DB thật như thế nào?
Khi một background job và API cùng chỉnh một model, bạn sẽ thiết kế kiểm tra concurrency và ranh giới transaction để tránh trạng thái không hợp lệ như thế nào?
Đối với API sử dụng file upload, bạn sẽ xác định giới hạn memory upload, streaming file và lưu trữ ngoài database để tránh cạn RAM ra sao?
Khi chọn giữa APIClient và APIRequestFactory để test DRF, bạn sẽ phân biệt kiểm thử luồng HTTP tích hợp với kiểm thử từng view độc lập như thế nào?
Nếu một bài test dùng force_authenticate nhưng production dùng token, bạn sẽ xác định phần nào của authentication đã được bypass và cần test riêng ra sao?
Đối với endpoint list có quyền theo tenant, bạn sẽ thiết kế test với hai người dùng, hai tổ chức và nhiều object để phát hiện lọt dữ liệu như thế nào?
Khi thử object-level permissions, bạn sẽ kiểm tra cả retrieve, update, destroy, custom action và nested relation để bảo đảm không có đường truy cập phụ ra sao?
Nếu serializer cho phép cập nhật trường owner qua PATCH, bạn sẽ viết test nào cho trường hợp người dùng gửi field ngoài quyền và xác minh dữ liệu không đổi như thế nào?
Đối với validation lồng nhau, bạn sẽ xây test kiểm tra lỗi theo đường dẫn field và không có bản ghi được tạo một phần khi payload sai như thế nào?
Khi một API có bộ lọc và phân trang, bạn sẽ thiết kế integration test chứng minh kết quả của trang sau không bị lọt object ngoài quyền như thế nào?
Nếu throttling dùng cache và test chạy song song, bạn sẽ cô lập cache và kiểm thử status 429 cùng Retry-After theo hợp đồng ra sao?
Trong một contract test so OpenAPI với response, bạn sẽ kiểm tra required fields, kiểu dữ liệu, nullability và status code qua các trường hợp thành công lẫn lỗi như thế nào?
Đối với thao tác tạo idempotent, bạn sẽ mô phỏng client mất phản hồi rồi gửi lại cùng request ID để xác minh chỉ có một bản ghi như thế nào?
Khi cần kiểm thử N+1 query, bạn sẽ thiết kế dữ liệu test có nhiều quan hệ và đặt giới hạn query count theo độ lớn response như thế nào?
Nếu test endpoint detail chỉ dùng superuser nên không phát hiện lỗi phân quyền, bạn sẽ bổ sung các vai trò user thường, owner và người ngoài tổ chức như thế nào?
Khi API phát hành phiên bản mới nhưng vẫn hỗ trợ client cũ, bạn sẽ xây regression test cho path và serializer từng phiên bản để ngăn breaking change ra sao?
Đối với API upload, bạn sẽ kiểm thử tệp quá lớn, dữ liệu MIME không đúng, tên tệp nguy hiểm và trường hợp request bị ngắt giữa chừng như thế nào?
Khi một lỗi ứng dụng trả HTML debug page thay vì Problem response JSON, bạn sẽ kiểm tra exception handler, môi trường triển khai và contract lỗi như thế nào?
Nếu cần đo p95 latency và tỷ lệ lỗi theo endpoint, bạn sẽ chọn các metric, log field và trace correlation mà không ghi token hoặc thông tin cá nhân như thế nào?
Khi ứng dụng DRF chạy nhiều worker sau reverse proxy, bạn sẽ kiểm tra cookie, session, cache, IP thật và throttling để tránh khác biệt giữa các instance như thế nào?
Đối với một API chạy trên ASGI và có thao tác ORM đồng bộ, bạn sẽ cân nhắc ranh giới async/sync cùng khả năng blocking event loop khi triển khai như thế nào?
Nếu service vận hành với gunicorn và reverse proxy trên Linux, bạn sẽ thiết kế health check, timeout và graceful shutdown để không làm hỏng request đang ghi như thế nào?
Khi release có migration thay đổi trường được serializer dùng, bạn sẽ sắp xếp các bước deploy để phiên bản API cũ và mới cùng hoạt động an toàn như thế nào?
Đối với API tạo log nghiệp vụ cho mọi thay đổi dữ liệu, bạn sẽ tách dấu vết audit khỏi access log và bảo đảm trace gắn với request.user như thế nào?
Khi dữ liệu hiển thị khác nhau theo user mà endpoint dùng CDN cache, bạn sẽ đặt cache headers và phân vùng cache để không rò thông tin người khác ra sao?
Nếu một endpoint chậm chỉ ở production, bạn sẽ thu thập query plan, thời gian serialize, số query và kích thước response để khoanh vùng nút thắt như thế nào?
Trước khi công bố API chính thức, bạn sẽ kết hợp review hợp đồng OpenAPI, kiểm thử validation, kiểm thử object permissions, hiệu năng ORM và chính sách phiên bản ra sao?
