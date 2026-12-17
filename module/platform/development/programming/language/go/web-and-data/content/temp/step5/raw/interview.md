Một nhóm xây dịch vụ HTTP bằng net/http và Handler nhưng logic truy cập dữ liệu, xác thực và định dạng phản hồi bị trộn trong từng handler; bạn sẽ phân tách trách nhiệm và quản lý phụ thuộc ra sao để dễ kiểm thử?
Một dịch vụ Go đăng ký nhiều tuyến đường có path parameter và method khác nhau, nhưng sau khi nâng phiên bản Go một số URL được định tuyến khác dự kiến; bạn sẽ đánh giá hành vi ServeMux và kiểm thử tương thích thế nào?
Khi thiết kế middleware ghi log và đo thời gian cho net/http, bạn sẽ bọc http.Handler như thế nào để không làm mất thông tin trạng thái HTTP, panic và thời gian hủy request?
Một HTTP handler xử lý tệp lớn bằng cách đọc toàn bộ request body vào RAM trước khi parse; bạn sẽ đặt giới hạn kích thước, đọc streaming và xử lý yêu cầu bị ngắt như thế nào?
Một API nhận JSON từ client nhưng decoder bỏ qua trường không biết và chấp nhận nhiều đối tượng JSON nối tiếp; bạn sẽ kiểm soát hợp đồng đầu vào và xác thực cấu trúc payload ra sao?
Khi một HTTP endpoint trả response JSON nhưng lỗi xảy ra sau khi đã ghi header và một phần body, bạn sẽ tổ chức xử lý để tránh response nửa thành công nửa lỗi như thế nào?
Một handler ghi thông báo lỗi thô từ database vào response 500 và đồng thời log dữ liệu cá nhân; bạn sẽ chuẩn hóa lỗi công khai, thông tin nội bộ và mã truy vết ra sao?
Bạn sẽ quyết định dùng http.Error, một envelope JSON nhất quán hay trả trực tiếp domain response trong các endpoint REST của Go dựa trên tiêu chí nào?
Một API trả danh sách hàng trăm nghìn bản ghi nhưng client cần chỉ một trang; bạn sẽ thiết kế limit, cursor, thứ tự ổn định và cách xác minh cursor để tránh bỏ sót dữ liệu như thế nào?
Một nhóm dùng offset pagination cho bảng đơn hàng cập nhật liên tục khiến kết quả trang hai trùng trang một; bạn sẽ giải thích nguyên nhân và lựa chọn chiến lược phân trang phù hợp ra sao?
Đối với endpoint PUT cập nhật tài nguyên và PATCH cập nhật một phần, bạn sẽ phân biệt ngữ nghĩa idempotency, trường vắng mặt và giá trị null như thế nào?
Một client retry POST khi hết thời gian chờ và tạo hai đơn hàng giống nhau; bạn sẽ xây cơ chế idempotency key cùng lưu trữ kết quả và kiểm tra đồng thời ra sao?
Một API cho phép tìm kiếm và sắp xếp theo tên cột do client gửi, nhưng tầng repository nối trực tiếp chuỗi SQL; bạn sẽ phân tách validation và whitelist trường sắp xếp thế nào?
Khi một API phải thay đổi schema phản hồi mà vẫn phục vụ client cũ, bạn sẽ chọn versioning, bổ sung trường và quy tắc loại bỏ trường ra sao?
Một dịch vụ REST trả 200 cho cả lỗi validation lẫn lỗi xung đột nghiệp vụ; bạn sẽ thiết kế mã HTTP 400, 401, 403, 404, 409 và 422 theo ngữ nghĩa nào?
Khi client gửi If-Match cùng ETag để sửa dữ liệu đã đọc, bạn sẽ triển khai kiểm tra điều kiện và xử lý ghi đồng thời ở lớp HTTP lẫn database như thế nào?
Một endpoint công khai có dữ liệu ít thay đổi nhưng luôn tính toán lại, bạn sẽ thiết kế ETag, Cache-Control và chính sách làm mới mà không cache nhầm dữ liệu cá nhân ra sao?
Một API có nhiều phương thức GET, HEAD, POST và OPTIONS, bạn sẽ kiểm tra hành vi idempotent, phản hồi cho method không được hỗ trợ và preflight CORS như thế nào?
Ứng dụng dùng cookie session và cho phép thao tác đổi email, nhưng chỉ giới hạn CORS mà không có bảo vệ CSRF; bạn sẽ phân tích mô hình đe dọa và kiểm soát ở server thế nào?
Một dịch vụ xác thực JWT do nhiều nhà phát hành cung cấp; bạn sẽ xác minh chữ ký, audience, issuer, thời hạn, rotation của khóa và phân quyền tài nguyên ra sao?
Khi triển khai HTTPS ở reverse proxy trước Go server, bạn sẽ xác định cách tin cậy X-Forwarded-For, X-Forwarded-Proto và Host để tránh spoofing như thế nào?
Một server Go dùng http.Server mà không cấu hình các loại timeout và bị slow client chiếm kết nối lâu; bạn sẽ lựa chọn ReadHeaderTimeout, ReadTimeout, WriteTimeout và IdleTimeout ra sao?
Khi endpoint thực hiện truy vấn database trong một request đã bị client ngắt kết nối, bạn sẽ truyền r.Context() xuống từng tầng và phân biệt lỗi hủy với lỗi backend thế nào?
Một endpoint gửi dữ liệu theo từng chunk hoặc Server-Sent Events, nhưng proxy vẫn buffer và client không nhận sớm; bạn sẽ chẩn đoán flushing, headers và giới hạn streaming ra sao?
Một ứng dụng upload nhiều tệp dùng ParseMultipartForm nhưng thư mục tạm tăng không kiểm soát; bạn sẽ giới hạn body, lưu file streaming và dọn tài nguyên thế nào?
Nếu cần hỗ trợ graceful shutdown khi có HTTP request dài đang chạy, bạn sẽ phối hợp shutdown, context, thời hạn chờ và đóng nguồn nhận request mới ra sao?
Một service Go vừa trả API HTTP vừa nhận webhook từ nhà cung cấp, nhưng webhook có thể bị gửi lại; bạn sẽ kiểm tra chữ ký trên raw body và chống xử lý trùng thế nào?
Khi cần bảo vệ API khỏi quá tải do một client gửi quá nhiều request, bạn sẽ thiết kế rate limit theo tài khoản/IP, cửa sổ thời gian và lưu trữ chia sẻ giữa instance ra sao?
Một handler lấy nhiều dữ liệu độc lập từ các dịch vụ khác nhưng gọi nối tiếp khiến p99 tăng mạnh; bạn sẽ dùng fan-out có giới hạn và gom lỗi theo deadline thế nào?
Một hệ thống gửi HTTP request ra ngoài bằng http.Client mới cho từng tác vụ làm tăng số socket và latency; bạn sẽ cấu hình tái sử dụng Transport và connection pooling ra sao?
Một ứng dụng gọi API bên thứ ba không có timeout cấp client, đôi khi goroutine treo mãi khi upstream ngừng phản hồi; bạn sẽ đặt giới hạn thời gian ở những tầng nào?
Khi dùng context.WithTimeout trong hàm truy vấn và HTTP outbound, bạn sẽ bảo đảm gọi cancel và không che mất deadline gốc của request như thế nào?
Một client Go gặp lỗi mạng và tự động retry mọi POST, gây tác dụng phụ lặp; bạn sẽ phân loại lỗi có thể retry, backoff, jitter và điều kiện idempotency ra sao?
Một dịch vụ phải gọi cả endpoint IPv4 lẫn IPv6 và chỉ hoạt động trong môi trường dev; bạn sẽ kiểm tra DNS, net.Dialer, timeout và phương án fallback địa chỉ như thế nào?
Một hệ thống sử dụng TLS với dịch vụ ngoài nhưng tắt kiểm tra chứng chỉ để thử nhanh, rồi mang cấu hình lên production; bạn sẽ bảo đảm xác thực hostname và quản lý CA tin cậy thế nào?
Khi chạy Go API sau load balancer có HTTP/2 và kết nối keep-alive, bạn sẽ điều tra giới hạn số stream, timeout và việc đóng kết nối ra sao?
Một proxy dịch vụ đang dùng io.Copy để chuyển body lớn nhưng không phát hiện client hủy, khiến dữ liệu tiếp tục chảy vào nơi nhận; bạn sẽ tổ chức context và đóng kết nối hai phía thế nào?
Một chương trình nhận dữ liệu TCP bằng một lần Read rồi giả định đó là một thông điệp hoàn chỉnh; bạn sẽ thiết kế framing và bộ đệm cho byte stream như thế nào?
Nếu một giao thức tự xây dùng length-prefix, bạn sẽ xác thực chiều dài, chống integer overflow và phân biệt EOF giữa thông điệp với kết thúc kết nối ra sao?
Một dịch vụ truyền thông tin quan trọng qua UDP nhưng mất gói khiến kết quả sai; bạn sẽ xác định khi nào cần TCP, khi nào bổ sung sequence/ack hoặc giao thức khác thế nào?
Một ứng dụng cần thu thập thông tin peer và bảo vệ Unix domain socket nội bộ, bạn sẽ thiết kế quyền trên đường dẫn socket và xác thực kết nối như thế nào?
Bạn sẽ mô tả vai trò của Protocol Buffers trong thiết kế hợp đồng gRPC và cách chọn số field để schema có thể tiến hóa tương thích ngược ra sao?
Một team đổi số định danh field trong .proto vì muốn sắp xếp lại thứ tự, khiến client cũ giải mã sai; bạn sẽ lập quy tắc thay đổi field number, reserved và field deletion thế nào?
Một dịch vụ gRPC thêm giá trị enum mới nhưng client cũ không xử lý được, bạn sẽ thiết kế default/unknown behavior và kiểm thử khả năng tương thích thế nào?
Khi quyết định dùng unary RPC, server streaming, client streaming hay bidirectional streaming, bạn sẽ dựa vào hình dạng dữ liệu và vòng đời kết nối thế nào?
Một gRPC handler thực hiện truy vấn SQL vượt deadline client, nhưng vẫn hoàn tất tác vụ sau khi client hủy; bạn sẽ truyền deadline và cancellation xuyên service boundary ra sao?
Trong gRPC, bạn sẽ ánh xạ lỗi nghiệp vụ sang status codes và chi tiết lỗi chuẩn như thế nào để client retry đúng mà không lộ dữ liệu nội bộ?
Một gRPC client tự động retry các request ghi không idempotent, tạo bản ghi trùng sau deadline; bạn sẽ quy định retry policy và khóa chống trùng nghiệp vụ thế nào?
Khi dùng unary và stream interceptors của grpc-go cho logging, auth và tracing, bạn sẽ quản lý thứ tự middleware và tránh đọc lộ metadata nhạy cảm ra sao?
Một hệ thống nội bộ dùng metadata để truyền token giữa các gRPC service, bạn sẽ thiết kế xác thực, truyền danh tính và nguyên tắc không tin mọi metadata từ client thế nào?
Một gRPC stream gửi dữ liệu liên tục nhưng client chậm, gây tăng bộ nhớ trong server; bạn sẽ xử lý backpressure và giới hạn hàng đợi gửi ra sao?
Một đội dùng gRPC health checking nhưng trạng thái SERVING không phản ánh database đã ngừng hoạt động; bạn sẽ phân biệt health, readiness và kiểm tra phụ thuộc thế nào?
Khi triển khai gRPC qua ingress và reverse proxy, bạn sẽ kiểm tra hỗ trợ HTTP/2, TLS, keepalive và giới hạn thông điệp như thế nào?
Một service cần expose cùng logic nghiệp vụ qua REST và gRPC, bạn sẽ tổ chức transport adapters để không nhân đôi validation và transaction ra sao?
Bạn sẽ quyết định công khai gRPC reflection ở môi trường nào, và kiểm soát khả năng khám phá schema đối với hệ thống nội bộ và public thế nào?
Một hệ thống phát hành nhiều phiên bản gRPC client và server cùng lúc, bạn sẽ thiết kế contract test và rolling deployment theo thứ tự nào để tránh ngắt tương thích?
Một dịch vụ Go dùng database/sql nhưng giả định sql.Open lập tức kiểm tra được database còn sống; bạn sẽ khởi tạo, PingContext và xử lý lỗi kết nối ra sao?
Khi quản lý sql.DB như connection pool dùng chung, bạn sẽ chọn MaxOpenConns, MaxIdleConns, ConnMaxLifetime và ConnMaxIdleTime dựa trên tải thực tế thế nào?
Một handler tạo sql.DB mới cho mỗi HTTP request dẫn đến cạn kết nối database; bạn sẽ thiết kế vòng đời pool, dependency injection và đóng pool lúc shutdown ra sao?
Nếu truy vấn trả nhiều hàng qua QueryContext, bạn sẽ dùng rows.Next, rows.Err và rows.Close thế nào để không rò connection khi decode thất bại?
Một thao tác QueryRowContext không có dữ liệu nhưng Scan trả lỗi, bạn sẽ phân biệt sql.ErrNoRows với lỗi truy vấn và chọn hành vi HTTP phù hợp ra sao?
Một bảng có nullable column được Scan vào kiểu Go không biểu diễn null, làm lệch dữ liệu; bạn sẽ lựa chọn sql.NullString, sql.NullTime, pointer hoặc type riêng thế nào?
Một nhóm ghép trực tiếp tham số từ URL vào SQL string, bạn sẽ thiết kế parameter binding và lưu ý sự khác biệt placeholder của các driver thế nào?
Một thao tác truy vấn phải chọn bảng theo tenant nhưng không thể bind tên bảng như giá trị SQL; bạn sẽ thiết kế danh sách định danh hợp lệ và ranh giới phân quyền thế nào?
Nếu cùng một truy vấn được dùng rất nhiều lần, bạn sẽ đánh giá prepared statement, vòng đời statement và ảnh hưởng khi dùng với connection pool ra sao?
Một endpoint cập nhật hai bảng có phụ thuộc nghiệp vụ nhưng đang thực hiện hai ExecContext độc lập; bạn sẽ xác định transaction boundary và quy tắc commit/rollback thế nào?
Trong database/sql, khi đã bắt đầu sql.Tx, vì sao các truy vấn thuộc giao dịch phải gọi trên Tx thay vì gọi trên sql.DB dùng chung, và bạn sẽ kiểm soát điều đó ra sao?
Một transaction cần trả kết quả lỗi từ cả truy vấn chính lẫn rollback, bạn sẽ tổ chức defer, bảo đảm rollback khi lỗi và tránh che mất lỗi gốc thế nào?
Khi hai request cùng đọc số dư và cập nhật dựa trên giá trị cũ, bạn sẽ phân tích lost update, isolation level và chiến lược optimistic/pessimistic locking ra sao?
Một lệnh chuyển tiền chạy trong transaction nhưng deadlock với transaction khác khi tải cao; bạn sẽ phát hiện deadlock, đặt thứ tự khóa và retry an toàn như thế nào?
Bạn sẽ xác định điểm khác nhau giữa READ COMMITTED, REPEATABLE READ và SERIALIZABLE theo hệ quản trị đích trước khi triển khai giao dịch ra sao?
Một hệ thống xử lý đơn hàng dùng optimistic concurrency qua cột version, nhưng UPDATE không kiểm tra số hàng bị thay đổi; bạn sẽ phát hiện conflict và phản hồi thế nào?
Một truy vấn SQL chạy nhanh ở máy dev nhưng chậm trên production với dữ liệu lớn; bạn sẽ dùng execution plan, chỉ số index và metrics của pool để chẩn đoán thế nào?
Một API tìm kiếm dùng LIKE hoặc truy vấn full-text nhưng không kiểm soát input và thứ tự sắp xếp, bạn sẽ thiết kế truy vấn an toàn và đo hiệu quả như thế nào?
Một lệnh SELECT qua nhiều bảng trả dữ liệu lặp vì join quan hệ một-nhiều, bạn sẽ điều chỉnh câu SQL, phân trang và mapping sang struct Go ra sao?
Khi xử lý hàng chục nghìn bản ghi cần insert, bạn sẽ cân nhắc batching, transaction size và khả năng giới hạn tham số của driver thế nào?
Một ứng dụng phải thay đổi schema bảng trong lúc nhiều phiên bản service cùng hoạt động; bạn sẽ thiết kế migration theo expand-and-contract và kiểm tra rollback ra sao?
Khi migration thêm index lên bảng rất lớn gây khóa ghi ngoài dự kiến, bạn sẽ nghiên cứu đặc tính DDL của hệ quản trị và phương pháp chạy an toàn thế nào?
Một dịch vụ lưu timestamp từ nhiều múi giờ khác nhau, bạn sẽ xác định quy tắc lưu UTC, type dữ liệu SQL, định dạng API và cách test chuyển đổi giờ ra sao?
Một báo cáo tài chính lưu tiền bằng float64 rồi cộng nhiều bản ghi, bạn sẽ xử lý đơn vị nhỏ nhất, decimal chính xác và biểu diễn khi serialize như thế nào?
Một dịch vụ có logic phân quyền tenant ở Go nhưng quên điều kiện lọc tenant_id trong query; bạn sẽ thiết kế biện pháp phòng vệ ở repository và database ra sao?
Một ứng dụng nhận file CSV từ đối tác chứa hàng triệu dòng và dùng os.ReadFile trước khi parse; bạn sẽ thiết kế pipeline streaming với io.Reader và csv.Reader như thế nào?
Khi một dòng CSV có số cột hoặc kiểu dữ liệu sai, bạn sẽ quyết định bỏ dòng, dừng cả batch hay đưa vào khu vực cách ly dựa trên yêu cầu nghiệp vụ nào?
Một bộ nhập dữ liệu cần hỗ trợ UTF-8 và những tệp có BOM/encoding khác, bạn sẽ phát hiện nguồn dữ liệu, chuẩn hóa và báo lỗi không làm hỏng byte gốc thế nào?
Một pipeline đọc JSON nhiều phần tử lớn, bạn sẽ dùng json.Decoder theo streaming thay vì unmarshal toàn bộ và kiểm soát số phần tử như thế nào?
Một API nhận ngày giờ không rõ múi giờ từ client, bạn sẽ đặt quy tắc RFC3339, parse time.Time và bảo toàn ý nghĩa thời điểm ra sao?
Một trình xử lý file lớn có các bước đọc, biến đổi và ghi, bạn sẽ phân chia goroutine và channel có bộ đệm để giữ backpressure thay vì tăng RAM không giới hạn thế nào?
Một nhóm chia nhỏ file để chạy song song nhưng thứ tự kết quả cần được giữ nguyên, bạn sẽ thiết kế sequence ID và bộ gom kết quả có giới hạn bộ nhớ ra sao?
Khi pipeline gặp lỗi giữa chừng, bạn sẽ truyền lỗi và cancellation tới mọi stage thế nào để không để lại goroutine chờ send/receive vô thời hạn?
Một tiến trình ETL cần có thể tiếp tục sau crash, bạn sẽ thiết kế checkpoint theo offset hay khóa dữ liệu và bảo đảm bản ghi không bị xử lý thiếu thế nào?
Một dịch vụ chuẩn hóa dữ liệu có thể nhận cùng bản ghi nhiều lần từ các nguồn, bạn sẽ xây khóa định danh và chiến lược upsert/idempotent transformation ra sao?
Khi dữ liệu đầu vào vừa có thông tin cần che giấu vừa phải log lỗi từng dòng, bạn sẽ thiết kế redaction, audit trail và chính sách giữ dữ liệu thế nào?
Một bộ xử lý import ghi dữ liệu vào SQL và upload file lên object storage, bạn sẽ xác định mô hình nhất quán và phương án bù trừ khi một bước thành công một bước thất bại ra sao?
Một API cần trả tệp CSV xuất ra từ truy vấn SQL lớn, bạn sẽ chọn streaming response, flush, giới hạn tài nguyên và cách xử lý client disconnect thế nào?
Một pipeline đọc dữ liệu từ API có giới hạn rate limit, bạn sẽ kết hợp pagination, retry-after, checkpoint và giới hạn concurrency thế nào?
Bạn sẽ phân biệt cơ chế đồng bộ qua HTTP request trực tiếp với xử lý nền bằng message queue theo yêu cầu độ trễ, độ tin cậy và tải hệ thống ra sao?
Một service gửi email bằng cách gọi broker ngay trong transaction SQL, nhưng DB rollback khiến email vẫn được gửi; bạn sẽ thiết kế transactional outbox và thứ tự publish ra sao?
Khi message broker giao cùng một event hai lần, bạn sẽ bảo đảm consumer xử lý idempotent bằng khóa nghiệp vụ hoặc inbox table như thế nào?
Một consumer xử lý message thành công rồi crash trước khi ACK, bạn sẽ giải thích delivery at-least-once và cách phục hồi không tạo side effect trùng ra sao?
Một worker ACK message trước khi ghi DB rồi process chết, khiến thông điệp mất mà không lưu kết quả; bạn sẽ quyết định thời điểm ACK và điểm cam kết nghiệp vụ thế nào?
Một hệ thống queue có poison message luôn làm worker lỗi, bạn sẽ thiết kế retry giới hạn, exponential backoff, dead-letter queue và quy trình xử lý thủ công ra sao?
Khi một topic partitioned yêu cầu giữ thứ tự cập nhật theo customer, bạn sẽ chọn partition key và chính sách concurrency của consumer như thế nào?
Một dịch vụ đọc Kafka nhưng consumer lag tăng dù số goroutine tăng, bạn sẽ đo giới hạn partition, tốc độ xử lý và backpressure ra sao?
Một nhà phát triển cố thực hiện exactly-once bằng cách chỉ bật tính năng giao dịch của broker, trong khi consumer vẫn ghi SQL độc lập; bạn sẽ phân tích ranh giới bảo đảm end-to-end như thế nào?
Một tác vụ bất đồng bộ nhận lệnh hủy trong lúc đang gọi API bên thứ ba, bạn sẽ định nghĩa trạng thái hủy, retry và kết quả có thể đã xảy ra ngoài hệ thống ra sao?
Khi cần xử lý tác vụ chậm nhiều phút, bạn sẽ chọn mô hình job ID, endpoint truy vấn trạng thái và chính sách lưu kết quả thay vì giữ HTTP request mở như thế nào?
Một worker xử lý hàng đợi với số lượng goroutine cố định nhưng khối lượng công việc biến động mạnh, bạn sẽ thiết kế autoscaling dựa trên lag, latency và giới hạn database thế nào?
Một quy trình nghiệp vụ gồm nhiều bước trên các service riêng cần bù trừ khi bước giữa lỗi, bạn sẽ xây saga và phân biệt compensation với rollback SQL như thế nào?
Một hệ thống nhận event có thể tới sai thứ tự theo thời gian mạng, bạn sẽ thiết kế version, sequence number hoặc conditional update để không ghi đè trạng thái mới bằng trạng thái cũ ra sao?
Khi một service vừa viết vào bảng nghiệp vụ vừa cập nhật trạng thái hàng đợi, bạn sẽ phân tích rủi ro dual write và so sánh outbox với CDC như thế nào?
Một consumer xử lý cùng message với thời gian chạy rất dài và bị broker phát lại trước khi hoàn tất, bạn sẽ quản lý lease/visibility timeout và heartbeat thế nào?
Khi xây nhiều goroutine gọi REST API rồi gom kết quả, bạn sẽ sử dụng context, errgroup hay channel để giới hạn đồng thời, truyền lỗi và ngắt các tác vụ còn lại như thế nào?
Một goroutine đang cố gửi kết quả vào channel không còn người nhận sau khi request bị hủy; bạn sẽ thiết kế select với context.Done để tránh rò goroutine như thế nào?
Một API dùng map chung làm cache giữa nhiều HTTP handlers nhưng ghi và đọc đồng thời gây race, bạn sẽ quyết định dùng mutex, sync.Map hay cấu trúc immutable theo tải ra sao?
Khi lựa chọn buffered channel cho pipeline, bạn sẽ định nghĩa sức chứa, chiến lược khi đầy và tiêu chí đo backpressure như thế nào?
Một worker pool đóng channel đầu vào khi còn nhiều producer đang gửi, gây panic; bạn sẽ quy định quyền đóng channel và thứ tự shutdown đúng ra sao?
Một dịch vụ dùng WaitGroup nhưng gọi Add sau khi đã bắt đầu Wait không có điều phối an toàn, bạn sẽ thiết kế vòng đời tác vụ và điểm kết thúc nhóm thế nào?
Một goroutine giữ mutex trong lúc gọi HTTP outbound kéo dài, làm các request khác chờ lâu; bạn sẽ giảm critical section và đánh giá race sau chỉnh sửa ra sao?
Khi dùng sync.Once để khởi tạo một client toàn cục, bạn sẽ truyền lỗi khởi tạo và tổ chức thử lại thế nào nếu lần đầu không thành công?
Một handler truy vấn dữ liệu gọi goroutine và quên hủy context khi timeout, bạn sẽ phát hiện rò goroutine bằng profile, metrics và test ra sao?
Khi một job cần giới hạn tổng số goroutine, file descriptor và database connection, bạn sẽ thiết kế semaphore/worker pool cùng admission control theo tài nguyên nào?
Bạn sẽ kiểm thử HTTP handler bằng httptest.ResponseRecorder và httptest.Server trong những trường hợp khác nhau như middleware, streaming, redirect và cookie thế nào?
Một API phụ thuộc repository SQL và một gRPC client, bạn sẽ xác định ranh giới interface để test logic nghiệp vụ bằng fake mà không mock mọi chi tiết triển khai ra sao?
Một test integration dùng database chung và dữ liệu của test trước làm hỏng test sau, bạn sẽ thiết kế fixture, transaction rollback, schema riêng và cleanup thế nào?
Bạn sẽ kiểm thử lỗi timeout, client cancellation và partial read/write của một service Go bằng mô phỏng network/fault injection như thế nào?
Một test chạy qua cờ -race phát hiện data race chỉ khi nhiều request đồng thời, bạn sẽ tổ chức tái hiện, sửa synchronization và tránh kiểm thử phụ thuộc sleep thế nào?
Khi fuzz decoder JSON, CSV hoặc protobuf từ dữ liệu không tin cậy, bạn sẽ xác định invariant, seed corpus và giới hạn memory/CPU cho fuzzing như thế nào?
Một service có nhiều endpoint nhưng code coverage cao vẫn bỏ qua lỗi quyền theo tenant, bạn sẽ lập test matrix theo vai trò và truy cập trực tiếp tài nguyên như thế nào?
Một nhóm benchmark truy vấn database với tập dữ liệu quá nhỏ và cache nóng, bạn sẽ xây thử nghiệm đại diện về quy mô dữ liệu, concurrency và p95/p99 latency ra sao?
Một hệ thống gRPC và REST được nâng phiên bản giao thức, bạn sẽ viết contract tests giữa client cũ và server mới cùng chiều ngược lại như thế nào?
Một API chỉ được test happy path, bạn sẽ bổ sung bảng tình huống validation, retry, timeout, duplicate request, deadlock và rollback trên các tầng nào?
Một service Go cần đo CPU và heap khi tải production tăng, bạn sẽ thu thập pprof, block/mutex profile và runtime metrics an toàn thế nào?
Một ứng dụng Go tăng bộ nhớ liên tục dù GC vẫn chạy, bạn sẽ phân biệt object giữ sống, goroutine leak, buffer pool và cache không giới hạn bằng công cụ nào?
Một dịch vụ có p99 latency xấu nhưng CPU thấp, bạn sẽ kết hợp tracing, HTTP connection metrics, DB pool stats và thời gian chờ broker để tìm nút thắt như thế nào?
Một dịch vụ triển khai nhiều instance nhưng metrics dùng request ID làm label khiến cardinality tăng vọt, bạn sẽ thiết kế bộ label hữu hạn và giữ truy vết chi tiết ở đâu?
Bạn sẽ thiết kế correlation ID và distributed tracing cho luồng HTTP nhận vào, truy vấn SQL, gRPC outbound và xử lý message async như thế nào?
Khi lựa chọn log structured cho service web Go, bạn sẽ quyết định các field chuẩn, mức log và quy tắc không ghi token hay thông tin cá nhân ra sao?
Một dịch vụ có endpoint health trả 200 dù không kết nối được database, bạn sẽ phân biệt liveness, readiness và kiểm tra dependency để không gây restart loop như thế nào?
Khi deploy Go HTTP server trong container và nhận SIGTERM, bạn sẽ phối hợp dừng nhận request, drain kết nối, chờ worker queue và đóng DB pool theo deadline ra sao?
Một tác vụ migration chạy cùng lúc ở nhiều replica khi deploy, bạn sẽ thiết kế khóa migration, tương thích schema qua rolling rollout và phương án rollback thế nào?
Một hệ thống cần phát hành phiên bản mới theo canary và rollback nhanh, bạn sẽ chọn chỉ số lỗi, độ trễ, business metrics và tiêu chí dừng rollout như thế nào?
Một dịch vụ dùng secret database và TLS key từ biến môi trường nhưng vô tình log cấu hình lúc startup, bạn sẽ tổ chức secret loading, rotation và kiểm soát quyền truy cập ra sao?
Một API Go triển khai sau reverse proxy bị sai URL redirect và client IP, bạn sẽ kiểm chứng forwarded headers, trust boundary và cấu hình TLS termination như thế nào?
Khi nhiều service Go cùng dùng một database, bạn sẽ dự toán tổng connection pool giữa replica để tránh vượt max_connections và tạo nghẽn như thế nào?
Một hệ thống bị tăng lỗi 429 và 503 khi lưu lượng đột biến, bạn sẽ thiết kế shedding, bounded queue, Retry-After và hành vi client retry để tránh retry storm như thế nào?
Một nhà phát triển sử dụng go test trên máy cá nhân thành công nhưng image production thiếu cấu hình DNS hoặc CA, bạn sẽ xây bước smoke test và ma trận môi trường trước khi phát hành thế nào?
Một API xử lý thông tin người dùng cần bảo vệ trước SSRF khi nhận URL callback tùy ý, bạn sẽ giới hạn host/IP, theo dõi redirect và xác thực địa chỉ đích ra sao?
Khi một phiên bản Go hoặc driver SQL được nâng cấp, bạn sẽ xác minh tương thích module, thay đổi giao thức, hiệu năng, concurrency và hành vi lỗi qua loại test nào?
Một nhóm muốn đặt SLO cho dịch vụ HTTP/gRPC có luồng xử lý nền, bạn sẽ định nghĩa error budget, chỉ số latency và thành công nghiệp vụ xuyên tầng như thế nào?
