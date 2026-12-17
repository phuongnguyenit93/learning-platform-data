Một sàn thương mại điện tử nhận yêu cầu tạo sản phẩm với giá âm và tên rỗng, trong khi Django model chưa có ràng buộc tương ứng; nhóm API cần thiết kế kiểm tra trong serializer và trả lỗi theo từng trường như thế nào?
Một API nhận ngày bắt đầu và ngày kết thúc chương trình khuyến mại đều hợp lệ riêng lẻ nhưng thứ tự ngày không đúng; nhóm phát triển cần xử lý validation liên trường trong serializer thế nào?
Một form đăng ký tài khoản gửi kèm trường is_staff dù client chỉ được phép nhập email và mật khẩu; nhóm API cần bảo vệ dữ liệu khi sử dụng ModelSerializer ra sao?
Một endpoint trả thông tin hồ sơ người dùng nhưng serializer đang bao gồm cả hash mật khẩu và mã khôi phục; nhóm bảo mật cần xác định danh sách trường phản hồi và cơ chế kiểm tra rò dữ liệu như thế nào?
Một hệ thống đặt phòng cho phép client tạo booking bằng ID phòng, nhưng mỗi phòng có thể đã ngừng hoạt động; nhóm phát triển cần xác minh khóa ngoại và điều kiện nghiệp vụ trước khi lưu như thế nào?
Một API cập nhật địa chỉ nhận PATCH chỉ có trường thành phố, nhưng validator lại đòi cả mã bưu điện và đường phố; nhóm cần phân biệt cập nhật một phần với cập nhật toàn bộ như thế nào?
Một ứng dụng cho phép tạo đơn hàng kèm nhiều dòng sản phẩm trong một request, nhưng serializer mặc định chỉ lưu bản ghi đơn hàng; nhóm API cần xác định trách nhiệm ghi nested data và bảo toàn tính nhất quán như thế nào?
Một request tạo đơn gồm năm dòng hàng, trong đó dòng cuối thiếu thông tin bắt buộc, nhưng bốn dòng đầu đã được lưu; nhóm phát triển cần thiết kế transaction và thông báo lỗi như thế nào?
Một API nhận danh sách serial thiết bị và cần báo rõ từng phần tử nào bị trùng, thay vì trả lỗi chung; nhóm serializer cần tổ chức validation cấp danh sách như thế nào?
Một serializer có trường tổng tiền do hệ thống tính, nhưng client chủ động gửi tổng tiền thấp hơn giá trị thực; nhóm API cần phân biệt trường read-only và trường được phép ghi ra sao?
Một endpoint đăng ký chỉ nhận password nhưng response vô tình trả lại password từ dữ liệu đã validate; nhóm phát triển cần quản lý write-only fields và kiểm tra phản hồi như thế nào?
Một ứng dụng đổi cấu trúc JSON của trường địa chỉ từ chuỗi sang object lồng nhau, trong khi ứng dụng di động cũ còn sử dụng định dạng cũ; nhóm API cần đánh giá khả năng chấp nhận đầu vào theo phiên bản như thế nào?
Một serializer kiểm tra tên đăng nhập chưa tồn tại rồi mới lưu, nhưng hai request song song cùng dùng tên đó vượt qua validation; nhóm phát triển cần phối hợp constraint cơ sở dữ liệu và xử lý IntegrityError ra sao?
Một endpoint nhận file ảnh kèm metadata, nhưng client gửi Content-Type không khớp dữ liệu multipart; nhóm API cần kiểm tra parser và cách báo lỗi định dạng như thế nào?
Một API cho phép người dùng đổi email nhưng phải xác minh quyền với tài khoản hiện tại, trong khi serializer chỉ kiểm tra cú pháp email; nhóm thiết kế cần phân chia validation dữ liệu và kiểm tra quyền như thế nào?
Một ModelSerializer dùng fields toàn bộ, sau khi model bổ sung trường nội bộ thì response bất ngờ xuất hiện trường mới; nhóm phát triển cần đặt quy tắc public field và kiểm thử tương thích như thế nào?
Một serializer danh sách đơn hàng có trường số sản phẩm cần truy vấn database cho từng đơn, khiến hiệu năng giảm khi trả 500 đơn; nhóm API cần đánh giá SerializerMethodField và chiến lược chuẩn bị dữ liệu như thế nào?
Một endpoint chấp nhận DecimalField cho tiền tệ, nhưng client gửi số thực có nhiều chữ số thập phân và kết quả làm tròn không nhất quán; nhóm cần xác định precision, validation và cách biểu diễn JSON ra sao?
Một API đọc địa chỉ với nhiều trường có thể null, nhưng tài liệu OpenAPI không thể hiện các trường tùy chọn; nhóm phát triển cần đồng bộ khai báo serializer và hợp đồng schema như thế nào?
Một serializer cho phép lựa chọn trạng thái từ tập giá trị cố định, nhưng client cũ vẫn gửi trạng thái đã ngừng hỗ trợ; nhóm API cần xử lý lỗi lựa chọn và lộ trình tương thích như thế nào?
Một hệ thống có hai serializer cho danh sách và chi tiết sản phẩm để tránh trả dữ liệu nặng ở trang danh sách; nhóm ViewSet cần xác định cách chọn serializer theo action mà vẫn giữ hợp đồng rõ ràng ra sao?
Một API dùng nested serializer cho thông tin tác giả, nhưng endpoint ghi bài viết chỉ cần author ID; nhóm phát triển cần thiết kế cách biểu diễn đọc và ghi không tạo nhầm bản ghi tác giả như thế nào?
Một endpoint cập nhật đơn hàng đang giao nhưng client có thể đổi địa chỉ giao trái quy định, dù field vẫn hợp lệ về kiểu; nhóm cần xác định kiểm tra trạng thái nghiệp vụ và vị trí đặt logic như thế nào?
Một serializer validate giới hạn số lượng mỗi dòng nhưng request chứa hàng nghìn dòng hợp lệ, khiến xử lý mất nhiều bộ nhớ; nhóm API cần xác định giới hạn kích thước đầu vào và độ phức tạp validation như thế nào?
Một API được nhiều đối tác dùng có serializer trả thông báo lỗi bằng tiếng Việt hard-code, trong khi đối tác cần lỗi có mã ổn định để xử lý tự động; nhóm thiết kế cần xác định cấu trúc lỗi ra sao?
Một serializer lấy current user từ context để tạo bản ghi theo chủ sở hữu, nhưng một đường gọi riêng quên truyền request context; nhóm API cần xác định cách gắn danh tính tin cậy khi lưu như thế nào?
Một endpoint bulk update cho phép sửa 100 bản ghi nhưng một bản ghi thuộc tenant khác; nhóm cần thiết kế validation, phân quyền và tính nguyên tử cho cả lô ra sao?
Một API sử dụng custom field để chuyển đổi múi giờ nhưng server và client không thống nhất timezone; nhóm phát triển cần kiểm tra đầu vào, lưu UTC và biểu diễn đầu ra như thế nào?
Một endpoint tạo phiếu có nested attachments nhưng có tệp quá kích thước, nhóm cần tránh lưu phiếu dang dở và xác định phản hồi lỗi chính xác như thế nào?
Một API trả các trường tính toán từ model property có thể phát sinh exception khi dữ liệu lịch sử bị thiếu; nhóm phát triển cần thiết kế serializer không làm sập toàn bộ danh sách như thế nào?
Một nhóm muốn dùng APIView để triển khai quy trình xác nhận email nhiều bước, nhưng đồng nghiệp đề xuất ModelViewSet mặc định; nhóm cần đánh giá đặc điểm endpoint và mức trừu tượng phù hợp ra sao?
Một APIView kiểm tra token rồi trả báo cáo, nhưng điều kiện phân quyền được viết trong post mà bỏ qua get; nhóm phát triển cần tổ chức kiểm tra quyền nhất quán cho các HTTP method như thế nào?
Một endpoint hiện dùng APIView với nhiều đoạn code lặp để trả danh sách phân trang và chi tiết, nhóm muốn chuyển sang generic views; nhóm cần đánh giá lợi ích và rủi ro đổi hành vi như thế nào?
Một ListAPIView trả toàn bộ đơn hàng khi developer quên override get_queryset, trong khi hệ thống có nhiều cửa hàng; nhóm API cần thiết lập giới hạn dữ liệu theo request như thế nào?
Một RetrieveAPIView cho phép truy cập bằng số thứ tự công khai, nhưng người dùng có thể đổi ID để đọc hồ sơ người khác; nhóm phát triển cần đặt bộ lọc và object permissions ở những lớp nào?
Một CreateAPIView nhận thông tin khách hàng nhưng save được gọi mà không gắn người tạo; nhóm thiết kế cần xác định nơi gắn user từ request thay vì nhận từ payload như thế nào?
Một UpdateAPIView dùng PUT để sửa một thuộc tính nhưng vô tình đặt các thuộc tính không gửi về giá trị mặc định; nhóm API cần thống nhất ý nghĩa PUT, PATCH và serializer partial update ra sao?
Một DestroyAPIView xóa một tài liệu đang được tham chiếu trong đơn hàng, gây lỗi ràng buộc cơ sở dữ liệu; nhóm phát triển cần định nghĩa phản hồi, quy tắc xóa mềm và trạng thái nghiệp vụ như thế nào?
Một endpoint báo cáo cần trả kết quả tổng hợp không trùng cấu trúc với một model, nhưng nhóm đang dùng ModelSerializer và ModelViewSet; nhóm cần cân nhắc cách biểu diễn endpoint chuyên biệt ra sao?
Một APIView dùng request.data cho body JSON nhưng khách hàng gửi form-urlencoded; nhóm cần đánh giá parser classes và tiêu chí chấp nhận media type như thế nào?
Một APIView trả dữ liệu do lập trình viên tự json.dumps, khiến renderer và định dạng lỗi không nhất quán với API khác; nhóm cần đánh giá việc dùng Response của DRF như thế nào?
Một endpoint chuyển dữ liệu từ dịch vụ thứ ba trả lỗi không đoán trước, nhưng application chuyển mọi lỗi thành HTTP 500; nhóm cần phân loại exception và thiết kế lỗi khách hàng có thể xử lý ra sao?
Một GenericAPIView được cấu hình pagination_class nhưng code tự trả Response từ queryset mà không gọi paginate_queryset, khiến danh sách không phân trang; nhóm cần kiểm tra vòng đời generic view như thế nào?
Một ListCreateAPIView chung endpoint nhưng quyền tạo phải chặt hơn quyền xem, nhóm cần thiết lập permission_classes hoặc lựa chọn quyền theo method như thế nào?
Một endpoint GET hỗ trợ cả JSON và browsable API, nhưng trên production định dạng HTML làm lộ metadata không mong muốn; nhóm cần đánh giá renderer và quyền truy cập theo môi trường ra sao?
Một ứng dụng đặt request rate limit trên một APIView nặng nhưng thử nghiệm nội bộ lại gọi liên tục từ tài khoản admin; nhóm cần xác định throttle scope và ngoại lệ theo chính sách như thế nào?
Một GenericAPIView tùy chỉnh override get_serializer_context sai, khiến validator cần request không nhận được user; nhóm cần đảm bảo giữ context mặc định như thế nào?
Một endpoint chạy tác vụ lâu hơn timeout của proxy, nhóm muốn đặt xử lý vào Celery nhưng vẫn giữ giao diện REST; nhóm cần xác định response, ID công việc và cơ chế theo dõi trạng thái ra sao?
Một ViewSet có các action list, retrieve và approve, nhưng approve chỉ nên dùng POST và không tạo một resource mới; nhóm cần định nghĩa extra action và route tương ứng như thế nào?
Một ModelViewSet đang mở toàn bộ CRUD vì dùng router mặc định, trong khi nghiệp vụ chỉ cho list và retrieve; nhóm cần giới hạn các method hoặc mixin ra sao?
Một router sinh URL có trailing slash còn client bên ngoài gửi URL không có slash, gây redirect và lỗi với một số POST request; nhóm API cần thống nhất định dạng route như thế nào?
Hai ViewSet được đăng ký router với cùng basename, khiến reverse URL name bị trùng; nhóm phát triển cần thiết kế namespace và basename cho API lớn ra sao?
Một ViewSet được gọi theo custom action nhưng get_serializer_class chỉ hỗ trợ list và retrieve, khiến action mới dùng sai định dạng đầu vào; nhóm cần kiểm soát serializer theo action như thế nào?
Một route chi tiết dùng lookup_field là slug nhưng slug có thể đổi, khiến bookmark và link HATEOAS cũ không còn hợp lệ; nhóm API cần chọn định danh public ổn định ra sao?
Một ViewSet phân phối action tới service layer nhưng lại chứa toàn bộ logic tính tiền và gửi email, nhóm cần đánh giá trách nhiệm và testability của lớp view như thế nào?
Một ViewSet cho endpoint download báo cáo và trả file lớn, nhóm cần chọn HTTP response streaming, kiểm tra quyền trước khi tải và quản lý tài nguyên như thế nào?
Một API đang dùng nested router để lấy đơn hàng thuộc khách hàng, nhưng URL có order ID của khách khác vẫn trả kết quả; nhóm cần đảm bảo quan hệ parent-child trong queryset như thế nào?
Một dự án dùng router cho nhiều ViewSet nhưng tên operation trong OpenAPI không phân biệt, gây sinh client với method trùng; nhóm cần quản lý tên action và schema như thế nào?
Một ViewSet có action resend-invitation, được gọi hai lần do người dùng double-click; nhóm API cần định nghĩa idempotency, retry và phản hồi hợp lý ra sao?
Một ViewSet dùng filter_backends cho list nhưng extra action trả QuerySet tùy chỉnh và bỏ qua filter; nhóm cần đánh giá giới hạn dữ liệu ở tất cả action như thế nào?
Một endpoint chỉ được gọi bởi hệ thống nội bộ để đồng bộ, nhưng vô tình xuất hiện trong router công khai; nhóm cần phân tách route, permission và tài liệu API ra sao?
Một hệ thống phát hành hai API cùng URL prefix qua hai router và đường dẫn động khớp route tĩnh, khiến request chọn sai action; nhóm cần kiểm tra thứ tự URL pattern và cấu trúc route ra sao?
Một ViewSet dùng perform_create để gắn created_by, nhưng bulk create tùy chỉnh bỏ qua hook này; nhóm cần kiểm soát tính nhất quán của logic lưu dữ liệu như thế nào?
Một API cho đổi mật khẩu bằng custom action của ViewSet, nhưng serialize response trả cả thông tin nội bộ của user; nhóm cần thiết kế serializer riêng cho action nhạy cảm ra sao?
Một team dùng cùng ViewSet cho tài nguyên admin và người dùng cuối, nhưng quyền và serializer khác nhau theo route; nhóm cần quyết định tách endpoint hay chính sách hành động như thế nào?
Một ứng dụng đa tenant sử dụng SessionAuthentication ở trang quản trị và token cho mobile API, nhóm cần xác định cách chọn authentication_classes theo endpoint ra sao?
Một API trả 401 khi chưa đăng nhập nhưng trả 403 với người dùng đã đăng nhập không có quyền, nhóm phát triển cần kiểm thử sự khác biệt theo authentication scheme như thế nào?
Một permission class chỉ kiểm tra request.user.is_authenticated nhưng không xét quan hệ sở hữu hóa đơn; nhóm cần bổ sung kiểm soát quyền ở cấp đối tượng như thế nào?
Một ViewSet dùng has_object_permission để bảo vệ chi tiết, nhưng list vẫn trả các đối tượng không thuộc user; nhóm cần áp quyền lọc queryset như thế nào?
Một user chỉ được sửa phiếu do chính họ tạo, nhưng người quản lý được xem tất cả phiếu cùng phòng ban; nhóm cần tổ chức queryset và object permission theo vai trò như thế nào?
Một người dùng thuộc hai tổ chức và chủ động chuyển tổ chức đang thao tác, nhưng service lưu tenant ID trong biến global; nhóm cần xác định tenant theo request và giới hạn dữ liệu ra sao?
Một API nhận customer_id từ client rồi tạo đơn cho khách hàng đó, khiến user có thể thay số ID để tạo đơn cho tenant khác; nhóm cần gắn ownership từ nguồn tin cậy như thế nào?
Một endpoint tải hồ sơ theo UUID khó đoán nhưng không kiểm tra quyền truy cập; nhóm cần đánh giá rủi ro dựa vào khó đoán identifier thay cho object permission như thế nào?
Một API hỗ trợ yêu cầu xóa tài liệu từ người dùng, nhưng record có thể đang được xử lý bởi người quản trị; nhóm cần xác định quyền, trạng thái và chống race condition như thế nào?
Một hệ thống gán quyền quản lý nhóm và cache danh sách quyền nhiều giờ, nhưng một user vừa bị thu hồi quyền vẫn truy cập được API; nhóm cần kiểm soát invalidation và thời hạn quyền ra sao?
Một endpoint chuyển quyền sở hữu resource có cả permission cũ và quyền của người nhận mới, nhóm cần định nghĩa kiểm tra hai phía và transaction như thế nào?
Một đơn hàng được gắn tenant trong model nhưng nested serializer của dòng hàng không lọc product theo tenant, khiến user thêm sản phẩm của tenant khác; nhóm cần kiểm tra thuộc tính quan hệ như thế nào?
Một API cho phép người dùng đọc dữ liệu của team dưới quyền, nhưng một query lọc bằng team_id do client gửi và không xét quyền team; nhóm cần xác định nguồn tập team hợp lệ ra sao?
Một khách hàng bị khóa tài khoản nhưng token cũ vẫn hợp lệ theo TTL, nhóm cần xây chính sách vô hiệu hóa và kiểm tra trạng thái tài khoản mỗi request như thế nào?
Một ứng dụng dùng JWT để xác thực, nhưng một số route lại kiểm tra user bằng cookie session từ browser; nhóm cần thử các trạng thái có một hoặc hai credential như thế nào?
Một endpoint có lớp permission tùy chỉnh trả True ở has_permission và cho rằng has_object_permission tự chạy ở mọi extra action; nhóm cần xác minh các điểm gọi check_object_permissions như thế nào?
Một API expose danh sách email người dùng qua endpoint search dù endpoint detail có object permission; nhóm cần đánh giá rò dữ liệu qua bộ lọc và metadata như thế nào?
Một endpoint trả thống kê số lượng tài liệu của toàn công ty cho từng user, nhưng bộ dữ liệu đầu vào không lọc theo phạm vi quyền; nhóm cần đảm bảo aggregation giữ đúng ranh giới tenant như thế nào?
Một ứng dụng cho phép nhân viên hỗ trợ đọc tài khoản khách trong tình huống khẩn cấp, nhóm cần ghi dấu audit và giới hạn quyền đặc biệt theo thời gian như thế nào?
Một middleware kiểm tra tenant nhưng các management command và task nền không chạy qua middleware, gây truy cập nhầm dữ liệu; nhóm cần thiết kế hợp đồng tenant context vượt ra ngoài HTTP ra sao?
Một user được xóa khỏi nhóm trong lúc đang thực hiện request cập nhật báo cáo dài, nhóm cần xác định thời điểm kiểm tra quyền và tính nhất quán của thao tác như thế nào?
Một API có rate limit theo user nhưng khách chưa xác thực được giới hạn theo IP, khiến nhiều khách sau NAT chung bị ảnh hưởng; nhóm cần đánh giá chính sách throttling công bằng như thế nào?
Một ứng dụng dựa duy nhất vào DRF throttling để phòng chống tấn công lưu lượng lớn, nhóm vận hành cần đánh giá giới hạn và lớp bảo vệ ở proxy/gateway ra sao?
Một endpoint đăng nhập phải giới hạn thử sai nhưng người dùng hợp lệ có thể bị chặn bởi bot cùng địa chỉ NAT; nhóm cần thiết kế khóa throttle và hành vi phản hồi như thế nào?
Một API bị trả 429 thường xuyên khi client retry đồng loạt, nhóm cần kiểm tra Retry-After, backoff và tỷ lệ request theo loại client như thế nào?
Một endpoint truy vấn báo cáo nặng bị một tài khoản gọi dồn dập, trong khi endpoint đọc dữ liệu cơ bản vẫn cần hoạt động; nhóm cần phân biệt throttle scope và giới hạn tài nguyên ra sao?
Một API thương mại có gói miễn phí và gói trả phí với hạn mức khác nhau nhưng cache throttle phân tán giữa nhiều worker; nhóm cần xác định tính nhất quán và giới hạn độ chính xác như thế nào?
Một hệ thống lọc danh sách đơn hàng theo trạng thái, ngày và kho, nhưng mỗi endpoint tự parse query string theo quy tắc khác nhau; nhóm cần chuẩn hóa filter backend và validation tham số như thế nào?
Một khách hàng gửi ?ordering=internal_cost vào endpoint danh sách sản phẩm và nhận dữ liệu sắp theo trường nhạy cảm; nhóm cần giới hạn những ordering fields được công khai như thế nào?
Một endpoint tìm kiếm khách hàng cho phép search tự do qua nhiều trường chứa dữ liệu riêng tư, nhóm cần kiểm tra phạm vi trường tìm kiếm và quyền xem kết quả ra sao?
Một filter theo giá cho phép min lớn hơn max, gây trả danh sách rỗng không có thông báo; nhóm cần định nghĩa lỗi validation tham số và hợp đồng API như thế nào?
Một API cho lọc theo tên người dùng bằng chuỗi rất dài, làm cơ sở dữ liệu quét toàn bảng trên mỗi request; nhóm cần đánh giá ràng buộc input, index và giới hạn truy vấn ra sao?
Một endpoint dùng django-filter lọc đơn theo ngày của máy chủ, nhưng client ở múi giờ khác thấy thiếu đơn lúc giao ngày; nhóm cần thiết kế chuẩn thời gian và phép so sánh biên như thế nào?
Một API list dùng LimitOffsetPagination, nhưng người dùng mở trang 4 khi nhiều bản ghi mới được thêm lên đầu, khiến item bị trùng hoặc bỏ qua; nhóm cần đánh giá kiểu phân trang theo tính ổn định dữ liệu ra sao?
Một luồng sự kiện có thứ tự theo created_at nhưng nhiều bản ghi cùng thời điểm, khiến cursor pagination trả lặp; nhóm cần xác định quy tắc sắp xếp ổn định và khóa phân trang như thế nào?
Một endpoint trả 20.000 bản ghi nếu client gửi page_size quá lớn, khiến worker thiếu bộ nhớ; nhóm cần thiết kế page_size tối đa và giá trị mặc định như thế nào?
Một API cho phép người dùng đổi ordering giữa các lần gọi page cursor, làm token cursor cũ không còn khớp; nhóm cần định nghĩa quan hệ giữa filter, ordering và cursor như thế nào?
Một dashboard cần tổng số kết quả trên mỗi trang nhưng truy vấn COUNT trên bảng nhiều triệu dòng rất chậm; nhóm cần cân nhắc mẫu số count và lựa chọn phân trang như thế nào?
Một endpoint trả liên kết next/previous chứa query token nhạy cảm của khách hàng; nhóm cần đánh giá cách tạo URL phân trang và tránh lộ bí mật như thế nào?
Một API dùng filter_backends trên ViewSet, nhưng một custom action lấy queryset trực tiếp từ model manager và bỏ qua tenant filter; nhóm cần kiểm tra quyền theo mọi đường truy cập ra sao?
Một endpoint danh sách cho nhiều bộ lọc, nhưng tài liệu OpenAPI chỉ mô tả tham số search; nhóm cần cập nhật schema và kiểm chứng request thực tế như thế nào?
Một API thay tên tham số sort thành ordering trong bản mới, trong khi mobile app cũ vẫn gửi sort; nhóm cần chọn cách versioning hoặc tương thích chuyển tiếp như thế nào?
Một đối tác muốn v1 giữ trường customer_name là chuỗi nhưng v2 chuyển thành object lồng nhau; nhóm cần xác định phương pháp versioning và phạm vi khác biệt serializer ra sao?
Một API có version trong URL nhưng serializer lại đọc version từ header Accept, gây phản hồi không nhất quán; nhóm cần xác định một nguồn phiên bản chính và cách kiểm tra như thế nào?
Một hệ thống có cả URLPathVersioning và NamespaceVersioning trong các ứng dụng khác nhau, khiến reverse URL trong hyperlinked serializers không đúng; nhóm cần đánh giá cấu hình router và version context ra sao?
Một dự án thêm v2 của API nhưng route v1 vô tình được tái dùng cùng ViewSet mới đã xóa một field cũ; nhóm cần đặt ranh giới và regression test giữa phiên bản như thế nào?
Một client cũ dùng enum trạng thái đã bị đổi tên trong v2, trong khi database đã di trú về enum mới; nhóm cần tổ chức ánh xạ response theo version như thế nào?
Một công ty thông báo ngừng API v1 sau sáu tháng nhưng không có số liệu consumer còn sử dụng; nhóm cần thiết kế thống kê, cảnh báo deprecation và lịch loại bỏ như thế nào?
Một API v2 cải thiện query speed bằng cách thay đổi kiểu phân trang, nhưng client tự giả định response có trường count; nhóm cần quản lý breaking change và phép thử hợp đồng như thế nào?
Một ứng dụng sử dụng HyperlinkedModelSerializer để tạo URL tài nguyên, nhưng khi triển khai dưới prefix /api/v2 liên kết trả về sai domain hoặc phiên bản; nhóm cần xác định request context và reverse route ra sao?
Một API trả dữ liệu bằng JSON nhưng một đối tác mong định dạng CSV ở cùng endpoint, nhóm cần đánh giá content negotiation, renderer và khả năng tạo tài liệu hợp đồng ra sao?
Một endpoint công khai có danh sách quyền truy cập khác nhau theo API version, nhưng phiên bản cũ vẫn trả trường đã được phân loại nhạy cảm; nhóm cần lập kế hoạch khắc phục quyền bất kể yêu cầu tương thích như thế nào?
Một hệ thống thay chính sách throttle cho v2 nhưng giữ endpoint v1 không giới hạn; nhóm cần cân bằng tương thích client với bảo vệ tài nguyên và chính sách truy cập như thế nào?
Một API dùng drf-spectacular hoặc công cụ tạo schema tương đương, nhưng response của extra action chưa có serializer được khai báo; nhóm cần mô tả đầu vào, đầu ra và status trong OpenAPI như thế nào?
Một endpoint có lỗi validation chuẩn nhưng OpenAPI chỉ liệt kê response 200, khiến SDK sinh ra không xử lý được lỗi; nhóm cần thể hiện các HTTP error response có thể xảy ra như thế nào?
Một hệ thống có nhiều authentication scheme nhưng schema chỉ khai báo Bearer token, khiến đối tác không biết endpoint nào dùng session; nhóm cần kiểm tra mô tả security requirement trên từng route như thế nào?
Một endpoint trả dữ liệu theo serializer khác nhau tùy role, nhưng OpenAPI chỉ thể hiện một response schema; nhóm cần thiết kế hợp đồng không gây hiểu nhầm và tránh mô tả dữ liệu nhạy cảm ra sao?
Một API có tham số filter ngày trong code nhưng thiếu kiểu định dạng trong schema, khiến client gửi ngày không chuẩn; nhóm cần đồng bộ serializer/query parameter với OpenAPI như thế nào?
Một service API hỗ trợ thêm ngôn ngữ hiển thị lỗi, trong khi OpenAPI mô tả lỗi bằng thông điệp cố định; nhóm cần định nghĩa phần ổn định của error contract như thế nào?
Một endpoint upload nhận ảnh và mô tả nhưng schema định nghĩa application/json thay vì multipart/form-data, nhóm cần thiết lập parser và media type cho tài liệu ra sao?
Một API dùng custom pagination nhưng schema vẫn mô tả cấu trúc page-number mặc định, gây SDK deserialize sai; nhóm cần kiểm thử output và mô tả phân trang như thế nào?
Một router tự sinh operationId trùng nhau ở hai endpoint khác nhau sau khi tổ chức lại ViewSet, nhóm cần kiểm tra tính duy nhất trước khi xuất bản OpenAPI như thế nào?
Một bản build API mới thay tên field không bắt buộc thành required, nhưng unit test endpoint không phát hiện; nhóm cần dùng schema diff và contract test để xác định breaking change như thế nào?
Một nhóm muốn sinh TypeScript client từ OpenAPI, nhưng field nullable và optional trong serializer bị mô tả như nhau; nhóm cần xác định chính xác hợp đồng dữ liệu và kiểm chứng SDK như thế nào?
Một endpoint ghi nhận nhiều status code tùy kết quả, nhưng các branch code trả serializer không nhất quán; nhóm cần liên kết dữ liệu ví dụ và test contract của từng trạng thái như thế nào?
Một công ty xuất OpenAPI từ môi trường dev nhưng triển khai production có prefix, host và quyền truy cập khác; nhóm cần kiểm tra base URL, route exposure và tính nhất quán tài liệu như thế nào?
Một API quản trị có tài liệu schema công khai khiến đối tác biết endpoint nội bộ, nhóm cần xác định cách giới hạn công bố schema mà không coi ẩn tài liệu là bảo mật ra sao?
Một nhóm muốn kiểm thử hợp đồng REST cho cả v1/v2 nhưng có hàng trăm endpoint; nhóm cần chọn test mẫu theo schema và các thay đổi có nguy cơ cao như thế nào?
Một integration test tạo người dùng A và B, nhưng chỉ xác minh A được đọc đối tượng của mình, chưa thử B truy cập bằng ID đó; nhóm cần thiết kế ma trận kiểm thử quyền như thế nào?
Một API dùng APIClient trong test và ép xác thực bằng force_authenticate, khiến hành vi của authentication backend thật không được kiểm tra; nhóm cần tách unit test và HTTP authentication integration test như thế nào?
Một endpoint nhận file multipart và JSON riêng nhưng bài test chỉ gọi request với format=json, khiến bug upload xuất hiện trên production; nhóm cần tổ chức test parser cho các media type như thế nào?
Một test API đang dùng SQLite trong khi production dùng PostgreSQL và có lỗi constraint/transaction khác nhau; nhóm cần xác định những phép thử phải chạy trên database tương đương production như thế nào?
Một API update hai bảng trong transaction nhưng test không tạo lỗi giữa chừng, nhóm cần thiết kế failure injection để xác nhận rollback như thế nào?
Một hệ thống có hai request cập nhật cùng tài nguyên, bài test chạy tuần tự luôn pass nhưng production mất dữ liệu; nhóm cần mô phỏng concurrency và kiểm tra cơ chế khóa/optimistic version như thế nào?
Một API cho tìm kiếm với filter kết hợp, nhưng test chỉ kiểm tra từng filter độc lập; nhóm cần tạo bộ ca thử nhiều filter, ordering và phân trang cùng lúc như thế nào?
Một endpoint thêm chính sách throttling nhưng bộ test luôn dùng request factory và chưa xác minh 429; nhóm cần kiểm tra integration behavior, cache và clock giả lập như thế nào?
Một API trả lỗi 500 khi quyền đọc bị từ chối do xử lý DoesNotExist sai, nhóm cần phân biệt test lỗi 404/403 và cấu hình che sự tồn tại của đối tượng ra sao?
Một công ty yêu cầu không lộ dữ liệu tenant khác cả trong count, link next và danh sách lựa chọn lọc, nhóm cần thiết kế test chống rò dữ liệu qua metadata như thế nào?
Một API có response serializer tương thích schema nhưng thay đổi thứ tự sắp xếp làm client hoạt động sai, nhóm cần bổ sung semantic contract test về ordering như thế nào?
Một API sử dụng custom permissions nhưng test không bao phủ action sửa trạng thái và bulk update, nhóm cần kiểm tra đầy đủ route list, detail, extra action và method như thế nào?
Một ViewSet trả 200 trong test khi authorization middleware bị bỏ qua do setup giả lập, nhóm cần xác định điểm kiểm chứng các lớp xác thực và phân quyền thực tế như thế nào?
Một dự án dùng APIRequestFactory trong unit tests và APIClient trong integration tests nhưng không ghi rõ mục đích, nhóm cần chọn tầng kiểm thử nào cho serializer, view, router và stack HTTP như thế nào?
Một endpoint tạo tài liệu rồi gửi email trong signal, nhưng test thất bại ngẫu nhiên khi dịch vụ email bên ngoài chậm; nhóm cần cách ly tác dụng phụ và đo tương tác integration như thế nào?
Một test kiểm tra paginated response trong dữ liệu rất nhỏ nên không phát hiện duplicate do ordering không ổn định; nhóm cần tạo dataset có cùng timestamp và nhiều trang như thế nào?
Một nhóm làm API tải xuống bản ghi với quyền theo object nhưng không kiểm thử khi file đã bị xóa trên storage; nhóm cần thiết kế trạng thái lỗi, quyền và phản hồi HTTP như thế nào?
Một API trả 500 trên môi trường production khi serializer chạm vào quan hệ null mà bộ dữ liệu dev không có, nhóm cần xây fixture dữ liệu biên và kiểm thử serializer như thế nào?
Một endpoint danh sách đơn hàng có 100 bản ghi nhưng serializer truy cập customer và shipping_address từng dòng, khiến database thực hiện hàng trăm query; nhóm cần sử dụng select_related và xác nhận số truy vấn như thế nào?
Một API danh sách bài viết trả các tag qua quan hệ nhiều-nhiều cho từng bài, khiến số query tăng tuyến tính; nhóm cần đánh giá prefetch_related và thử nghiệm trước/sau ra sao?
Một serializer tính tổng số bình luận bằng count() cho từng bài khi phân trang, nhóm cần cân nhắc annotate và ranh giới phép tính phía database như thế nào?
Một endpoint thực hiện SerializerMethodField gọi dịch vụ ngoài cho từng kết quả, khiến p95 latency tăng mạnh; nhóm cần tách chi phí serialize, dữ liệu và dependency ngoài như thế nào?
Một ViewSet override get_queryset nhưng gọi list(queryset) trước khi pagination, khiến toàn bộ triệu bản ghi được materialize; nhóm cần xác định điểm xảy ra evaluation và cách giữ truy vấn lazy ra sao?
Một API filter theo cột không có index trên bảng lớn, khiến request timeout trong giờ cao điểm; nhóm cần dùng EXPLAIN và dữ liệu thực tế để phân biệt bottleneck database với DRF như thế nào?
Một endpoint detail gọi select_related cho hàng chục quan hệ không cần trong response, khiến kết quả truy vấn quá lớn; nhóm cần tối ưu dựa trên serializer và query plan như thế nào?
Một API sử dụng nested serializers ba tầng với nhiều collection, khiến response phình to và client tải chậm; nhóm cần quyết định giới hạn độ sâu và dạng resource liên kết như thế nào?
Một endpoint tạo báo cáo tổng hợp theo user nhưng queryset mất bộ lọc tenant sau khi annotate, làm số liệu sai phạm vi; nhóm cần tổ chức thứ tự lọc và aggregate để bảo đảm quyền như thế nào?
Một API phân trang dùng COUNT trên bảng vài chục triệu dòng và bị chậm dù SELECT dữ liệu trang nhanh; nhóm cần đánh giá overhead của paginator và lựa chọn cursor hay count ước lượng ra sao?
Một API cache response danh sách sản phẩm theo URL nhưng quên bao gồm user/tenant trong cache key, khiến người dùng nhìn thấy dữ liệu của tenant khác; nhóm cần xác định ranh giới cache và khả năng vô hiệu hóa như thế nào?
Một hệ thống có read replica cho các endpoint GET nhưng vừa cập nhật bằng POST thì GET ngay sau trả dữ liệu cũ; nhóm cần định nghĩa mức nhất quán và chiến lược routing đọc/ghi như thế nào?
Một endpoint gửi mỗi request một query kết nối mới do cấu hình pool không phù hợp, khiến PostgreSQL đạt giới hạn connection; nhóm vận hành cần đo và điều chỉnh lifecycle kết nối Django/worker như thế nào?
Một serializer trả ảnh URL bằng cách build_absolute_uri nhưng sau reverse proxy lại tạo link http thay vì https; nhóm cần kiểm tra forwarded headers và cấu hình proxy đáng tin cậy như thế nào?
Một API triển khai qua Gunicorn và Nginx có timeout nhỏ hơn thời gian một truy vấn báo cáo, khiến client retry và tăng tải; nhóm cần phân biệt timeout các tầng và thay đổi kiến trúc công việc như thế nào?
Một ứng dụng triển khai bốn worker dùng throttle state chỉ trong bộ nhớ từng process, khiến cùng user vượt hạn mức cộng dồn; nhóm cần xác định cấu hình cache chia sẻ và đặc điểm giới hạn ra sao?
Một API có health endpoint trả 200 nhưng không thể thực hiện truy vấn cơ sở dữ liệu sau rollout, nhóm cần xác định readiness so với liveness và phạm vi dependency như thế nào?
Một service xử lý nhiều request đồng thời và dùng global mutable state lưu user hiện tại, khiến dữ liệu rò giữa request; nhóm cần kiểm tra concurrency và request scope như thế nào?
Một API ghi log toàn bộ request.data để debug nhưng chứa token và thông tin khách hàng, nhóm cần thiết kế structured logging, redaction và quyền truy cập log như thế nào?
Một endpoint bị lỗi chỉ ở production do secret hoặc cấu hình khác, nhưng hệ thống trả traceback đầy đủ ra client, nhóm cần xác định cách quan sát lỗi mà không lộ chi tiết nội bộ như thế nào?
Một dự án triển khai container nhưng chạy migrations tự động ở mọi worker cùng lúc, gây cạnh tranh thay đổi schema; nhóm cần tổ chức quy trình migrate riêng và thứ tự rollout như thế nào?
Một API có thay đổi schema database không tương thích với phiên bản ứng dụng cũ, trong khi deploy rolling update phải duy trì cả hai version song song; nhóm cần xây kế hoạch expand-contract và kiểm thử tương thích như thế nào?
Một dịch vụ API nhiều tenant triển khai thay đổi permission nhưng không lưu audit khi quyền truy cập bị từ chối; nhóm cần xác định metric, log và cảnh báo mà không lộ dữ liệu nhạy cảm như thế nào?
Một endpoint được quảng cáo hỗ trợ 500 request/giây nhưng load test dùng một tài khoản nên throttle khiến kết quả không phản ánh toàn hệ thống; nhóm cần thiết kế mô hình tải với nhiều user, token và dataset như thế nào?
Một API nhận nhiều truy vấn lọc dạng OR tự do khiến query plan thay đổi mạnh theo tham số, nhóm cần giới hạn mức phức tạp và giám sát slow queries như thế nào?
Một hệ thống phát hành phiên bản serializer mới làm response lớn thêm gấp ba, khiến tốn băng thông và serialization CPU; nhóm cần xây performance budget cho payload và đo theo route như thế nào?
Một API có nhiều client cũ gọi v1 nhưng nhóm dự định khóa v1 trong bản phát hành tới; nhóm vận hành cần định nghĩa thống kê version usage, thông báo và tiêu chí ngừng hỗ trợ như thế nào?
Một dự án Django REST Framework có API đọc/ghi đa tenant và dự kiến giao cho đội vận hành khác, nhóm cần bàn giao ma trận permission, hợp đồng OpenAPI, test suite, query budget, cấu hình throttle và quy trình rollback như thế nào?
