Handler Go muốn gửi status 201 và JSON, cần đặt header theo thứ tự nào?
A. Đặt header trước WriteHeader, sau đó ghi body.
B. Ghi body trước rồi dùng WriteHeader đổi thành 201.
C. Flush body trước rồi thêm Content-Type sau.
D. Chỉ gọi Write, status sẽ tự động là 201.
Đáp án đúng: A

Handler gọi w.Write trước rồi mới WriteHeader(404), client thường nhận mã nào?
A. 404 vì WriteHeader sau sẽ sửa được status.
B. 500 vì response writer phát hiện sai thứ tự.
C. 204 vì WriteHeader chưa chạy trước Write.
D. 200 vì lần Write đầu đã ngầm gửi status.
Đáp án đúng: D

Một route tạo đơn hàng thành công và client cần URL mới, phản hồi nào phù hợp?
A. 200 với Location trỏ đến toàn bộ collection.
B. 202 với body không ghi mã tài nguyên mới.
C. 204 với JSON mô tả record vừa được tạo.
D. 201 với Location trỏ đến đơn hàng mới.
Đáp án đúng: D

Một API xóa resource thành công mà không có response body; mã nào hợp lý?
A. 204 No Content khi không trả nội dung.
B. 201 Created khi không có resource mới.
C. 304 Not Modified sau mỗi lệnh xóa.
D. 401 Unauthorized sau khi xóa thành công.
Đáp án đúng: A

JSON decoder cần từ chối field lạ không có trong DTO; sử dụng gì?
A. SetEscapeHTML trên json.Encoder cho body.
B. DisallowUnknownFields trên json.Decoder.
C. ParseMultipartForm trên request trước Decode.
D. SetIndent trên json.Encoder trước Decode.
Đáp án đúng: B

Một JSON request có hai object liên tiếp, handler chỉ đọc object đầu; phát hiện cách nào?
A. Chỉ kiểm tra Content-Type có application/json.
B. Marshal lại object đầu rồi so độ dài chuỗi.
C. Decode thêm lần nữa, mong nhận io.EOF.
D. Chỉ gọi Decode một lần và bỏ phần dư.
Đáp án đúng: C

Muốn giới hạn body trong lúc đọc dù client không cung cấp Content-Length; dùng gì?
A. http.MaxBytesReader để giới hạn số byte.
B. Chỉ kiểm tra r.ContentLength trước lúc đọc.
C. Dùng io.ReadAll rồi mới so với cấu hình.
D. Chỉ đặt MaxHeaderBytes trên HTTP server.
Đáp án đúng: A

Client gửi payload có field isAdmin ngoài DTO cập nhật hồ sơ; biện pháp nào?
A. Decode toàn bộ trực tiếp vào entity database.
B. Thay POST bằng PUT để bỏ quyền thay đổi.
C. Chỉ kiểm tra Content-Type của response.
D. Dùng DTO chỉ chứa các trường được phép sửa.
Đáp án đúng: D

Lúc nào API nên trả HTTP 403 thay cho 401?
A. Thiếu thông tin xác thực trong request.
B. Token chưa từng được gửi kèm header.
C. Đã xác thực nhưng bị từ chối quyền.
D. JSON body bị lỗi cú pháp khi decode.
Đáp án đúng: C

Middleware cần đưa user ID đáng tin vào context của handler sau; làm gì?
A. Sửa biến global currentUser trước khi gọi next.
B. Dùng r.WithContext để chuyển request mới.
C. Đưa user ID vào header của response writer.
D. Tạo context.Background riêng cho mỗi bước.
Đáp án đúng: B

Một handler đã gửi response body, middleware muốn thay mã status; giới hạn gì?
A. WriteHeader mới luôn ghi đè trạng thái cũ.
B. Status cũ không thể sửa tin cậy sau khi gửi.
C. Flush sẽ xóa các byte phản hồi đã truyền.
D. Header.Del luôn làm client nhận mã status mới.
Đáp án đúng: B

Handler muốn truy vấn DB dừng khi HTTP client hủy request; truyền gì?
A. r.Context() vào QueryContext của database.
B. context.Background vào mọi truy vấn của request.
C. ResponseWriter vào câu SQL đang thực thi.
D. Một mutex toàn cục quanh lời gọi database.
Đáp án đúng: A

CORS với cookie credentials từ frontend khác origin cần điều kiện nào?
A. Chỉ định origin được phép thay vì wildcard.
B. Dùng Access-Control-Allow-Origin: * mặc định.
C. Chỉ phản hồi 200 cho tất cả request OPTIONS.
D. Tắt SameSite và không cần header CORS.
Đáp án đúng: A

Một handler stream nhiều phần dữ liệu cho client; muốn đẩy từng phần đi sớm?
A. Gọi WriteHeader lại sau mỗi đoạn stream.
B. Dùng http.Flusher nếu writer hỗ trợ.
C. Dùng json.Marshal toàn bộ trước khi gửi.
D. Đóng body sau mỗi đoạn để xóa buffer.
Đáp án đúng: B

DELETE route tồn tại nhưng server nhận POST không được hỗ trợ; mã nào mô tả lỗi method?
A. 404 Not Found cho mọi method khác DELETE.
B. 409 Conflict vì URL đã tồn tại trong server.
C. 401 Unauthorized vì HTTP method sai.
D. 405 Method Not Allowed cho HTTP method đó.
Đáp án đúng: D

Ứng dụng TCP coi mỗi lần conn.Read là đúng một message; điều gì sai?
A. TCP luôn tách message đúng như từng lần Write.
B. Read tự chờ đầy đủ một message do client gửi.
C. TCP tự thêm chiều dài payload vào mọi message.
D. TCP truyền luồng byte, không giữ ranh giới message.
Đáp án đúng: D

Cần đọc đúng 128 byte header từ kết nối TCP có thể trả từng phần; dùng gì?
A. Một lần conn.Read luôn đọc đủ 128 byte.
B. io.ReadFull đọc đủ byte hoặc trả lỗi.
C. bufio.Writer tự bảo đảm lần Read đủ byte.
D. Gọi Close rồi đọc dữ liệu trong cache.
Đáp án đúng: B

Một conn.Read có thể chờ quá lâu; API nào đặt hạn cho việc đọc?
A. SetReadDeadline trên connection.
B. SetWriteDeadline trên connection.
C. SetKeepAlive của net.TCPConn.
D. SetNoDelay trên net.TCPConn.
Đáp án đúng: A

Muốn hủy thao tác kết nối TCP trước khi kết nối xong; API nào?
A. net.Dialer.DialContext với context caller.
B. net.Dial không context rồi chờ kết nối.
C. net.Pipe mở một kết nối TCP thực.
D. net.Listen tạo phía client để gọi server.
Đáp án đúng: A

UDP không đưa ra bảo đảm nào cho datagram gửi đi?
A. Tự retry và bảo toàn thứ tự mọi gói.
B. Luôn nhận đủ và đúng một lần mỗi datagram.
C. Dùng cơ chế stream đáng tin như TCP.
D. Không bảo đảm giao nhận và thứ tự gói.
Đáp án đúng: D

HTTP client thực hiện nhiều request đến cùng host, điều nào thường tối ưu?
A. Tạo Transport mới cho mọi request gửi đi.
B. Tái dùng http.Client cùng Transport phù hợp.
C. Tắt keep-alive để bắt đầu TLS lần nữa.
D. Luôn đóng idle connection sau mỗi request.
Đáp án đúng: B

http.Client.Do trả response nhưng caller không đóng Body; điều gì có thể xảy ra?
A. Go luôn đóng response body ngay sau Do.
B. Không đóng body chỉ ảnh hưởng đến JSON parser.
C. Tài nguyên và kết nối có thể không được tái dùng.
D. Chỉ response HTTP 500 mới cần đóng body.
Đáp án đúng: C

HTTP client cần timeout tổng gồm thiết lập kết nối và đọc response; tùy chọn nào?
A. Transport.MaxIdleConns cho thời hạn toàn request.
B. net.DialTimeout tự hủy cả response sau dial.
C. Header.Set tự ngắt khi request đang lâu.
D. http.Client.Timeout cho thời hạn toàn request.
Đáp án đúng: D

Một request HTTP outgoing cần được hủy theo request incoming; cách nào phù hợp?
A. Tạo request qua http.NewRequestWithContext.
B. Dùng http.NewRequest với Background cố định.
C. Thêm header tên Context vào request tới.
D. Chỉ đóng socket sau khi server đã trả body.
Đáp án đúng: A

RPC có một request và một response phù hợp mô hình nào?
A. Client-streaming RPC luôn đúng một request.
B. Unary RPC với một cặp request/response.
C. Server-streaming RPC luôn đúng một response.
D. Bidirectional streaming không dùng request.
Đáp án đúng: B

Client gửi một request rồi nhận nhiều thông báo theo thời gian; chọn RPC nào?
A. Unary RPC để nhận nhiều response liên tục.
B. Client streaming để nhận nhiều request server.
C. Server streaming cho luồng response phía server.
D. Bidirectional RPC chỉ nhận đúng một response.
Đáp án đúng: C

Client gửi nhiều đoạn dữ liệu rồi server trả một kết quả tổng hợp; dạng RPC nào?
A. Server streaming để client gửi nhiều request.
B. Unary RPC tự chia dữ liệu thành nhiều request.
C. Client streaming nhận nhiều message gửi lên.
D. Unary interceptor tự thu thập các message.
Đáp án đúng: C

Client và server cần trao đổi nhiều message cùng lúc trên một RPC; dùng gì?
A. Unary RPC tự tạo hai luồng dữ liệu độc lập.
B. Bidirectional streaming cho luồng hai phía.
C. Client streaming cho server gửi nhiều response.
D. Server streaming cho client gửi nhiều request.
Đáp án đúng: B

Một RPC bị hủy từ client trước khi xử lý xong; mã gRPC nào phù hợp?
A. codes.Unavailable cho mọi yêu cầu bị hủy.
B. codes.AlreadyExists cho yêu cầu bị hủy.
C. codes.Canceled diễn đạt lời gọi đã bị hủy.
D. codes.PermissionDenied cho yêu cầu bị hủy.
Đáp án đúng: C

Một hệ thống cần ghi log mọi RPC unary mà không sửa từng handler; extension nào?
A. Custom JSON decoder của HTTP ServeMux.
B. Chỉ thay tên method trong file .proto.
C. Unary server interceptor bọc handler.
D. Chỉ thêm logic trong mỗi RPC handler.
Đáp án đúng: C

Token xác thực cần mang theo request gRPC bên ngoài message business; cách nào?
A. Đưa token vào field status sau khi RPC kết thúc.
B. Gửi metadata trong context với kênh bảo mật.
C. Chỉ mã hóa token trong tên service method.
D. Dùng deadline làm định danh user đã xác thực.
Đáp án đúng: B

Proto thêm field mới nhưng vẫn cần client cũ đọc message; nguyên tắc nào?
A. Đánh lại số tag cũ theo thứ tự tên trường.
B. Dùng lại tag field đã xóa cho nghĩa mới.
C. Xóa toàn bộ unknown field từ client cũ.
D. Giữ số tag cũ không đổi, cấp tag mới.
Đáp án đúng: D

Xóa field trong schema rồi dùng lại tag của field cũ cho nghĩa khác; rủi ro gì?
A. Protobuf luôn tự chuyển số tag thành tên mới.
B. Client cũ có thể đọc sai nghĩa field cùng tag.
C. Tag chỉ là comment nên không ảnh hưởng wire.
D. Compiler tự từ chối mọi schema đã đổi tag.
Đáp án đúng: B

Client dừng đọc giữa chừng server-streaming RPC; việc gì cần xét?
A. Server tự dừng khi client bỏ qua Recv đầu.
B. Bắt buộc đọc tới EOF trước khi được cancel.
C. Hủy context hoặc stream để dọn tài nguyên.
D. Stream sẽ tự chuyển thành unary sau lần đọc.
Đáp án đúng: C

Một ứng dụng dùng sql.Open rồi cho rằng đã xác nhận password DB hợp lệ; nhận định nào?
A. sql.Open luôn xác thực server ngay khi gọi.
B. sql.Open có thể chưa thiết lập kết nối thực tế.
C. sql.Open chỉ quản lý đúng một socket cố định.
D. sql.Open tự BEGIN transaction trước mọi query.
Đáp án đúng: B

Muốn kiểm tra database có sẵn sàng và credentials hợp lệ sau sql.Open; dùng gì?
A. QueryRow không Scan rồi xem không có panic.
B. SetMaxIdleConns để buộc driver đăng nhập.
C. Close rồi Open lại hai lần để xác thực.
D. PingContext với deadline khởi động phù hợp.
Đáp án đúng: D

Cần giới hạn tổng kết nối mở đồng thời tới DB là 16; dùng gì?
A. SetMaxIdleConns(16) giới hạn tất cả kết nối.
B. SetMaxOpenConns(16) trên DB handle.
C. SetConnMaxLifetime(16) giới hạn tổng kết nối.
D. SetConnMaxIdleTime(16) giới hạn số kết nối.
Đáp án đúng: B

QueryRowContext không trả record, lỗi thường xuất hiện khi nào?
A. Ngay khi tạo biến queryRow chưa Scan.
B. Khi gọi db.Close sau khi handler thoát.
C. Khi gọi Scan sẽ nhận sql.ErrNoRows.
D. Khi gọi row.Err trước lần đọc đầu.
Đáp án đúng: C

Một cột nickname cho phép SQL NULL, đích Scan cần giữ thông tin null; chọn gì?
A. string thường tự lưu trạng thái NULL.
B. sql.Result phản ánh NULL của cột.
C. sql.NullString với cờ Valid.
D. sql.RawBytes luôn chứa ký tự null.
Đáp án đúng: C

Client truyền giá trị tìm kiếm vào SQL từ query string, cách hạn chế injection?
A. Dùng placeholder và tham số của driver.
B. Chèn trực tiếp sau khi dùng fmt.Sprint.
C. Chỉ thay dấu nháy kép thành nháy đơn.
D. Chỉ giới hạn chiều dài query string.
Đáp án đúng: A

Một khoản chuyển tiền gồm trừ nguồn và cộng đích, muốn toàn bộ cùng commit; dùng gì?
A. Hai db.Exec tách rời với cùng context.
B. WaitGroup đợi hai goroutine update.
C. sql.Tx gộp cả hai bước trong giao dịch.
D. Channel truyền kết quả riêng của mỗi Exec.
Đáp án đúng: C

Sau BeginTx, các statement nằm trong transaction nên gọi qua đâu?
A. db.ExecContext để tự tham gia giao dịch.
B. tx.ExecContext hoặc tx.QueryContext.
C. db.QueryContext trên pool ngoài transaction.
D. db.PingContext để xác nhận từng update.
Đáp án đúng: B

Một câu UPDATE có WHERE version để chống ghi đè đồng thời; xác minh thế nào?
A. RowsAffected cho biết bản ghi có khớp điều kiện.
B. LastInsertId cho biết version cũ trong DB.
C. Rows.Next tự xác nhận version trước khi commit.
D. Stmt.Close cho biết có ghi thành công hay không.
Đáp án đúng: A

SetMaxOpenConns quá thấp và nhiều transaction chờ I/O lâu; hiệu ứng nào?
A. DB tự vượt giới hạn khi traffic tăng.
B. Thời gian chờ pool có thể tăng đáng kể.
C. Driver tự tách transaction qua các pool.
D. Các query không còn bị ảnh hưởng timeout.
Đáp án đúng: B

Consumer nhận at-least-once delivery từ broker; tính chất nào cần dự kiến?
A. Một message có thể được giao lại sau sự cố.
B. Mỗi message chỉ được giao đúng một lần.
C. Mọi partition luôn có thứ tự toàn cục.
D. Broker tự commit giao dịch SQL của consumer.
Đáp án đúng: A

Consumer gặp 503 từ upstream và retry quá nhanh khiến hệ thống nặng hơn; dùng gì?
A. Retry ngay lập tức với mọi worker đồng thời.
B. Tăng worker để nhân số request lỗi.
C. Backoff có jitter và giới hạn số lần thử.
D. Bỏ timeout để RPC lỗi có thời gian vô hạn.
Đáp án đúng: C

Một message sai dữ liệu không thể xử lý dù retry nhiều lần; giải pháp nào?
A. Dead-letter queue sau giới hạn lần thử.
B. Queue chính giữ message vô hạn không báo.
C. Tăng concurrency để xử lý lại nhanh hơn.
D. Tự đổi payload lỗi thành object rỗng.
Đáp án đúng: A

Producer gửi job nhanh hơn worker, backlog tăng mãi; biện pháp nào?
A. Bỏ hết capacity limit để producer không chờ.
B. Mở goroutine không giới hạn cho mỗi job.
C. Chỉ tăng bộ đệm log cho message đang chờ.
D. Backpressure cùng giới hạn queue và admission.
Đáp án đúng: D

Có nhiều worker và cần bảo đảm thứ tự event trên cùng orderId; cách nào?
A. Tăng số consumer để tự bảo đảm đúng thứ tự.
B. Chỉ dựa timestamp trong database lúc xử lý.
C. Retry vô hạn để message luôn đến đúng lượt.
D. Partition theo khóa và xử lý tuần tự trên khóa.
Đáp án đúng: D

Message schema cũ vẫn nằm trong queue khi consumer mới được deploy; xử lý nào?
A. Xóa mọi message chưa xử lý trước deploy.
B. Đổi tên topic nhưng giữ parser duy nhất.
C. Giữ khả năng đọc cả phiên bản payload cũ.
D. Tắt schema validation khi deploy phiên bản mới.
Đáp án đúng: C

Một worker ack job trước rồi crash trước khi lưu kết quả; rủi ro nào?
A. Broker sẽ luôn tự rollback ack khi crash.
B. Broker có thể không gửi lại job chưa được xử lý.
C. DB tự nhận lại message sau khi restart.
D. Ack chỉ hiệu lực khi dữ liệu DB đã commit.
Đáp án đúng: B

Một HTTP endpoint gửi email đồng bộ rất lâu; muốn phản hồi sớm hơn theo mô hình job?
A. Giữ request đến khi user xác nhận đã đọc mail.
B. Tắt deadline của HTTP và tăng retry client.
C. Dùng HEAD request thay POST để gửi email.
D. Đưa job vào queue và trả trạng thái đã tiếp nhận.
Đáp án đúng: D

Khi shutdown worker queue đang xử lý job, hướng nào an toàn?
A. Đóng channel của mọi producer đang chạy khác.
B. Kill process ngay khi nhận tín hiệu SIGTERM.
C. Dừng nhận mới rồi chờ hoặc chuyển giao job còn lại.
D. Chỉ đặt GOMAXPROCS bằng một trước khi thoát.
Đáp án đúng: C

Muốn giám sát backlog của worker, chỉ số nào đáng xem?
A. Độ dài queue và tuổi message đang chờ.
B. Số lượng route HTTP khi startup.
C. Thời gian compile của module queue.
D. Số package trong go.mod lúc deploy.
Đáp án đúng: A

Test một handler HTTP trực tiếp không cần mở cổng; dùng gì?
A. httptest.NewServer với port ngoài Internet.
B. net.Listen trên IP production trong test.
C. http.Get tới endpoint đang deploy thật.
D. httptest.NewRecorder cùng request giả lập.
Đáp án đúng: D

Muốn test http.Client qua server giả lập có URL và kết nối thật; dùng gì?
A. httptest.NewServer khởi chạy server thử.
B. httptest.NewRecorder cung cấp URL có TCP.
C. http.NewRequest tự mở listener tạm.
D. http.ServeMux tự chạy server khi tạo.
Đáp án đúng: A

Muốn test nhánh DB lỗi mà không phụ thuộc database thật; kiến trúc nào?
A. Đợi production DB mất mạng khi test.
B. Thay biến global DB giữa các test song song.
C. Inject repository interface với fake trả lỗi.
D. Chỉ test những nhánh database thành công.
Đáp án đúng: C

Một endpoint tạo order cần idempotency khi retry; test nào có giá trị?
A. Gửi GET một lần rồi chỉ assert status 200.
B. Gửi lại cùng key và kiểm tra không tạo order trùng.
C. Thay mọi body thành rỗng trước khi POST.
D. Chỉ test response header của health check.
Đáp án đúng: B

Một test dùng Sleep cố định chờ background job và thỉnh thoảng fail; nên thay gì?
A. Tăng Sleep cố định lên nhiều giây mỗi lượt.
B. Bỏ hẳn các assertion về kết quả cuối.
C. Giảm GOMAXPROCS cho mọi test khi chạy.
D. Chờ tín hiệu kết thúc hoặc polling có deadline.
Đáp án đúng: D

Test go test -race không báo lỗi dù nhánh hiếm có race; giải thích nào?
A. Detector chứng minh mọi đường code an toàn.
B. Detector chỉ thấy các đường code được chạy.
C. Detector tự kiểm tra mọi interleaving có thể.
D. Detector chỉ áp dụng cho channel buffered.
Đáp án đúng: B

Test tạo server tạm và file tạm nhưng không cleanup; nên làm gì?
A. Chỉ tăng timeout cho toàn bộ test suite.
B. Dùng cùng một temporary file cho mọi test.
C. Chỉ xóa file khi mọi test đã pass.
D. Dùng t.Cleanup đóng server và dọn file.
Đáp án đúng: D

Muốn dừng HTTP server nhưng cho request đang xử lý hoàn tất có giới hạn; gọi gì?
A. http.Server.Shutdown với context có timeout.
B. http.Server.Close để chờ mọi request đang chạy.
C. os.Exit(0) để tự chờ handler kết thúc.
D. runtime.Gosched để ngắt mọi HTTP listener.
Đáp án đúng: A

Shutdown của HTTP server xong nhưng worker nền còn chạy; còn cần gì?
A. Gọi Shutdown liên tiếp để tự kill background job.
B. Đóng DB pool sẽ hủy hết goroutine ứng dụng.
C. Chỉ đóng logger là mọi worker kết thúc.
D. Hủy và chờ worker bằng cơ chế lifecycle riêng.
Đáp án đúng: D

Server bị giữ kết nối lâu vì client gửi header chậm; cấu hình nào?
A. ReadHeaderTimeout giới hạn thời gian đọc header.
B. WriteTimeout giới hạn thời gian đọc header.
C. IdleTimeout kiểm tra mọi trường trong JSON body.
D. MaxHeaderBytes giới hạn thời gian header.
Đáp án đúng: A

Server trả 200 health dù database đã chết, phân biệt nào cần thiết?
A. Chỉ cần liveness để xác nhận mọi dependency.
B. Liveness và readiness phản ánh khả năng phục vụ.
C. Readiness luôn phải trả 200 trong khi startup.
D. Chỉ dựa CPU để suy ra trạng thái database.
Đáp án đúng: B

Muốn quan sát độ trễ API khi tải tăng, chỉ số nào nên bổ sung?
A. Số lượng comment và tệp nguồn ở mỗi build.
B. Tên commit cuối được deploy lên server.
C. p95 latency, error rate và throughput theo route.
D. Số struct không sử dụng trong package.
Đáp án đúng: C

HTTP app sau proxy tin X-Forwarded-Proto từ mọi IP; rủi ro nào?
A. Go tự xác nhận nguồn proxy trước mọi request.
B. TLS luôn ghi đè header giả trong handler.
C. Header giả mạo làm sai đánh giá giao thức an toàn.
D. HTTP client không thể tự đặt forwarded header.
Đáp án đúng: C

Rolling deploy gồm code cũ và code mới nhưng migration xóa cột ngay; cách nào an toàn?
A. Mở rộng schema tương thích trước, thu hẹp sau.
B. Xóa cột trước khi bất kỳ replica mới nào chạy.
C. Chỉ thay timeout HTTP cho mọi node cũ.
D. Để mỗi replica chạy migration bất kỳ lúc nào.
Đáp án đúng: A

Một API retry vô hạn khi downstream 503 và làm tình hình tệ hơn; hiện tượng nào?
A. Retry luôn tự cân bằng tải giữa các replica.
B. Retry bảo đảm đúng một lần xử lý request.
C. Retry không ảnh hưởng deadline của caller.
D. Retry storm tăng tải lên dịch vụ đang suy giảm.
Đáp án đúng: D

Đội muốn nối dấu vết request qua HTTP, gRPC và queue; cần gì?
A. Truyền trace/correlation context qua từng transport.
B. Chỉ thêm timestamp mà không có request ID.
C. Đặt một logger global không mang context.
D. Chỉ dùng stack trace khi phát sinh panic.
Đáp án đúng: A
