Một dịch vụ Go mới triển khai phục vụ nhiều request REST nhưng độ trễ p99 tăng khi client giữ kết nối lâu; nhóm cần phân tích cấu hình http.Server, giới hạn thời gian và vòng đời kết nối.
Một API dùng net/http tạo HTTP client mới cho mỗi request ra đối tác; số kết nối TCP và độ trễ bắt tay tăng mạnh, cần xác định trách nhiệm quản lý transport và tái sử dụng kết nối.
Một gateway Go gọi ba dịch vụ downstream bằng một http.Client không có timeout; khi một dịch vụ treo, số goroutine đang chờ tăng liên tục và cần tìm điểm thiếu giới hạn thời gian.
Một API đọc toàn bộ request body vào bộ nhớ trước khi giải mã JSON; vài client gửi payload hàng trăm MB khiến RSS tăng đột ngột, cần phân tích giới hạn kích thước đầu vào.
Một HTTP handler đọc JSON trực tiếp từ request body nhưng bỏ qua lỗi decode và các trường không mong đợi; dữ liệu không hợp lệ vẫn tạo bản ghi, cần xác định hợp đồng kiểm tra đầu vào.
Một endpoint tải tệp lớn qua net/http trả dữ liệu theo từng phần nhưng chưa xử lý client hủy request; băng thông và CPU tiếp tục tiêu thụ sau khi kết nối đóng.
Một server Go đăng ký middleware đo thời gian nhưng số liệu không tính phần ghi streaming body; nhóm cần xác định phạm vi của ResponseWriter và thời điểm response hoàn tất.
Một middleware nén phản hồi giữ wrapper của ResponseWriter nhưng không bảo toàn các interface tùy chọn; endpoint WebSocket và streaming đột nhiên lỗi, cần phân tích tính tương thích.
Một API có nhiều middleware đăng ký theo thứ tự khác nhau giữa staging và production; endpoint quản trị đôi khi được xử lý trước bước xác thực, cần rà chuỗi thực thi.
Một HTTP handler ghi header trạng thái sau khi đã gửi body; client luôn nhận status mặc định và hệ thống log không khớp, cần truy tìm thứ tự ghi response.
Một service Go gửi dữ liệu theo chunk nhưng proxy đảo chiều giữ bộ đệm đến khi hoàn tất; người dùng không thấy tiến độ thực, cần phân biệt buffering tại server và gateway.
Một ứng dụng đọc X-Forwarded-For để tính rate limit mà không giới hạn proxy tin cậy; client ngoài có thể đổi IP tùy ý, cần xác định ranh giới trust của forwarded headers.
Một HTTP endpoint cho phép redirect tới URL từ query string; nhóm bảo mật phát hiện điều hướng sang domain lạ, cần phân tích chính sách redirect và kiểm tra nguồn đích.
Một API tải nội dung từ URL do khách cung cấp để tạo preview; kẻ tấn công yêu cầu truy cập địa chỉ nội bộ của cụm, cần đánh giá đường đi mạng và nguy cơ SSRF.
Một server cho phép TLS nhưng cấu hình chứng chỉ hết hạn khác nhau giữa các replica; một phần request HTTPS thất bại, cần xác định quy trình giám sát và thay chứng chỉ.
Một dịch vụ Go gọi HTTPS đối tác, khi đổi môi trường thì chứng chỉ không khớp hostname; nhóm cần phân biệt xác minh CA, tên máy và cấu hình trust store.
Một server xử lý HTTP/2 có số stream đồng thời cao, nhưng một nhóm client làm cạn CPU bằng các request chậm; cần xác định chính sách giới hạn công việc và tài nguyên.
Một dịch vụ giữ request.Context để xử lý email sau khi đã trả response; tác vụ nền bị hủy bất ngờ, cần làm rõ sự khác nhau giữa vòng đời HTTP request và job độc lập.
Một worker Go gọi database qua context.Background dù request đã timeout; truy vấn tiếp tục giữ kết nối, cần truy vết chuỗi deadline và các tầng làm mất cancellation.
Một hệ thống cung cấp streaming API trên kết nối lâu dài; người dùng ngắt mạng nhưng writer không dừng và goroutine tăng qua nhiều giờ, cần xác định tín hiệu thoát và dọn tài nguyên.
Một service Go sử dụng cookie phiên nhưng không thống nhất Secure, SameSite và HttpOnly giữa môi trường; nhóm cần đánh giá tác động bảo mật với các luồng đăng nhập.
Một API phục vụ SPA dùng CORS wildcard cùng credential cookie; trình duyệt từ chối một số request, cần xác định hợp đồng origin, credentials và quyền truy cập thực tế.
Một endpoint đổi mật khẩu được gọi bằng cookie xác thực; báo cáo cho thấy một trang bên ngoài có thể kích hoạt thao tác, cần đánh giá các biện pháp phòng CSRF.
Một API cho phép đăng nhập bằng token hợp lệ nhưng không kiểm tra quyền sở hữu bản ghi theo ID; người dùng xem được dữ liệu tenant khác, cần tách xác thực với phân quyền.
Một bộ lọc dữ liệu dùng giá trị tenantId do client gửi để xác định phạm vi truy vấn; sau khi thay đổi giao diện, khách có thể sửa tham số và đọc bản ghi của doanh nghiệp khác.
Một endpoint tạo đơn trả 500 sau khi database đã commit thành công; client retry và tạo đơn trùng, cần thiết kế hợp đồng idempotency cho thao tác không an toàn khi lặp.
Một API PUT cập nhật toàn bộ tài nguyên nhưng client chỉ gửi vài trường; dữ liệu còn lại bị xóa ngoài ý muốn, cần làm rõ sự khác nhau giữa cập nhật toàn phần và một phần.
Một endpoint PATCH chấp nhận thay đổi trạng thái đơn bất kể trạng thái hiện tại; dữ liệu chuyển từ đã hoàn tất về chờ xử lý, cần xác định quy tắc chuyển trạng thái nghiệp vụ.
Một REST API dùng cùng status 200 cho lỗi validation, thiếu quyền và thành công; các client xử lý retry sai, cần thống nhất hợp đồng mã trạng thái và cấu trúc lỗi.
Một API công khai sử dụng pagination theo offset trên bảng thường xuyên chèn dòng mới; khi client đọc nhiều trang, bản ghi bị lặp hoặc bỏ sót, cần đánh giá tính ổn định của thứ tự.
Một endpoint danh sách có tham số limit không bị chặn; một client yêu cầu hàng triệu hàng và khiến service hết bộ nhớ, cần xác định chính sách giới hạn trang.
Một API trả dữ liệu cá nhân và dùng cache CDN chung cho mọi tài khoản; sau khi thay token, khách thấy hồ sơ người trước, cần phân tích khóa cache và header phản hồi.
Một tài nguyên được hai nhân viên chỉnh sửa đồng thời; thay đổi của người đến sau ghi đè người trước mà không báo, cần đánh giá optimistic concurrency bằng version hoặc ETag.
Một API bắt đầu trả timestamp theo timezone máy chủ sau khi đổi vùng triển khai; mobile hiển thị lịch sai ngày, cần thống nhất biểu diễn thời điểm và múi giờ ở biên.
Một phiên bản API mới đổi tên trường JSON bắt buộc; các ứng dụng cũ vẫn gửi tên trường cũ và nhận lỗi, cần phân tích quy tắc versioning và thời gian tương thích.
Một hệ thống REST chấp nhận mọi trường trong JSON và gán trực tiếp vào model database; client có thể sửa trường role nội bộ, cần đánh giá allowlist dữ liệu nhập.
Một service Go có hai định dạng lỗi khác nhau giữa middleware và handler; client không xác định được requestId khi gặp lỗi, cần xác định điểm chuẩn hóa response và metadata.
Một API cho phép lọc kết quả qua tham số sortField tùy ý; người dùng chọn cột nhạy cảm hoặc trường không có index làm truy vấn chậm, cần đánh giá whitelist và chi phí.
Một ứng dụng định tuyến REST bằng ServeMux mới nhưng wildcard và method routing hoạt động khác trên bản Go cũ; cần kiểm tra phiên bản runtime thực tế và test tương thích.
Một HTTP server dùng graceful shutdown nhưng client vẫn nhận 502 khi deploy; hệ thống dừng trước khi kết nối đang xử lý hoàn tất, cần đối chiếu readiness, drain và deadline shutdown.
Một service triển khai nhiều replica lưu session trong map cục bộ; sau khi load balancer chuyển replica, người dùng mất trạng thái đăng nhập, cần xác định mô hình state ở tầng web.
Một API phục vụ upload trực tiếp lên object storage thông qua server Go; file lớn giữ kết nối và bộ nhớ quá lâu, cần đánh giá streaming, checksum và giới hạn request.
Một client HTTP đọc response body nhưng không đóng ở một nhánh trả lỗi; sau vài giờ không còn kết nối rảnh, cần điều tra vòng đời response và connection reuse.
Một service Go dùng gRPC unary gọi dịch vụ kho, nhưng caller không đặt deadline; khi service kho nghẽn, request REST phía ngoài chờ quá lâu và số RPC chờ tăng.
Một gRPC server nhận metadata xác thực từ gateway nhưng các handler đọc khác nhau; một số RPC bị bỏ qua kiểm tra quyền, cần đánh giá interceptor chung và hợp đồng identity.
Một hệ thống gRPC streaming truyền nhiều bản ghi liên tục nhưng phía nhận xử lý chậm; bộ nhớ phía phát tăng và latency tăng, cần phân tích flow control và backpressure.
Một client gRPC mở server-streaming RPC để theo dõi trạng thái giao hàng, nhưng không đóng stream sau khi hủy màn hình; số stream và socket tăng theo thời gian.
Một gRPC service trả mã lỗi Internal cho cả dữ liệu sai và thiếu quyền; gateway chuyển thành HTTP 500 khiến mobile retry sai, cần xác định ánh xạ status giữa hai giao thức.
Một nhóm nâng protobuf schema bằng cách tái sử dụng field number cũ cho ý nghĩa mới; các client trước đó đọc sai dữ liệu, cần xác định quy tắc tương thích của wire format.
Một protobuf message có trường numeric mặc định bằng zero nhưng nghiệp vụ cần phân biệt không gửi với gửi số không; cần đánh giá presence và hợp đồng dữ liệu.
Một RPC đổi tên package và method gRPC sau khi triển khai mà không duy trì endpoint cũ; client phiên bản trước không tìm thấy service, cần xây dựng chiến lược rollout.
Một gRPC service gửi thông điệp rất lớn vì chứa toàn bộ dữ liệu báo cáo; một số client gặp resource exhausted, cần cân nhắc giới hạn kích thước, chia khối và truyền stream.
Một hệ thống đặt retry tự động cho gRPC khi UNAVAILABLE; server có thể đã ghi đơn trước khi kết nối mất, cần phân biệt RPC đọc với RPC có tác dụng phụ.
Một gRPC client xác minh TLS thành công nhưng gọi nhầm service giữa các môi trường; cần xem xét tên máy, thông tin danh tính peer và cơ chế định tuyến service.
Một microservice gRPC có nhiều endpoint, mỗi endpoint mở kết nối mới đến cùng upstream; file descriptor và thời gian bắt tay tăng, cần đánh giá vòng đời ClientConn và cân bằng tải.
Một handler gRPC phải truyền correlation ID đến dịch vụ thanh toán, nhưng trace bị đứt qua RPC; cần kiểm tra cách truyền context metadata và quy tắc tin cậy dữ liệu.
Một server hỗ trợ bidirectional streaming để trao đổi cập nhật; goroutine gửi tiếp tục chạy khi goroutine nhận trả lỗi, cần thiết kế đồng bộ hủy và xử lý trạng thái kết thúc.
Một nhóm kiểm thử gRPC bằng cách gọi hàm handler trực tiếp, không phát hiện interceptor và codec xử lý sai; cần xác định khoảng trống giữa unit test và test qua transport.
Một hệ thống có gRPC health service báo SERVING dù database không dùng được; proxy vẫn chuyển request, cần thống nhất tín hiệu khả dụng với dependency quan trọng.
Một API dùng HTTP gateway trước gRPC nhưng phản hồi lỗi chứa nội dung nhạy cảm từ backend; cần xác định ranh giới dữ liệu lỗi có thể đưa ra client công khai.
Một dịch vụ truy vấn PostgreSQL qua database/sql, số kết nối mở tăng đến giới hạn máy chủ khi traffic tăng; cần xác định pool configuration và biểu đồ chờ lấy connection.
Một handler dùng sql.DB nhưng khởi tạo đối tượng DB mới cho mỗi request; kết nối không được tái sử dụng, cần phân biệt handle pool dài hạn với kết nối vật lý.
Một truy vấn trả hàng nghìn dòng bằng QueryContext nhưng quên đóng Rows khi có lỗi giải mã; các request sau bị chặn đợi connection, cần truy tìm vòng đời Rows.
Một đoạn duyệt Rows thành công nhưng bỏ qua lỗi sau vòng lặp; một số báo cáo thiếu bản ghi mà không có thông báo, cần xác định điểm kiểm tra lỗi duyệt dữ liệu.
Một API dùng QueryRowContext để lấy người dùng, nhưng không phân biệt sql.ErrNoRows với lỗi kết nối; client nhận lỗi 500 khi người dùng không tồn tại.
Một bảng có cột ngày hoàn thành có thể NULL; code Scan vào kiểu không phù hợp khiến lỗi chỉ xuất hiện với đơn chưa hoàn thành, cần lựa chọn hợp đồng giá trị nullable.
Một ứng dụng đọc số tiền DECIMAL từ SQL vào float64 và đối soát bị lệch vài đồng; cần đánh giá biểu diễn tiền tệ và tính chính xác của phép tính.
Một endpoint xây câu SQL bằng nối chuỗi từ filter do người dùng gửi; security test chứng minh có thể thay đổi điều kiện WHERE, cần xác định chỗ thiếu parameterization.
Một báo cáo dùng SELECT toàn bộ cột trên bảng lớn trong khi chỉ cần ID và tổng tiền; tải mạng, thời gian Scan và bộ nhớ tăng, cần phân tích lượng dữ liệu thực lấy.
Một service gọi ExecContext để update bản ghi và trả thành công bất kể số dòng bị ảnh hưởng; cập nhật object đã xóa bị ghi nhận thành công, cần kiểm tra ranh giới kết quả.
Một API cần chuyển tiền giữa hai tài khoản nhưng thực hiện hai câu UPDATE ngoài giao dịch; khi câu thứ hai lỗi, tổng số dư không còn nhất quán.
Một dịch vụ tạo đơn hàng và giảm tồn trong một giao dịch SQL; khi giảm tồn thất bại, bản ghi đơn vẫn xuất hiện, cần xác định mọi thao tác đã ở cùng một Tx hay chưa.
Một hàm bắt đầu Tx rồi trả lỗi ở nhiều nhánh khác nhau; số connection bị giữ tăng sau một tuần, cần kiểm tra cam kết Rollback và trạng thái giao dịch ở mọi nhánh.
Một giao dịch commit trả về lỗi do mạng mất kết nối nhưng client không biết commit đã thành công hay chưa; retry tạo bản ghi trùng, cần xác định trạng thái không chắc chắn.
Hai giao dịch cùng khóa hàng sản phẩm và đơn hàng theo thứ tự ngược nhau; database phát hiện deadlock, cần phân tích lock order và chính sách retry có giới hạn.
Một hệ thống đặt isolation level quá yếu cho quy trình kiểm tra tồn rồi đặt hàng; hai giao dịch cùng thấy còn một sản phẩm và đều chốt đơn, cần đánh giá anomaly.
Một API giữ transaction mở trong khi gọi HTTP bên thứ ba; pool connection bị nghẽn vào giờ cao điểm, cần phân tích phạm vi transaction và tác dụng của I/O chậm.
Một nhóm bật retry cho mọi lỗi SQL và thấy lỗi ràng buộc UNIQUE bị thử lại liên tục; cần phân loại lỗi tạm thời với lỗi nghiệp vụ không thể tự phục hồi.
Một dịch vụ Go dùng database/sql với pool MaxOpenConns nhỏ; request queue tăng khi query chậm, cần quan sát WaitCount, WaitDuration và thời gian thực thi query.
Một endpoint có truy vấn nhanh trên staging nhưng chậm ở production dù cùng mã; dữ liệu thực lớn hơn hàng trăm lần, cần kiểm tra index, query plan và thống kê.
Một dashboard lọc theo tenantId và createdAt nhưng query chỉ có index trên createdAt; tỷ lệ bản ghi phải quét rất cao, cần phân tích truy vấn điển hình và chiến lược index.
Một hệ thống lấy page 10000 bằng OFFSET khiến độ trễ tăng theo số trang; cần đánh giá chi phí bỏ qua bản ghi và nhu cầu chuyển sang phân trang dựa trên cursor.
Một API cập nhật nhiều bản ghi bằng vòng lặp mỗi bản ghi một câu SQL; số round-trip tăng theo kích thước batch, cần phân tích batching và giới hạn giao dịch.
Một dịch vụ sử dụng prepared statements dài hạn nhưng schema đổi trong rollout; một phần query lỗi sau migration, cần xác định tác động của đổi schema lên phiên làm việc và statement.
Một hệ thống hỗ trợ nhiều tenant nhưng một số truy vấn SQL thiếu điều kiện tenant_id; báo cáo trả dữ liệu lẫn tenant, cần định nghĩa ranh giới quyền và test đối chiếu.
Một API xử lý đơn theo transaction nhưng gửi email trước khi commit; khi transaction rollback, khách vẫn nhận xác nhận đặt hàng, cần phân tích thứ tự hiệu ứng ngoài database.
Một hệ thống phát event qua message broker ngay sau khi commit SQL; process crash trong khoảng giữa hai bước làm event bị mất, cần xác định lỗ hổng nhất quán giữa DB và queue.
Một dịch vụ dùng transactional outbox ghi đơn và bản ghi sự kiện cùng transaction; publisher đôi lúc gửi lại cùng event sau crash, cần đánh giá tiêu chí hoàn thành và duplicate delivery.
Một consumer Go ghi dữ liệu vào SQL rồi ACK message; nếu crash sau commit trước ACK, broker phát lại message và tạo bản ghi trùng, cần xác định idempotency ở phía nhận.
Một consumer xử lý payment event đến sai thứ tự; event Refunded đến trước Captured làm trạng thái thanh toán không hợp lệ, cần làm rõ quy tắc phiên bản và thứ tự.
Một hệ thống Kafka chia partition theo khóa ngẫu nhiên; các sự kiện cùng order đi vào nhiều partition và bị xử lý sai thứ tự, cần xem xét khóa phân vùng theo nghiệp vụ.
Một queue nhận việc nhanh hơn consumer xử lý; Redis hoặc broker đầy dần dù CPU consumer đã tối đa, cần xác định chính sách backpressure và cách giới hạn backlog.
Một worker tạo goroutine riêng cho mỗi message mà không giới hạn đồng thời; database bị từ chối kết nối khi tải tăng, cần đánh giá worker pool và hạn mức tài nguyên downstream.
Một job gửi email timeout sau khi bên ngoài đã chấp nhận email; retry tự động làm người dùng nhận thư hai lần, cần phân tích bằng chứng kết quả và khóa chống lặp.
Một consumer nhận dữ liệu lỗi định dạng và retry không giới hạn; một message hỏng chặn các message kế tiếp, cần phân loại lỗi vĩnh viễn và đường đi dead-letter.
Một hệ thống RabbitMQ dùng manual ack nhưng ACK ngay khi nhận message trước khi ghi DB; worker crash làm việc biến mất, cần đánh giá thời điểm xác nhận.
Một queue có chế độ tự động ACK nhưng consumer xử lý batch kéo dài; khi process bị kill, nhiều thông điệp chưa hoàn tất bị mất, cần làm rõ ngữ nghĩa phân phối.
Một service phát event có payload JSON thay đổi trường bắt buộc; consumer phiên bản cũ bị lỗi decode sau rollout, cần đánh giá schema evolution và khả năng tương thích ngược.
Một ứng dụng dùng message ID làm khóa idempotency nhưng broker tạo ID mới mỗi lần retry; cùng nghiệp vụ bị xử lý hai lần, cần thiết kế danh tính ổn định của thao tác.
Một chiến dịch marketing gửi hàng triệu message qua một queue chung; job quan trọng của tenant nhỏ chờ hàng giờ, cần đánh giá chính sách công bằng và quota theo tenant.
Một hệ thống dùng cron chạy dọn dữ liệu mỗi đêm; triển khai nhiều replica Go khiến cùng batch bị xóa hoặc export hai lần, cần phân biệt lịch cục bộ với quyền chạy phân tán.
Một worker xử lý file lớn được yêu cầu hủy qua context nhưng vẫn tiếp tục ghi object storage; cần xác định các checkpoint và trạng thái dọn dữ liệu từng phần.
Một nhà cung cấp API gặp sự cố ngắn; hàng nghìn consumer retry cùng thời điểm làm upstream quá tải thêm, cần phân tích exponential backoff, jitter và retry storm.
Một API trả đã nhận job thành công ngay khi broker mất kết nối mà không xác nhận publish; người dùng không thấy job chạy, cần xác định hợp đồng nhận việc và trạng thái lưu bền vững.
Một service xử lý event theo mô hình at-least-once nhưng thiết kế giả định exactly-once; lỗi trùng bản ghi hiếm gặp xuất hiện sau broker failover, cần rà các điểm có hiệu ứng phụ.
Một hệ thống dùng batch ACK cho mười message nhưng message thứ bảy thất bại; các message đã hoàn tất bị nhận lại, cần xác định phạm vi xác nhận và checkpoint.
Một queue có consumer tốc độ chậm và producer gửi payload vài MB; memory broker tăng nhanh, cần đánh giá kích thước message, lưu object ngoài broker và giới hạn nhận dữ liệu.
Một pipeline dữ liệu Go decode một JSON array cực lớn thành slice đầy đủ; pod bị OOM mặc dù chỉ cần xử lý từng record, cần xem xét stream decoding và giới hạn bộ nhớ.
Một worker xử lý NDJSON từ mạng nhưng record đôi lúc bị cắt giữa chừng; decoder báo lỗi khó truy vết, cần định nghĩa vị trí lỗi và cách khôi phục theo ranh giới record.
Một API xử lý CSV có dấu phẩy trong chuỗi được trích dẫn và dòng có BOM; parser tự tách theo dấu phẩy làm lệch cột, cần đánh giá cách diễn giải định dạng đầu vào.
Một pipeline nhận CSV với hàng triệu hàng và một vài dòng lỗi; việc dừng toàn bộ import làm mất tiến độ, cần xác định chính sách ghi nhận lỗi và checkpoint theo batch.
Một ứng dụng lưu timestamp không kèm timezone trong JSON và SQL; khi chạy ở hai vùng địa lý, báo cáo lệch ngày, cần thống nhất quy tắc thời gian ở các lớp.
Một service decode dữ liệu số nguyên lớn từ JSON qua interface{} rồi chuyển float64; ID lớn bị thay đổi chữ số, cần đánh giá biểu diễn số và hợp đồng parse.
Một hệ thống dùng map để tổng hợp số liệu từ dữ liệu streaming; số key duy nhất tăng ngoài dự kiến và chiếm RAM, cần kiểm soát cardinality và vòng đời cửa sổ dữ liệu.
Một API nhập dữ liệu cho phép client gửi batch hàng chục nghìn record; transaction SQL chạy rất lâu và khóa nhiều hàng, cần xác định kích thước batch và tính nhất quán.
Một worker thực hiện pipeline đọc, biến đổi và ghi dữ liệu nhưng không liên kết context giữa các stage; một stage lỗi làm các goroutine còn lại treo khi chờ channel.
Một hệ thống đồng bộ dữ liệu từ đối tác không có thứ tự bảo đảm; record cũ ghi đè record mới trong database, cần đánh giá version, updatedAt và tính nhất quán nguồn.
Một API Go dùng httptest.ResponseRecorder cho unit test; test pass nhưng lỗi xuất hiện khi client gửi header và body qua TCP thật, cần phân biệt unit test với thử nghiệm HTTP end-to-end.
Một nhóm test handler bằng cách gọi trực tiếp hàm nghiệp vụ; middleware xác thực, recovery và route binding không được thực thi, cần xác định độ bao phủ của bài test.
Một bộ test tích hợp SQL sử dụng database chung cho các case chạy song song; dữ liệu seed từ case này ảnh hưởng case khác, cần thiết kế cách ly và cleanup.
Một API chuyển tiền được kiểm thử đường thành công nhưng không có test lỗi sau UPDATE đầu tiên; một lỗi mạng ở bước thứ hai làm sai số dư, cần xây dựng thử nghiệm rollback.
Một consumer queue được test bằng cách gọi handler trực tiếp; test bỏ sót lỗi re-delivery, ACK và kết nối broker, cần xác định kịch bản tích hợp trên transport thật.
Một gRPC handler được unit test bằng struct request nhưng không kiểm tra protobuf serialization; lỗi schema chỉ xuất hiện khi hai phiên bản giao tiếp, cần thiết kế compatibility test.
Một HTTP client trong test phụ thuộc API production và thường thất bại vào giờ cao điểm; cần cô lập hợp đồng upstream và phân biệt mock với integration test.
Một API parse JSON chưa được fuzz test; chuỗi lồng sâu hoặc payload hiếm khiến panic, cần lựa chọn bất biến và cách tái hiện input gây lỗi.
Một service Go có race condition trong cache map khi nhiều request đồng thời; test tuần tự không phát hiện, cần thiết kế tải kiểm thử và sử dụng race detector.
Một endpoint tải tệp lớn được test bằng dữ liệu vài KB, production với dữ liệu vài GB bị hết RAM; cần bổ sung kiểm thử theo giới hạn tài nguyên thực tế.
Một gRPC client retry tại nhiều lớp khác nhau khiến số lời gọi thực gấp bội; test failure injection mới bộc lộ, cần xác định vị trí retry và ngân sách cuối cùng.
Một API chạy trên Kubernetes báo liveness thành công dù SQL đã mất kết nối; traffic vẫn tới pod lỗi, cần phân biệt kiểm tra sống và readiness của phụ thuộc.
Một worker queue báo sẵn sàng khi process đã khởi động nhưng broker chưa kết nối; API nhận việc rồi mất thông điệp, cần xác định điều kiện readiness cho đường ghi bền vững.
Một server Go nhận SIGTERM khi còn request streaming và transaction đang chạy; pod thoát trước khi hoàn tất, cần phân tích thứ tự drain và timeout của graceful shutdown.
Một dịch vụ giữ connection pool SQL cũ sau khi database chuyển primary; request tiếp tục nhận lỗi dù DNS đã cập nhật, cần đánh giá cách phát hiện kết nối không còn hợp lệ.
Một hệ thống ghi log đầy đủ access token và payload gRPC để debug; sau incident thông tin nhạy cảm xuất hiện trong hệ thống quan sát, cần xác định chính sách redaction.
Một gateway dùng user ID làm label metric Prometheus; số lượng time series tăng theo số tài khoản, cần xác định cardinality và mục tiêu quan sát phù hợp.
Một API có p99 tăng cao nhưng CPU còn thấp, dashboard chỉ ghi request count; cần bổ sung metric cho latency downstream, SQL pool wait và queue backlog để định vị nghẽn.
Một request REST đi qua gRPC, SQL và broker nhưng trace ID không được truyền tới worker; điều tra giao dịch lỗi phải ghép log thủ công, cần xác định nơi mất trace context.
Một dịch vụ có rate limit cục bộ trên từng replica; sau scale out tổng số request vượt giới hạn cam kết, cần đánh giá phạm vi điều phối bộ đếm.
Một bản phát hành đổi cấu trúc bảng SQL nhưng pod cũ vẫn đang phục vụ; trong thời gian rollout query cũ lỗi, cần thiết kế migration tương thích giữa phiên bản.
Một schema protobuf mới được triển khai trước ở server nhưng client cũ vẫn chạy; thông điệp không còn đủ thông tin nghiệp vụ, cần đánh giá chiến lược rollout đa phiên bản.
Một service Go có nhiều tham số cấu hình qua environment; bản staging và production dùng timeout khác nhau khiến hành vi retry khác, cần xác định kiểm chứng cấu hình lúc khởi động.
Một API có thể tạo đơn thành công nhưng bên ngoài nhận 504 do gateway timeout ngắn hơn deadline ở handler; cần đối chiếu deadline xuyên các lớp và tình huống kết quả không rõ.
Một hệ thống REST dùng HTTP status 429 khi quá tải nhưng client retry ngay không giới hạn; tải tăng sau mỗi đợt lỗi, cần xác định hợp đồng Retry-After và backoff.
Một đội tăng số connection SQL để cải thiện throughput; database chạm giới hạn connection và p99 toàn hệ thống xấu hơn, cần phân biệt điểm nghẽn pool với điểm nghẽn cơ sở dữ liệu.
Một service xuất dữ liệu hàng triệu record qua HTTP nhưng query giữ transaction đọc quá lâu; quá trình dọn dữ liệu trong DB bị chậm, cần xem xét chiến lược đọc theo lô và snapshot.
Một doanh nghiệp vận hành đồng thời REST và gRPC cho cùng hành động tạo đơn; hai giao thức có validation và phân quyền khác nhau, cần xác định nơi đặt quy tắc nghiệp vụ chung.
Một hệ thống dùng PostgreSQL transaction và broker publish để quản lý tồn kho; khi broker ngắt giữa commit, dashboard không cập nhật dù dữ liệu gốc đúng, cần xác định cách đối soát.
Một worker lưu checkpoint import sau khi ghi hàng trăm row nhưng trước khi transaction commit; khi crash và chạy lại, dữ liệu bị bỏ sót, cần kiểm tra thứ tự lưu checkpoint và commit.
Một service Go dùng TLS mutual authentication cho gRPC nội bộ; sau khi xoay chứng chỉ, một replica không thể gọi upstream, cần kiểm tra identity và chu kỳ triển khai chứng chỉ.
Một hệ thống triển khai canary API mới, lỗi SQL deadlock tăng dù throughput tương đương; cần thiết kế chỉ số theo phiên bản và điều kiện rollback có thể kiểm chứng.
Một team tối ưu parser JSON làm benchmark nhanh hơn nhưng API production vẫn chậm do I/O và pool SQL; cần đánh giá mức đóng góp end-to-end trước khi kết luận hiệu quả.
Một ứng dụng gom metric hàng đợi, HTTP và database từ các replica nhưng không liên kết với deployment version; sau regression nhóm khó xác định bản phát hành gây lỗi, cần thiết kế nhãn phiên bản.
Một dịch vụ cần xử lý thao tác xóa dữ liệu theo yêu cầu người dùng nhưng event cũ trong queue có thể tạo lại bản ghi; cần xác định vòng đời xóa và cách xử lý sự kiện trễ.
Một nền tảng nhận webhook thanh toán theo HTTP rồi đẩy vào queue; nếu trả 200 trước khi enqueue bền vững, mất broker sẽ làm mất event, cần đánh giá thời điểm xác nhận với đối tác.
Một API thanh toán bị gửi lặp do khách nhấn nút nhiều lần và mobile retry sau timeout; dữ liệu giao dịch và hàng đợi bị nhân đôi, cần xác định khóa idempotency xuyên các lớp.
Một hệ thống phục vụ báo cáo SQL qua REST và gRPC streaming; khi dữ liệu tăng gấp mười, số connection và bộ nhớ tăng bất thường, cần kiểm chứng giới hạn tài nguyên từng giao thức.
Một service Go đang chạy production dùng OpenTelemetry trace đầy đủ cho mọi request; chi phí và dung lượng lưu trữ tăng, cần xác định sampling và bảo mật dữ liệu theo mục tiêu điều tra.
Một đội dự kiến nâng Go và driver SQL cùng lúc trong một lần deploy; test cũ pass nhưng hành vi pooling thay đổi, cần xây dựng baseline và thử nghiệm có thể xác định nguồn regression.
