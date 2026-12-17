Một công cụ CLI Python nhận đường dẫn dữ liệu, định dạng xuất và cờ ghi đè, bạn sẽ tổ chức argparse để kiểm tra tham số và hiển thị thông báo trợ giúp rõ ràng như thế nào?
Khi công cụ có các lệnh con import, export và validate với những tham số riêng, bạn sẽ thiết kế giao diện dòng lệnh để tránh trùng logic và tránh xung đột tên tùy chọn ra sao?
Một chương trình CLI được gọi từ cron nhưng người dùng nhập thiếu tham số bắt buộc, bạn sẽ quy định exit code, stdout và stderr như thế nào để hệ thống tự động hóa phát hiện lỗi?
Khi một CLI xuất dữ liệu JSON cho chương trình khác đọc qua pipe, bạn sẽ tách thông báo tiến trình, cảnh báo và kết quả máy đọc được như thế nào?
Một công cụ cần xử lý đường dẫn tương đối khi chạy từ nhiều working directory khác nhau, bạn sẽ xác định vị trí file cấu hình và dữ liệu ra sao?
Khi ứng dụng nhận cấu hình từ đối số CLI, biến môi trường và file cấu hình, bạn sẽ thiết kế thứ tự ưu tiên, kiểm tra kiểu và thông báo lỗi như thế nào?
Một ứng dụng chạy tốt trên laptop nhưng thiếu biến môi trường khi triển khai trong container, bạn sẽ tổ chức validation cấu hình lúc startup và cơ chế fail-fast ra sao?
Khi mật khẩu database bị đặt trực tiếp trong file cấu hình được commit lên repository, bạn sẽ tổ chức lại cách phân phối và xoay vòng secret như thế nào?
Bạn sẽ phân biệt vai trò của venv, trình thông dịch Python và công cụ cài đặt package khi nhiều dự án trên cùng máy yêu cầu phiên bản dependency khác nhau ra sao?
Một dự án hoạt động với Python 3.11 nhưng thất bại trên Python 3.13, bạn sẽ khai báo và kiểm tra phạm vi phiên bản Python được hỗ trợ như thế nào?
Khi dependency được khai báo theo khoảng phiên bản nhưng hai lần cài từ cùng source cho kết quả khác nhau, bạn sẽ đánh giá lock file và chiến lược build tái lập ra sao?
Một ứng dụng cần dependency chỉ dùng để chạy test hoặc lint, bạn sẽ phân tách phụ thuộc phát triển và phụ thuộc runtime trong cấu hình dự án như thế nào?
Trong pyproject.toml, metadata của dự án, hệ thống build và khai báo phụ thuộc có vai trò khác nhau ra sao trong quá trình đóng gói một ứng dụng Python?
Một thư viện nội bộ có cấu trúc src/ nhưng import chạy khi đứng ở repository root và lỗi sau khi đóng gói, bạn sẽ phát hiện vấn đề về đường dẫn import như thế nào?
Một module trong package được chạy bằng python file.py rồi xảy ra lỗi relative import, bạn sẽ giải thích khác biệt với python -m package.module ra sao?
Khi một file ứng dụng được import trong bài test và vô tình khởi động server ngay lập tức, bạn sẽ tổ chức entry point và điều kiện __name__ == "__main__" như thế nào?
Một CLI cần được cài đặt thành lệnh thực thi sau khi pip install, bạn sẽ cấu hình console script entry point và kiểm tra hành vi sau khi cài wheel ra sao?
Bạn sẽ phân biệt sdist và wheel về thành phần phân phối, nhu cầu build ở máy cài đặt và các rủi ro thiếu file dữ liệu như thế nào?
Một package Python chứa template và file cấu hình mẫu nhưng bản wheel cài xong không có các file này, bạn sẽ kiểm tra và tổ chức dữ liệu package ra sao?
Khi đóng gói một ứng dụng dùng thư viện có native extension, bạn sẽ xây ma trận kiểm thử tương thích hệ điều hành, kiến trúc CPU và phiên bản Python như thế nào?
Một thư viện có các nhóm tính năng tùy chọn như database, cloud và web, bạn sẽ thiết kế optional dependencies để tránh buộc mọi người dùng cài tất cả như thế nào?
Khi nâng một package từ bản cũ lên bản mới làm thay đổi API, bạn sẽ áp dụng chiến lược pin, thử nghiệm tương thích và rollback dependency ra sao?
Một đội dùng requirements.txt cho môi trường triển khai và pyproject.toml cho thư viện, bạn sẽ tránh để các nguồn khai báo phụ thuộc mâu thuẫn với nhau như thế nào?
Khi cùng một tên module xuất hiện trong project và package bên thứ ba, bạn sẽ điều tra hiện tượng import nhầm và xác định file thực sự được nạp ra sao?
Bạn sẽ quyết định khi nào dùng import tuyệt đối và khi nào dùng import tương đối bên trong một package có nhiều submodule như thế nào?
Một package có mã khởi tạo phức tạp trong __init__.py làm import chậm và gây side effect, bạn sẽ xác định lại ranh giới API công khai ra sao?
Khi hai module Python import vòng và một biến chưa được khởi tạo đã bị đọc, bạn sẽ chẩn đoán quan hệ phụ thuộc và tái cấu trúc module như thế nào?
Một công cụ CLI cần chạy trên Windows và Linux, bạn sẽ xử lý khác biệt về đường dẫn, encoding, dấu xuống dòng và quyền thực thi như thế nào?
Khi thao tác với file lớn, bạn sẽ chọn đọc toàn bộ vào bộ nhớ hay xử lý dạng stream, và sẽ đo giới hạn bộ nhớ cũng như tốc độ ra sao?
Một ứng dụng dùng logging và print lẫn lộn khiến thông tin lỗi không nhất quán, bạn sẽ thiết kế mức log, format và đầu ra phù hợp cho CLI lẫn dịch vụ web như thế nào?
Khi một tham số dòng lệnh có thể bị người dùng nhập sai kiểu hoặc vượt giới hạn, bạn sẽ phân biệt lỗi sử dụng CLI với lỗi runtime và viết thông báo phục hồi ra sao?
Một CLI chạy nhiều bước ghi file và bị dừng giữa chừng, bạn sẽ thiết kế file tạm, thao tác thay thế và cơ chế chạy lại để tránh để lại đầu ra không hoàn chỉnh như thế nào?
Khi một package được phát hành lên kho nội bộ, bạn sẽ tổ chức phiên bản, changelog, kiểm thử artifact đã cài đặt và quyền truy cập kho như thế nào?
Một chương trình Python nhận ngày giờ và mã hóa văn bản từ môi trường hệ thống, bạn sẽ kiểm tra phụ thuộc timezone, locale và encoding trước khi đưa vào production ra sao?
Khi bảo trì ứng dụng có nhiều dependency chuyển tiếp, bạn sẽ phát hiện package dễ bị tấn công và tổ chức quá trình cập nhật mà không phá tương thích như thế nào?
Một dự án cần phục vụ cả API đồng bộ và WebSocket, bạn sẽ so sánh giao diện WSGI với ASGI và giải thích ảnh hưởng tới cách chọn framework, server như thế nào?
Trong một dịch vụ Python, ứng dụng WSGI và WSGI server có trách nhiệm khác nhau ra sao từ lúc nhận request HTTP đến khi trả response?
Khi chạy ứng dụng ASGI bằng một process server, bạn sẽ giải thích vai trò của event loop, coroutine và việc xử lý nhiều kết nối đang chờ I/O như thế nào?
Một route async của web framework gọi thư viện đọc file hoặc HTTP đồng bộ mất vài giây, bạn sẽ xác định nguyên nhân nghẽn event loop và cách xử lý ra sao?
Khi một tác vụ xử lý ảnh nặng CPU được gọi trong async endpoint, bạn sẽ cân nhắc executor, worker process và hàng đợi nền theo giới hạn tài nguyên như thế nào?
Một API nhận body JSON có trường bị thiếu, sai kiểu hoặc giá trị vượt giới hạn, bạn sẽ tổ chức schema validation và phân biệt lỗi client với lỗi server như thế nào?
Khi deserialize JSON thành object domain, bạn sẽ tránh việc client tự ý ghi các trường như is_admin, owner_id hoặc status bằng cách nào?
Một API cho phép cập nhật một phần profile, bạn sẽ phân biệt PUT với PATCH và quy ước xử lý trường không gửi, trường null, trường bị xóa ra sao?
Một POST tạo tài nguyên thành công cần trả ID mới, bạn sẽ chọn status code, body và Location header như thế nào để client có thể tiếp tục sử dụng tài nguyên?
Một request gửi phương thức không được hỗ trợ trên một path hợp lệ, bạn sẽ phân biệt 404, 405 và thông tin Allow header khi thiết kế route ra sao?
Khi API phải phân biệt lỗi không xác thực, thiếu quyền, dữ liệu không tồn tại và xung đột trạng thái, bạn sẽ xây bảng ánh xạ lỗi sang mã HTTP như thế nào?
Một API trả danh sách bản ghi lớn, bạn sẽ chọn cách phân trang, sắp xếp ổn định và giới hạn tham số page size để tránh bỏ hoặc trùng bản ghi như thế nào?
Khi nhiều client cập nhật cùng một tài nguyên qua REST, bạn sẽ phân tích optimistic concurrency, version hoặc ETag để tránh lost update ra sao?
Một endpoint tạo thanh toán có thể bị client gửi lại sau timeout, bạn sẽ thiết kế idempotency key và lưu kết quả xử lý để tránh ghi tiền hai lần như thế nào?
Khi cùng một API phải phục vụ web browser và ứng dụng di động, bạn sẽ chọn chiến lược versioning, deprecation và quản lý hợp đồng response như thế nào?
Một dịch vụ trả datetime, Decimal và UUID trong JSON, bạn sẽ chọn biểu diễn trên wire để không mất độ chính xác hoặc hiểu nhầm timezone như thế nào?
Khi một response JSON chứa dữ liệu do người dùng nhập, bạn sẽ kiểm soát Content-Type, encoding và rủi ro phản hồi bị diễn giải sai thành HTML như thế nào?
Một trang web dùng cookie phiên đăng nhập, bạn sẽ đánh giá Secure, HttpOnly, SameSite và cơ chế CSRF ở các endpoint thay đổi dữ liệu như thế nào?
Một API dùng bearer token do identity provider phát hành, bạn sẽ kiểm tra chữ ký, issuer, audience, thời hạn và quyền hạn trước khi cho phép truy cập ra sao?
Khi middleware xác thực và middleware logging đều cần dữ liệu request-scoped, bạn sẽ tổ chức context theo request và tránh lưu thông tin người dùng trong biến global như thế nào?
Một frontend ở origin khác gọi API kèm credential, bạn sẽ cấu hình CORS preflight và danh sách origin cho phép như thế nào để không mở quyền tùy tiện?
Khi API nhận file upload rất lớn hoặc multipart nhiều phần, bạn sẽ đặt giới hạn dung lượng, streaming và validation nội dung ở đâu để tránh cạn tài nguyên?
Một endpoint cho phép người dùng tải file theo tên trong URL, bạn sẽ phòng path traversal và kiểm tra quyền truy cập từng file như thế nào?
Một middleware rate limit dùng địa chỉ IP từ forwarded header khi dịch vụ nằm sau proxy, bạn sẽ xác định proxy tin cậy và tránh giả mạo IP ra sao?
Khi một API có cả endpoint public và endpoint chứa dữ liệu nhạy cảm, bạn sẽ thiết kế kiểm tra quyền ở tầng route, service và truy vấn DB để ngăn truy cập chéo tenant như thế nào?
Một lỗi chưa dự đoán trong handler làm lộ stack trace vào HTTP response, bạn sẽ tổ chức exception handler chung và log có correlation ID như thế nào?
Trong một request có nhiều middleware, bạn sẽ đo thời gian ở từng tầng, kiểm tra thứ tự thực thi và xác định middleware nào được phép thay response ra sao?
Khi một dịch vụ thực hiện nhiều lời gọi HTTP ra ngoài trong request của client, bạn sẽ xác định timeout tổng, timeout từng hop và ngân sách thời gian còn lại như thế nào?
Một web server cần hỗ trợ streaming response nhưng generator phát lỗi sau khi header đã gửi, bạn sẽ xử lý log, dọn tài nguyên và giao thức báo thất bại như thế nào?
Khi khách hàng ngắt kết nối giữa lúc handler đang xử lý, bạn sẽ kiểm tra khả năng phát hiện disconnect và hủy các tác vụ I/O bên dưới trong WSGI hoặc ASGI ra sao?
Một dịch vụ cần đọc client IP và scheme thực khi vận hành sau load balancer TLS termination, bạn sẽ cấu hình trusted proxy headers và kiểm thử redirect như thế nào?
Khi server cần chạy nhiều worker process, bạn sẽ giải thích vì sao biến global trong Python không thể được coi là bộ nhớ chia sẻ nhất quán giữa các worker như thế nào?
Một ứng dụng cần xử lý WebSocket có kết nối lâu dài và xác thực theo phiên, bạn sẽ thiết kế lifecycle, heartbeat và cleanup khi client mất kết nối như thế nào?
Khi chọn giữa session cookie và access token cho ứng dụng Python, bạn sẽ cân nhắc bảo mật trình duyệt, thu hồi phiên và phạm vi lưu trạng thái như thế nào?
Một tổ chức muốn công bố OpenAPI cho dịch vụ, bạn sẽ đồng bộ contract, validation, mã lỗi và kiểm thử tương thích giữa tài liệu với runtime như thế nào?
Khi ứng dụng Python truy cập PostgreSQL hoặc MySQL qua driver, bạn sẽ tổ chức kết nối và connection pool để đáp ứng nhiều request mà không mở kết nối mới liên tục như thế nào?
Một SQL query được ghép từ chuỗi tìm kiếm của người dùng bằng f-string, bạn sẽ phân tích nguy cơ SQL injection và dùng tham số hóa theo driver ra sao?
Khi dùng ORM để tải danh sách đơn hàng và truy cập customer của từng đơn, bạn sẽ phát hiện và khắc phục vấn đề N+1 query như thế nào?
Một API có nhiều thao tác ghi cần cùng thành công hoặc cùng thất bại, bạn sẽ xác định ranh giới transaction và thời điểm commit/rollback ra sao?
Trong ORM, unit of work hoặc session có thời gian sống như thế nào, và vì sao dùng chung một session giữa nhiều request đồng thời có thể gây lỗi?
Khi một API trả về object ORM rồi session đã bị đóng trước lúc serialize quan hệ lazy-loaded, bạn sẽ phát hiện nguyên nhân và tổ chức tải dữ liệu như thế nào?
Một transaction cập nhật tồn kho rồi gọi HTTP sang dịch vụ thanh toán, bạn sẽ đánh giá rủi ro giữ khóa DB lâu và phương án tách các bước ra sao?
Khi hai request cùng đọc version của bản ghi rồi cùng cập nhật, bạn sẽ thiết kế optimistic locking và cách phản hồi xung đột cho client như thế nào?
Một giao dịch bị deadlock và database yêu cầu retry, bạn sẽ phân biệt lỗi tạm thời với lỗi nghiệp vụ và thiết kế retry có giới hạn ra sao?
Khi database gặp sự cố sau lệnh COMMIT nhưng trước khi ứng dụng nhận xác nhận, bạn sẽ xử lý trạng thái kết quả không chắc chắn để tránh lặp tác dụng phụ như thế nào?
Bạn sẽ giải thích các isolation level phổ biến của database và cách chọn mức phù hợp khi tính số dư, đặt chỗ hoặc đọc báo cáo như thế nào?
Một dịch vụ dùng SQLite khi phát triển nhưng triển khai PostgreSQL, bạn sẽ chuẩn bị kiểm thử khác biệt về kiểu dữ liệu, transaction và SQL dialect như thế nào?
Khi migration thêm trường bắt buộc vào bảng chứa hàng triệu bản ghi, bạn sẽ triển khai schema, backfill và chuyển code theo từng bước tương thích như thế nào?
Nhiều replica Python cùng khởi động và chạy migration đồng thời, bạn sẽ thiết kế quy trình migration độc lập và điều phối để tránh tranh chấp như thế nào?
Một truy vấn lọc theo tenant và thời gian chậm dần khi dữ liệu lớn, bạn sẽ dùng execution plan, chỉ mục và giới hạn kết quả để điều tra như thế nào?
Khi một câu SQL được gọi rất thường xuyên nhưng mỗi lần chỉ lấy một số trường, bạn sẽ so sánh lựa chọn truy vấn DTO, ORM entity đầy đủ và projection như thế nào?
Một endpoint dùng offset pagination trên bảng liên tục được thêm bản ghi, bạn sẽ đánh giá keyset pagination và điều kiện sắp xếp ổn định như thế nào?
Khi mã ứng dụng dùng giá trị datetime không có timezone để ghi DB, bạn sẽ thiết kế hợp đồng lưu UTC và chuyển đổi theo múi giờ người dùng ra sao?
Một API cho phép sắp xếp theo tên cột do client truyền, bạn sẽ phân biệt tham số hóa giá trị với việc whitelist định danh cột trong câu SQL như thế nào?
Khi xử lý hàng chục nghìn bản ghi trong một transaction lớn, bạn sẽ đo bộ nhớ, thời gian giữ khóa và cân nhắc chia batch mà vẫn giữ tính đúng đắn ra sao?
Một API cần cập nhật lại cache sau khi transaction DB commit, bạn sẽ tránh trường hợp cache nhận trạng thái chưa commit hoặc không nhất quán như thế nào?
Khi muốn dùng async database driver bên trong ASGI endpoint, bạn sẽ kiểm tra khác biệt giữa driver đồng bộ và driver async cũng như giới hạn connection pool ra sao?
Một service mở kết nối DB ở import-time rồi bị fork thành nhiều worker process, bạn sẽ giải thích rủi ro chia sẻ kết nối qua process và cách khởi tạo lại như thế nào?
Một ứng dụng truy cập nhiều database hoặc external service trong cùng workflow, bạn sẽ phân tích giới hạn của một transaction cục bộ và khả năng dùng saga như thế nào?
Một tính năng gửi email sau khi tạo đơn hàng nhưng worker có thể crash giữa bước ghi DB và phát job, bạn sẽ thiết kế transactional outbox để không mất sự kiện ra sao?
Khi queue cung cấp cơ chế giao lại message, bạn sẽ thiết kế xử lý idempotent ở worker Python để một job không gửi thông báo hoặc trừ tiền hai lần như thế nào?
Một tác vụ nền thất bại vì dependency trả 503, bạn sẽ chọn retry policy, exponential backoff, jitter và giới hạn số lần thử như thế nào?
Khi một message luôn gây lỗi do dữ liệu không hợp lệ, bạn sẽ dùng dead-letter queue và cơ chế kiểm tra hoặc xử lý lại thủ công như thế nào?
Một hệ thống có producer tạo job nhanh hơn worker xử lý, bạn sẽ xây backpressure, giới hạn queue và chính sách từ chối công việc mới như thế nào?
Khi worker đang xử lý job dài mà nhận tín hiệu shutdown, bạn sẽ thiết kế dừng nhận việc, hoàn thành hoặc bàn giao job và ack an toàn ra sao?
Một tác vụ báo cáo được kích hoạt bởi HTTP nhưng mất vài phút để xong, bạn sẽ thiết kế endpoint tạo job, mã theo dõi trạng thái và cách nhận kết quả như thế nào?
Khi công việc nền được tạo bằng asyncio.create_task trong handler rồi request kết thúc, bạn sẽ phân tích vòng đời, lỗi không được bắt và độ bền của tác vụ như thế nào?
Bạn sẽ so sánh task thực thi trong cùng process, worker process riêng và queue phân tán về độ bền, retry, scale và giám sát như thế nào?
Một job gửi webhook cho đối tác bị timeout sau khi đối tác có thể đã nhận, bạn sẽ thiết kế định danh event và cơ chế gửi lại để tránh xử lý trùng như thế nào?
Một hệ thống dùng tác vụ định kỳ hằng đêm trên nhiều replica, bạn sẽ bảo đảm chỉ có một scheduler thực thi từng kỳ hoặc xử lý chấp nhận chạy lặp ra sao?
Một pipeline nền cần ghi tiến độ và trạng thái thất bại để người dùng xem lại, bạn sẽ thiết kế lưu state, retention và quyền truy cập kết quả job như thế nào?
Khi viết test cho một CLI Python, bạn sẽ kiểm tra exit code, nội dung stdout/stderr và tác động lên file hệ thống mà không gọi dữ liệu production như thế nào?
Một bộ test dùng pytest fixtures để tạo database tạm, bạn sẽ xác định phạm vi fixture và bước cleanup để các test không làm nhiễm dữ liệu nhau ra sao?
Khi hàm xử lý phải đúng với nhiều dạng đầu vào hợp lệ và không hợp lệ, bạn sẽ dùng parametrized tests để thể hiện các trường hợp biên như thế nào?
Một test API chỉ kiểm tra HTTP status mà không xác minh dữ liệu thay đổi trong database, bạn sẽ bổ sung những phép assert nào để phát hiện lỗi transaction ra sao?
Khi viết integration test cho ứng dụng WSGI hoặc ASGI, bạn sẽ chọn test client và xác minh middleware, dependency injection, validation cùng response thực như thế nào?
Một bài test async Python cần kiểm tra endpoint gọi nhiều coroutine, bạn sẽ tổ chức event loop, fixture async và teardown để tránh task rò rỉ ra sao?
Khi test một hàm có gọi API đối tác, bạn sẽ phân biệt dùng mock, fake server và integration test thật để cân bằng tốc độ với độ tin cậy như thế nào?
Một test dùng mock nhưng mock luôn trả thành công nên bỏ sót lỗi timeout, bạn sẽ xây ma trận lỗi mạng, HTTP 429, 503 và dữ liệu sai như thế nào?
Bạn sẽ dùng monkeypatch hoặc dependency injection để thay biến môi trường, đồng hồ và random generator trong test mà không để trạng thái rò sang test khác ra sao?
Một test chỉ pass nếu chạy một mình nhưng fail khi chạy cả suite, bạn sẽ điều tra shared module state, cache, thứ tự thực thi và tài nguyên chưa dọn như thế nào?
Một API có hợp đồng OpenAPI và nhiều client phụ thuộc, bạn sẽ thiết kế contract tests để phát hiện thay đổi schema, mã lỗi và trường tùy chọn ra sao?
Khi một migration mới phải chạy với dữ liệu cũ trong production, bạn sẽ xây bài test trên schema và dữ liệu trước nâng cấp như thế nào?
Một hàng đợi có thể giao message hai lần, bạn sẽ viết integration test chứng minh worker idempotent và xử lý crash giữa DB commit với ack như thế nào?
Khi một worker bị hủy đúng lúc đang xử lý file lớn, bạn sẽ kiểm tra cleanup, trạng thái job và khả năng chạy lại sau sự cố ra sao?
Bạn sẽ phân biệt unit test, integration test, end-to-end test và smoke test trong pipeline phát hành dịch vụ Python như thế nào?
Một đội có test coverage cao nhưng vẫn gặp lỗi bảo mật và nghiệp vụ, bạn sẽ đánh giá giới hạn của coverage và ưu tiên test theo rủi ro như thế nào?
Một ứng dụng nhận hàng nghìn request đồng thời, bạn sẽ thiết kế load test đo throughput, latency phân vị, tỷ lệ lỗi và mức sử dụng tài nguyên như thế nào?
Khi benchmark một endpoint ASGI có cả CPU-bound và I/O-bound code, bạn sẽ xác định bottleneck tại event loop, worker, database hay downstream như thế nào?
Một dịch vụ sử dụng một global cache mutable trong nhiều request, bạn sẽ kiểm tra vấn đề thread safety, process isolation và cơ chế làm mới cache ra sao?
Khi ứng dụng khởi động cần mở connection pool, tạo HTTP client và tải cấu hình, bạn sẽ tổ chức lifecycle startup/shutdown để mọi tài nguyên được đóng đúng cách như thế nào?
Một server cần dừng khi nhận SIGTERM nhưng vẫn có request đang chạy và job đã nhận, bạn sẽ thiết kế graceful shutdown có deadline và các bước thoát theo thứ tự ra sao?
Bạn sẽ phân biệt liveness với readiness của dịch vụ và xác định dependency nào thực sự cần kiểm tra trước khi nhận traffic như thế nào?
Khi chạy nhiều worker WSGI hoặc ASGI sau reverse proxy, bạn sẽ xác định số worker, concurrency, timeout và cách cân bằng CPU/RAM theo tải thực tế ra sao?
Một container chạy Python bị khởi động lại liên tục vì lỗi import hoặc cấu hình, bạn sẽ thiết kế startup logging, health check và chiến lược phát hiện lỗi sớm như thế nào?
Khi xây Docker image cho ứng dụng Python, bạn sẽ giảm kích thước, không chạy dưới quyền root và giữ build reproducible mà không làm lộ secret như thế nào?
Một dự án chạy được bằng pip install -e ở máy dev nhưng wheel cài trên server thiếu module, bạn sẽ kiểm thử artifact đóng gói trong môi trường sạch ra sao?
Khi CI cần chạy trên nhiều phiên bản Python và hệ điều hành, bạn sẽ xây ma trận lint, type check, test và kiểm thử packaging trước phát hành như thế nào?
Một bản phát hành yêu cầu nâng dependency cùng lúc với migration database, bạn sẽ bố trí các bước tương thích ngược, canary và rollback ra sao?
Khi triển khai rolling update có instance cũ và mới cùng xử lý request, bạn sẽ thiết kế schema DB và thông điệp hàng đợi để hai phiên bản cùng hoạt động an toàn như thế nào?
Một dịch vụ bị tăng tỷ lệ lỗi sau khi phát hành, bạn sẽ dùng log có cấu trúc, correlation ID, metrics và distributed tracing để khoanh vùng nguyên nhân như thế nào?
Khi ghi log exception của request, bạn sẽ giữ đủ thông tin gỡ lỗi nhưng tránh ghi mật khẩu, token và dữ liệu cá nhân nhạy cảm bằng cách nào?
Một hệ thống dùng nhiều SDK gọi API ngoài, bạn sẽ cấu hình connect/read timeout, giới hạn retry và circuit breaker để không làm sự cố lan rộng như thế nào?
Khi database pool cạn nhưng CPU còn thấp, bạn sẽ kiểm tra số kết nối, thời gian giữ transaction, query chậm và thao tác quên đóng session ra sao?
Một dịch vụ Python phải chạy thường xuyên trên môi trường không có truy cập Internet, bạn sẽ tổ chức kho wheel nội bộ và xác minh tính toàn vẹn artifact khi cài đặt như thế nào?
Một dự án muốn tách code CLI và web service nhưng dùng chung logic nghiệp vụ, bạn sẽ tổ chức các layer, module và dependency direction để tránh import framework vào domain ra sao?
Khi một ứng dụng Python có nhiều điểm cấu hình theo môi trường, bạn sẽ bảo đảm giá trị mặc định an toàn, tính nhất quán và việc thay đổi cấu hình không cần sửa source như thế nào?
Một nhóm muốn phát hành cả CLI lẫn dịch vụ web từ cùng repository, bạn sẽ quy định version, changelog, entry point và quy trình release cho từng artifact ra sao?
Khi bàn giao ứng dụng Python cho đội vận hành, bạn sẽ tài liệu hóa phương án triển khai, môi trường, cấu hình, migration, health check, backup và cách rollback như thế nào?
