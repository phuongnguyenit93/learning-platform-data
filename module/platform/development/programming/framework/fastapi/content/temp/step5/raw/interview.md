Khi thiết kế API quản lý đơn hàng bằng FastAPI, anh/chị phân chia trách nhiệm giữa path operation, lớp xử lý nghiệp vụ và lớp truy cập dữ liệu như thế nào để dễ kiểm thử và thay đổi?
Trong một ứng dụng FastAPI có nhiều nhóm endpoint cho khách hàng, đơn hàng và báo cáo, anh/chị sẽ tổ chức APIRouter, prefix, tags và các dependency dùng chung ra sao để tránh ghép mọi logic vào một tệp?
Khi phát hành phiên bản mới của API nhưng vẫn phải phục vụ ứng dụng di động cũ, anh/chị sẽ chọn và kiểm chứng chiến lược versioning đường dẫn hoặc hợp đồng dữ liệu như thế nào?
Một endpoint nhận mã đơn trên đường dẫn và các tùy chọn lọc trong query string, anh/chị giải thích cách FastAPI xác định nguồn dữ liệu từ type annotation và tên tham số như thế nào?
Khi query parameter có thể bị bỏ qua nhưng giá trị null và giá trị rỗng mang nghĩa khác nhau, anh/chị sẽ định nghĩa hợp đồng request và kiểm tra ba trường hợp đó ra sao?
Đối với endpoint tìm kiếm có phân trang, sắp xếp và nhiều trạng thái lọc, anh/chị sẽ mô hình hóa tham số, giới hạn giá trị và định nghĩa thứ tự trả về ổn định như thế nào?
Khi hai đường dẫn động và tĩnh như danh sách đơn theo mã và chức năng thống kê cùng tồn tại, anh/chị sẽ rà soát thứ tự khai báo route và nguy cơ nhầm đường dẫn như thế nào?
Một endpoint cần nhận nhiều giá trị cùng tên trong query string, anh/chị sẽ khai báo kiểu danh sách và kiểm tra cách FastAPI phân tích các giá trị gửi lên như thế nào?
Khi tên header hoặc cookie được dùng để xác định ngữ cảnh truy cập, anh/chị sẽ mô tả cách khai báo dữ liệu đầu vào và giới hạn tin cậy của từng nguồn trong FastAPI ra sao?
Một API nhận cả metadata JSON và tệp tải lên trong cùng yêu cầu, anh/chị sẽ phân tích kiểu nội dung HTTP, cách khai báo File/Form và những hạn chế khi kết hợp các dạng body như thế nào?
Khi ứng dụng cho phép tải lên tệp lớn, anh/chị sẽ so sánh lựa chọn UploadFile và nhận bytes trực tiếp xét theo tiêu thụ bộ nhớ, kiểm soát kích thước và xử lý lỗi ra sao?
Đối với endpoint tạo đơn nhận dữ liệu khách hàng và danh sách dòng hàng lồng nhau, anh/chị sẽ tổ chức mô hình Pydantic như thế nào để xác thực cấu trúc và trả lỗi có vị trí trường rõ ràng?
Khi trường số lượng phải lớn hơn không và giá trị tiền phải có giới hạn hợp lý, anh/chị sẽ quyết định đặt ràng buộc ở Pydantic, tầng nghiệp vụ hay cơ sở dữ liệu như thế nào?
Một API cần phân biệt giá trị trường không được gửi với trường được gửi tường minh là null khi cập nhật từng phần, anh/chị sẽ áp dụng mô hình request và cách trích xuất dữ liệu thay đổi như thế nào?
Khi Pydantic nhận giá trị có thể tự chuyển kiểu từ chuỗi sang số, anh/chị sẽ đánh giá lúc nào cần strict validation để tránh chấp nhận dữ liệu không mong muốn như thế nào?
Một yêu cầu chứa hai mốc thời gian có định dạng riêng lẻ hợp lệ nhưng ngày kết thúc trước ngày bắt đầu, anh/chị sẽ thiết kế kiểm tra liên trường trong Pydantic và thông báo lỗi ra sao?
Khi một trường đầu vào có nhiều dạng hợp lệ tùy theo loại giao dịch, anh/chị sẽ dùng mô hình union có discriminator như thế nào để giảm kết quả xác thực nhập nhằng?
Trong Pydantic phiên bản hiện đại, anh/chị sẽ phân biệt vai trò của field validator và model validator khi cần chuẩn hóa dữ liệu và kiểm tra quy tắc nhiều thuộc tính như thế nào?
Một API nhận payload có thuộc tính lạ ngoài schema, anh/chị sẽ lựa chọn chính sách chấp nhận, bỏ qua hoặc từ chối dữ liệu dư và đánh giá ảnh hưởng đến tính tương thích như thế nào?
Khi tên trường trong dữ liệu nguồn khác tên mong muốn trong Python và trong JSON response, anh/chị sẽ xác định alias, quy tắc đọc và quy tắc serialization của Pydantic như thế nào?
Một model response có nhiều trường tùy chọn và giá trị mặc định, anh/chị sẽ phân biệt bỏ qua trường chưa thiết lập với trường có giá trị null khi trả JSON như thế nào?
Khi ứng dụng thay đổi kiểu dữ liệu từ mã số nguyên sang chuỗi định danh, anh/chị sẽ xây bộ kiểm thử Pydantic để phát hiện trường hợp dữ liệu cũ không còn hợp lệ như thế nào?
Một hệ thống lưu ngày giờ ở UTC nhưng trả API cho nhiều múi giờ, anh/chị sẽ xác định mô hình datetime, quy tắc serialization và ngữ nghĩa date-only như thế nào?
Khi dữ liệu nghiệp vụ có Decimal và các trường tiền tệ, anh/chị sẽ kiểm tra cách Pydantic chuyển thành JSON và khả năng mất độ chính xác ở ứng dụng nhận như thế nào?
Một endpoint trả về đối tượng từ ORM chứa nhiều quan hệ và trường bí mật, anh/chị sẽ thiết kế response model thế nào để giữ hợp đồng công khai mà không rò rỉ thuộc tính nội bộ?
Anh/chị sẽ phân biệt response_model, kiểu trả về Python và dữ liệu thực tế do handler trả ra như thế nào khi kiểm tra schema, validation đầu ra và tài liệu OpenAPI?
Khi một endpoint trả 201 lúc tạo mới, 200 lúc lấy dữ liệu và 204 lúc xóa, anh/chị sẽ làm rõ status code, response body và hợp đồng cho client như thế nào?
Một endpoint có thể trả nhiều loại lỗi nghiệp vụ, anh/chị sẽ tổ chức HTTPException, exception handler và mô hình lỗi thống nhất như thế nào để client phân biệt lỗi nhập liệu với lỗi hệ thống?
Khi FastAPI trả lỗi xác thực request với mã 422, anh/chị sẽ kiểm tra phần nào của cấu trúc lỗi để truy ngược đúng tham số sai và tránh đưa chi tiết nhạy cảm ra ngoài?
Đối với API phân trang, anh/chị sẽ phân biệt dữ liệu danh sách, tổng số bản ghi và đường dẫn trang tiếp theo trong response schema như thế nào để không làm client suy đoán?
Khi đội mobile phụ thuộc vào một trường JSON sắp đổi tên, anh/chị sẽ dùng OpenAPI schema diff và kiểm thử hợp đồng để đánh giá thay đổi phá vỡ tương thích như thế nào?
Anh/chị sẽ tổ chức tags, summary, description, examples và mô tả các response để tài liệu OpenAPI của FastAPI giúp người tích hợp hiểu đúng từng endpoint như thế nào?
Khi có hai endpoint được sinh operationId gần giống nhau hoặc tài liệu SDK phát sinh tên khó dùng, anh/chị sẽ xác định cách đặt operationId và kiểm tra tính ổn định của OpenAPI ra sao?
Một endpoint nội bộ không nên hiển thị trong tài liệu công khai, anh/chị sẽ đánh giá cách kiểm soát việc đưa endpoint vào OpenAPI và phân biệt ẩn tài liệu với chặn truy cập như thế nào?
Khi mô hình Pydantic có nhiều ví dụ payload khác nhau, anh/chị sẽ chọn cách đưa examples vào tài liệu request và kiểm tra ví dụ có khớp schema thật như thế nào?
Một ứng dụng sử dụng nhiều thành phần xác thực khác nhau cho API quản trị và API công khai, anh/chị sẽ mô tả security scheme trong OpenAPI mà vẫn kiểm tra phân quyền thực tế ở server như thế nào?
Khi một nhóm route cần cùng thông tin tenant và kết nối database, anh/chị sẽ áp dụng Depends ở cấp ứng dụng, router hoặc endpoint theo ranh giới trách nhiệm như thế nào?
Một dependency trả về người dùng từ token và dependency khác kiểm tra vai trò của người đó, anh/chị sẽ tổ chức chuỗi dependency để tránh lặp logic và vẫn bảo đảm kiểm soát quyền ở mỗi endpoint như thế nào?
FastAPI có thể tái sử dụng kết quả dependency trong cùng request, anh/chị sẽ giải thích hành vi cache theo request và tình huống nào cần chủ động thay đổi cách sử dụng như thế nào?
Khi hai dependency cần dùng cùng một đối tượng truy cập dữ liệu, anh/chị sẽ đánh giá vòng đời tài nguyên và nguy cơ tạo nhiều session hoặc giao dịch ngoài ý muốn như thế nào?
Một dependency sử dụng yield để mở và đóng session database, anh/chị sẽ phân tích thời điểm dọn dẹp tài nguyên khi handler thành công, ném lỗi hoặc trả dữ liệu streaming như thế nào?
Một dependency chứa tham số cấu hình được sử dụng cho nhiều khách hàng, anh/chị sẽ lựa chọn hàm, callable object hoặc lớp dependency để giữ khả năng tái sử dụng và kiểm thử như thế nào?
Khi test endpoint có dependency gọi dịch vụ bên ngoài, anh/chị sẽ sử dụng dependency_overrides như thế nào để kiểm soát kết quả giả lập và bảo đảm không rò cấu hình test sang bài khác?
Một API phân quyền qua OAuth2 bearer token nhưng mới chỉ trích được chuỗi token từ request, anh/chị sẽ phân biệt bước đọc thông tin xác thực với xác minh token và quyền nghiệp vụ như thế nào?
Khi người dùng có token hợp lệ nhưng không có quyền đọc dữ liệu chi nhánh khác, anh/chị sẽ tổ chức kiểm tra phạm vi tài nguyên trong dependency hoặc service thế nào để không phụ thuộc vào giao diện client?
Một frontend chạy khác origin gọi API FastAPI và bị chặn ở bước preflight, anh/chị sẽ phân tích CORS middleware, credentials và sự khác biệt giữa chính sách trình duyệt với authorization như thế nào?
Khi một endpoint đòi hỏi giới hạn số yêu cầu hoặc chặn client gây tải, anh/chị sẽ xem xét tầng ứng dụng, reverse proxy và hạ tầng để thiết kế kiểm soát lưu lượng phù hợp như thế nào?
Một dịch vụ cần nạp model suy luận lớn trước khi nhận request và đóng tài nguyên khi dừng ứng dụng, anh/chị sẽ thiết kế lifespan để khởi tạo, chia sẻ và giải phóng tài nguyên như thế nào?
Khi startup khởi tạo kết nối thất bại ở một trong nhiều worker ASGI, anh/chị sẽ xác định trạng thái sẵn sàng nhận traffic và cách quan sát lỗi khởi tạo như thế nào?
Một ứng dụng dùng biến toàn cục để lưu bộ đếm truy cập, nhưng khi triển khai nhiều ASGI worker số đếm không nhất quán, anh/chị sẽ giải thích phạm vi bộ nhớ và chọn nơi lưu trạng thái dùng chung như thế nào?
Khi ứng dụng có tài nguyên cần sử dụng cho mọi request nhưng không nên được tạo lại ở mỗi endpoint, anh/chị sẽ so sánh app.state, dependency và module global xét theo vòng đời và kiểm thử như thế nào?
Một yêu cầu phải ghi cơ sở dữ liệu và gửi thông báo sau khi giao dịch thành công, anh/chị sẽ xác định ranh giới transaction, background task và lỗi phát sinh sau response như thế nào?
Khi một BackgroundTasks chạy tác vụ gửi email lâu và máy chủ khởi động lại ngay sau khi trả HTTP response, anh/chị sẽ đánh giá bảo đảm thực thi và khả năng cần hàng đợi tác vụ bền vững như thế nào?
Một path operation được khai báo async nhưng gọi thư viện HTTP đồng bộ khiến các request khác bị chậm, anh/chị sẽ giải thích hiện tượng chặn event loop và lựa chọn xử lý phù hợp như thế nào?
Anh/chị sẽ so sánh cách FastAPI thực thi path operation dạng def và async def khi truy cập database hoặc thư viện I/O, và nêu tiêu chí lựa chọn trong ứng dụng thực tế như thế nào?
Khi một endpoint tính toán CPU nặng trong nhiều giây, anh/chị sẽ đánh giá hệ quả với event loop, thread pool và các worker, rồi đề xuất cách đo tải trước khi thiết kế xử lý như thế nào?
Một API đồng thời gửi nhiều request bất đồng bộ tới hai hệ thống bên ngoài, anh/chị sẽ thiết lập timeout, giới hạn đồng thời và phương án thu hồi tài nguyên khi một hệ thống lỗi như thế nào?
Khi client hủy một yêu cầu đang stream dữ liệu lớn, anh/chị sẽ phân tích cancellation, giải phóng kết nối và điều kiện tránh tiếp tục xử lý vô ích ở server như thế nào?
Một endpoint trả dữ liệu từ generator dưới dạng StreamingResponse, anh/chị sẽ kiểm tra thời điểm sinh dữ liệu, đóng tài nguyên và xử lý lỗi sau khi header đã gửi như thế nào?
Khi ứng dụng hỗ trợ WebSocket cho trạng thái thời gian thực bên cạnh HTTP endpoint, anh/chị sẽ làm rõ vòng đời kết nối, xác thực và cách xử lý ngắt kết nối như thế nào?
Một endpoint nhận nhiều yêu cầu cập nhật cùng một tài nguyên, anh/chị sẽ thiết kế xác minh phiên bản dữ liệu và phản hồi xung đột để tránh ghi đè không phát hiện như thế nào?
Khi client retry yêu cầu tạo đơn vì timeout nhưng server có thể đã ghi thành công, anh/chị sẽ đánh giá idempotency key, tính nhất quán kết quả và cách kiểm thử tình huống phản hồi bị mất như thế nào?
Một middleware ghi log thông tin request và response nhưng vô tình đưa token Authorization vào hệ thống quan sát, anh/chị sẽ thiết kế log an toàn và quy tắc che dữ liệu nhạy cảm như thế nào?
Khi một middleware đọc body để kiểm tra nội dung nhưng endpoint phía sau không nhận được body, anh/chị sẽ xem xét ranh giới ASGI receive và cách đo lỗi trong chuỗi xử lý request như thế nào?
Đối với API cần gắn correlation ID xuyên qua các service, anh/chị sẽ xác định điểm tạo, truyền và ghi nhận request ID trong middleware và log như thế nào?
Anh/chị sẽ phân biệt middleware, dependency và exception handler khi cần xử lý logic xuyên suốt như xác thực, quan sát thời gian và định dạng lỗi như thế nào?
Một test FastAPI chỉ kiểm tra status code 200 nhưng response thiếu trường bắt buộc do handler bị thay đổi, anh/chị sẽ xây kiểm thử hợp đồng response và schema Pydantic như thế nào?
Khi cần kiểm tra endpoint với dữ liệu hợp lệ, thiếu trường, sai kiểu và dữ liệu vượt giới hạn, anh/chị sẽ lập bộ trường hợp kiểm thử HTTP và các mã lỗi kỳ vọng như thế nào?
Một test cần xác minh dependency kết nối database được đóng ngay cả khi endpoint phát sinh exception, anh/chị sẽ đo vòng đời tài nguyên và tình huống dọn dẹp như thế nào?
Khi test sử dụng TestClient và cấu hình lifespan để tạo dữ liệu ban đầu, anh/chị sẽ thiết kế fixture để khởi động và kết thúc ứng dụng đúng như môi trường thực như thế nào?
Một endpoint async gọi thêm client HTTP bất đồng bộ ở bên trong, anh/chị sẽ dùng kiểm thử async và client phù hợp như thế nào để phát hiện race, timeout hoặc lỗi cleanup?
Khi một bài test ghi dữ liệu vào database thật nhưng phải không ảnh hưởng bài test tiếp theo, anh/chị sẽ thiết kế cách cô lập database, transaction và dependency override như thế nào?
Một nhóm dùng mock service xác thực khiến mọi bài kiểm thử phân quyền đều đạt dù các endpoint khác thiếu Depends, anh/chị sẽ xây kiểm thử tích hợp để phát hiện route không được bảo vệ như thế nào?
Khi ứng dụng thay đổi OpenAPI sau một bản phát hành, anh/chị sẽ kết hợp kiểm thử schema tự động và bộ client mẫu để phát hiện thay đổi không tương thích như thế nào?
Một endpoint lỗi ngẫu nhiên khi nhiều người gọi cùng lúc dù unit test luôn đạt, anh/chị sẽ thiết kế kiểm thử tải và kiểm tra trạng thái dùng chung, tài nguyên kết nối và giới hạn đồng thời như thế nào?
Khi cấu hình app khác nhau giữa phát triển, staging và production, anh/chị sẽ tổ chức settings, biến môi trường và dữ liệu bí mật để kiểm tra cấu hình trước khi nhận traffic như thế nào?
Một ứng dụng chạy ổn bằng Uvicorn trên máy phát triển nhưng lỗi khi đưa ra sau reverse proxy dưới tiền tố đường dẫn, anh/chị sẽ kiểm tra root_path, forwarded headers và URL trong tài liệu OpenAPI như thế nào?
Khi cần chạy nhiều worker ASGI để tăng khả năng phục vụ, anh/chị sẽ đánh giá cơ chế phân bổ kết nối, giới hạn tài nguyên và trạng thái không chia sẻ giữa các tiến trình như thế nào?
Một dịch vụ FastAPI mất request đang xử lý khi hệ thống triển khai bản mới, anh/chị sẽ xác định quy trình graceful shutdown và giới hạn thời gian dừng cho các request đang chạy như thế nào?
Để phân biệt ứng dụng còn sống với ứng dụng sẵn sàng phục vụ sau khi khởi tạo dependency, anh/chị sẽ thiết kế và kiểm thử health check cùng readiness check như thế nào?
Một endpoint chậm ở production nhưng đo trong handler chỉ thấy thời gian ngắn, anh/chị sẽ phân tích hàng đợi, reverse proxy, network và truy cập database khi đo độ trễ đầu-cuối như thế nào?
Khi một số request thất bại sau khi deploy nhưng log không thể liên kết với từng phiên bản đang chạy, anh/chị sẽ xác định metadata bản phát hành, trace và chỉ số lỗi cần thu thập ra sao?
Một API có nhiều request đồng thời và tốc độ lỗi tăng khi database cạn connection pool, anh/chị sẽ xác định cách đo số kết nối, thời gian chờ và quy tắc cấp phát/đóng session như thế nào?
Khi ứng dụng cần phát hành trên container với ASGI server, anh/chị sẽ xác định command khởi chạy, cấu hình worker, quản lý signal, biến môi trường và kiểm tra startup trước khi bàn giao như thế nào?
