Câu 1. API quản lý đơn hàng cần một định danh ổn định cho từng tài nguyên. Thiết kế URI nào phù hợp với hợp đồng HTTP?
A. Dùng /orders/{id} để nhận diện từng đơn hàng.
B. Dùng /getOrderById?id={id} cho mọi thao tác.
C. Dùng /order?action=detail&id={id} cho mọi method.
D. Dùng /orders/current để nhận diện tất cả đơn hàng.
Đáp án đúng: A

Câu 2. Endpoint chỉ trả dữ liệu nhưng khi gọi lại lại tạo thêm bản ghi truy cập tính phí. Vấn đề hợp đồng GET nằm ở đâu?
A. GET phải luôn trả đúng một mã trạng thái 200.
B. GET chỉ được dùng cùng request body dạng JSON.
C. GET đã tạo tác động nghiệp vụ không an toàn.
D. GET không thể dùng query string để lọc bản ghi.
Đáp án đúng: C

Câu 3. Client dùng PUT để gửi toàn bộ trạng thái tài nguyên. Đặc tính nào cần được xác định trong hợp đồng?
A. PUT thay trạng thái đích theo biểu diễn được gửi.
B. PUT luôn chỉ cập nhật một thuộc tính của bản ghi.
C. PUT luôn tạo tài nguyên mới với ID do server chọn.
D. PUT chỉ dùng để yêu cầu đọc lại toàn bộ dữ liệu.
Đáp án đúng: A

Câu 4. API cập nhật duy nhất trạng thái giao hàng mà không thay thông tin khác. Method nào thể hiện thao tác cập nhật một phần?
A. PUT với body luôn chứa một trường bất kỳ.
B. PATCH với mô tả thay đổi trường cụ thể.
C. GET với query chứa trạng thái giao hàng mới.
D. DELETE rồi POST để dựng lại toàn bộ đơn hàng.
Đáp án đúng: B

Câu 5. API vừa tạo thành công một tài nguyên có URI riêng. Phản hồi nào giúp client nhận diện tài nguyên mới?
A. 200 OK kèm header Accept cho phép tạo mới.
B. 201 Created kèm Location trỏ đến tài nguyên.
C. 202 Accepted kèm Content-Type của body request.
D. 204 No Content kèm header Cache-Control chung.
Đáp án đúng: B

Câu 6. Endpoint DELETE đã xóa thành công tài nguyên và không trả body. Status nào thích hợp với hợp đồng này?
A. 201 Created khi thao tác xóa hoàn tất.
B. 304 Not Modified khi không trả dữ liệu.
C. 204 No Content khi đã xử lý việc xóa.
D. 206 Partial Content khi không có body.
Đáp án đúng: C

Câu 7. Danh sách dữ liệu liên tục thêm bản ghi mới, khiến phân trang offset bỏ sót mục khi client xem nhiều trang. Cách nào hữu ích?
A. Dùng cursor theo khóa sắp xếp ổn định.
B. Tăng page size mà bỏ sắp xếp nhất quán.
C. Sắp xếp ngẫu nhiên mỗi lần gọi API.
D. Đặt offset mới bằng số bản ghi vừa thêm.
Đáp án đúng: A

Câu 8. Client gửi JSON đúng cú pháp nhưng trường số lượng âm trái quy tắc đơn hàng. Phân loại kiểm tra nào phù hợp?
A. Kiểm tra giá trị số lượng theo quy tắc nghiệp vụ.
B. Chỉ kiểm tra cú pháp JSON là đã đủ hợp lệ.
C. Chỉ kiểm tra kiểu Content-Type của request.
D. Chỉ dựa vào route constraint của mã đơn.
Đáp án đúng: A

Câu 9. Client gửi XML tới endpoint chỉ nhận JSON. Phản hồi nào đúng với media type request không hỗ trợ?
A. 406 Not Acceptable cho nội dung request sai.
B. 415 Unsupported Media Type cho nội dung gửi.
C. 404 Not Found cho định dạng dữ liệu không nhận.
D. 409 Conflict cho Content-Type không hỗ trợ.
Đáp án đúng: B

Câu 10. Người dùng có token hợp lệ nhưng không có vai trò quản trị cần thiết. HTTP status nào phù hợp?
A. 401 Unauthorized vì token vẫn còn hợp lệ.
B. 403 Forbidden khi xác thực nhưng thiếu quyền.
C. 404 Not Found do route đã bị khóa quyền.
D. 400 Bad Request vì quyền nằm trong token.
Đáp án đúng: B

Câu 11. API sửa bản ghi cần tránh ghi đè phiên bản đã bị người khác đổi. Cặp cơ chế nào thích hợp?
A. Accept và Accept-Language để kiểm tra quyền.
B. Content-Type và Content-Length để khóa dòng.
C. ETag và If-Match để kiểm tra phiên bản.
D. Location và Retry-After để kiểm tra lịch sử.
Đáp án đúng: C

Câu 12. API có client cũ cần giữ cấu trúc response khi thêm trường mới. Phương án quản lý hợp đồng nào hợp lý?
A. Thay mọi trường cũ ngay khi deploy bản mới.
B. Định phiên bản và quản lý thay đổi tương thích.
C. Chỉ yêu cầu client đọc trường mới theo thứ tự.
D. Đổi route tùy ý mà không tài liệu hóa hợp đồng.
Đáp án đúng: B

Câu 13. Client POST tạo thanh toán bị timeout sau khi server đã xử lý. Cách nào bảo vệ việc retry không tạo hai thanh toán?
A. Dùng idempotency key ổn định cho cùng lệnh.
B. Tạo ID request mới ở mỗi lần retry lỗi.
C. Chỉ so timestamp trên client khi gửi lại.
D. Dùng GET làm thao tác tạo thanh toán thay POST.
Đáp án đúng: A

Câu 14. Nhóm thiết kế API trước khi chọn controller hay Minimal API. Artifact nào nên thống nhất đầu tiên?
A. Danh sách class controller ở mỗi thư mục code.
B. Mẫu dependency injection riêng của từng action.
C. Tên file .cs cho từng endpoint sẽ triển khai.
D. Hợp đồng URI, method, schema và phản hồi.
Đáp án đúng: D

Câu 15. Hệ thống có nhiều endpoint /v1/orders cần chung tiền tố và chính sách ủy quyền. Minimal API hỗ trợ cách tổ chức nào?
A. MapGroup để nhóm route và metadata chung.
B. MapGet cho từng route và bỏ metadata chung.
C. UseStaticFiles để quản lý nhóm route API.
D. MapFallback để đặt mọi endpoint trong nhóm.
Đáp án đúng: A

Câu 16. API có hàng chục quy tắc endpoint, filters và nhu cầu convention chung. Khi so Minimal APIs với controllers, tiêu chí nào thiết thực?
A. Chỉ số lượng dấu ngoặc trong source code.
B. Chỉ tốc độ gõ tên class khi tạo endpoint.
C. Mức phức tạp quy ước và hệ sinh thái cần dùng.
D. Chỉ khả năng dùng JSON của hệ điều hành.
Đáp án đúng: C

Câu 17. Một endpoint Minimal API cần kiểm tra và từ chối request trước handler. Thành phần nào có thể áp logic chéo tại endpoint?
A. Response compression chỉ thay đổi dữ liệu nhận.
B. Static file middleware thay thế model validation.
C. Swagger generator thực thi quy tắc nghiệp vụ.
D. Endpoint filter thực thi quanh handler endpoint.
Đáp án đúng: D

Câu 18. Trong API controller gắn ApiController, model không hợp lệ theo validation attributes. Hành vi mặc định nào thường xuất hiện?
A. Chỉ ghi log và luôn chạy action với dữ liệu sai.
B. Tự trả 500 mỗi khi có validation error.
C. Tự chuyển tất cả lỗi thành 404 Not Found.
D. Tự trả 400 trước khi chạy action khi invalid.
Đáp án đúng: D

Câu 19. Route /items/{id:int} nhận URL /items/abc nhưng dữ liệu trong kho có mã abc. Route constraint có tác động gì?
A. Đường dẫn không khớp mẫu endpoint đã khai báo.
B. Framework tự chuyển chuỗi abc thành số không.
C. Action vẫn được gọi với tham số id rỗng.
D. Framework bỏ constraint khi có entity hợp lệ.
Đáp án đúng: A

Câu 20. Một endpoint nhận id trên đường dẫn, page trên query và DTO JSON trong body. Cách binding nào rõ ràng?
A. Đọc mọi trường từ body rồi tự ghép vào route.
B. Luôn binding toàn bộ tham số từ query string.
C. Chỉ định nguồn route, query và body tương ứng.
D. Đọc id từ services và page từ request body.
Đáp án đúng: C

Câu 21. Minimal API handler cần một repository đã đăng ký DI và một mã ID trong route. Cách nhận dependency nào phù hợp?
A. Lấy repository từ JSON body của client.
B. Inject repository qua services, ID qua route.
C. Lấy repository từ header do client gửi.
D. Tạo lại service provider cho từng request.
Đáp án đúng: B

Câu 22. API nhận body có Content-Type application/json nhưng JSON không parse được. Cách phản hồi nào phù hợp?
A. Báo lỗi input thay vì xử lý DTO chưa hợp lệ.
B. Gọi handler với object chứa các field mặc định.
C. Chuyển body thành chuỗi rồi bỏ qua lỗi parse.
D. Đọc request dưới dạng route value để xử lý.
Đáp án đúng: A

Câu 23. Client ngắt kết nối khi endpoint đang chạy truy vấn chậm. Cách truyền tín hiệu nào phù hợp?
A. Bỏ qua hủy vì handler đã nhận request.
B. Truyền CancellationToken vào tác vụ I/O.
C. Giữ kết nối mới cho đến khi query xong.
D. Chỉ hủy response sau khi ghi toàn bộ body.
Đáp án đúng: B

Câu 24. API dùng EF entity làm body nhận dữ liệu từ client và trả nguyên object liên quan. Rủi ro nào cần cân nhắc?
A. Chỉ mất khả năng dùng serializable JSON hợp lệ.
B. Tự bảo đảm không có truy vấn DB nào xảy ra.
C. Chỉ làm tăng số tên class trong ứng dụng.
D. Overposting và lộ trường không thuộc hợp đồng.
Đáp án đúng: D

Câu 25. DTO có startDate sau endDate dù từng giá trị đều hợp lệ. Validation nào cần bổ sung?
A. Chỉ thêm route constraint vào mã tài nguyên.
B. Chỉ kiểm tra Content-Type trước binding.
C. Ràng buộc liên trường cho khoảng thời gian.
D. Chỉ xác minh ngày có dạng chuỗi ISO.
Đáp án đúng: C

Câu 26. Một lệnh nhập đơn có cú pháp hợp lệ nhưng số dư người mua không đủ. Lớp xử lý nào nên quyết định kết quả?
A. Chỉ route matching quyết định số dư còn lại.
B. Chỉ JSON deserializer từ chối giao dịch.
C. Chỉ CORS middleware quyết định số tiền.
D. Domain hoặc application service kiểm tra nghiệp vụ.
Đáp án đúng: D

Câu 27. API upload ảnh từ người dùng trước khi đưa vào lưu trữ. Biện pháp nào cần cùng áp dụng?
A. Kiểm tra kích thước, nội dung và tên tệp an toàn.
B. Chỉ tin phần mở rộng file từ tên do client gửi.
C. Chỉ tin header Content-Type do client khai báo.
D. Giữ tên tệp do user gửi làm đường dẫn tuyệt đối.
Đáp án đúng: A

Câu 28. API muốn phản hồi lỗi có mã HTTP, tiêu đề, chi tiết và trace ID nhất quán. Định dạng nào phù hợp?
A. Stack trace raw chứa đường dẫn source code.
B. Chuỗi văn bản tự do khác nhau ở mỗi endpoint.
C. Đối tượng entity chứa tất cả thông tin kho dữ liệu.
D. ProblemDetails theo hợp đồng lỗi có cấu trúc.
Đáp án đúng: D

Câu 29. Middleware bắt exception nhưng đã có một phần response body gửi ra client. Giới hạn nào cần nhận diện?
A. Có thể luôn đặt status 200 rồi ghi thêm JSON lỗi.
B. Có thể tự chuyển thành request khác sau khi gửi.
C. Có thể ghi lại header bất kỳ mà client chưa biết.
D. Không thể đổi header/status sau khi response bắt đầu.
Đáp án đúng: D

Câu 30. API xử lý lỗi truy cập dịch vụ downstream tạm thời. Khi nào 503 phù hợp hơn 400?
A. Khi JSON của client sai cú pháp không thể parse.
B. Khi người dùng không được phép truy cập route.
C. Khi dịch vụ tạm không sẵn sàng xử lý request.
D. Khi tham số query thiếu giá trị bắt buộc.
Đáp án đúng: C

Câu 31. Một API quản trị yêu cầu policy dựa trên claim của user. Nên áp yêu cầu này ở đâu?
A. Chỉ kiểm tra Accept header của request.
B. Chỉ ghi claim vào log rồi cho phép truy cập.
C. Chỉ đặt tên route bắt đầu bằng /admin.
D. Gắn authorization policy vào endpoint tương ứng.
Đáp án đúng: D

Câu 32. DbContext EF Core được dùng trong nhiều request độc lập. Lifetime DI nào thường phù hợp nhất?
A. Singleton dùng chung tất cả request web.
B. Transient giữ tham chiếu static toàn tiến trình.
C. Singleton lưu mọi kết quả truy vấn qua request.
D. Scoped theo request và không chia sẻ đồng thời.
Đáp án đúng: D

Câu 33. Endpoint chỉ đọc danh sách sản phẩm, không sửa entity. Cách truy vấn EF Core nào giảm chi phí theo dõi?
A. Dùng SaveChanges sau mỗi lệnh Select.
B. Dùng Include với mọi navigation trong entity.
C. Dùng AsNoTracking cho truy vấn chỉ đọc.
D. Dùng Tracking trên mọi dòng không cần cập nhật.
Đáp án đúng: C

Câu 34. Một request cập nhật đơn và ghi lịch sử vào hai bảng phải cùng thành công hoặc thất bại. Thiết kế dữ liệu nào phù hợp?
A. Thực hiện các thay đổi trong một transaction.
B. Gọi hai SaveChanges không có xử lý nguyên tử.
C. Ghi lịch sử trước rồi coi lỗi cập nhật là thành công.
D. Ghi hai bản bằng hai DbContext không liên hệ.
Đáp án đúng: A

Câu 35. Hai request cùng sửa một dòng đơn hàng và request sau ghi đè request trước. Cách EF Core phát hiện xung đột nào phù hợp?
A. AsNoTracking trên mọi lần cập nhật entity.
B. Concurrency token hoặc row version cho bản ghi.
C. Include tất cả navigation của bản ghi đó.
D. Dùng route constraint cho mã đơn hàng.
Đáp án đúng: B

Câu 36. API phân trang theo ngày tạo có nhiều dòng trùng timestamp. Cách nào tránh thứ tự không ổn định?
A. Bổ sung khóa định danh làm tiêu chí sắp xếp.
B. Chỉ dùng ngày tạo mà không thêm tie-breaker.
C. Sắp xếp lại ngẫu nhiên ở mỗi request.
D. Bỏ ORDER BY khi truy vấn dữ liệu lớn.
Đáp án đúng: A

Câu 37. Endpoint lấy 100 đơn hàng, rồi truy vấn chi tiết riêng từng đơn. Hiện tượng hiệu năng nào đang xảy ra?
A. Optimistic concurrency do nhiều người cùng sửa.
B. N+1 queries do lặp truy vấn dữ liệu liên quan.
C. Client-side validation do thiếu trường trong DTO.
D. Route ambiguity do trùng mẫu đường dẫn.
Đáp án đúng: B

Câu 38. API chỉ cần ba thuộc tính nhưng query đang tải entity cùng toàn bộ navigation lớn. Cách cải thiện nào hợp lý?
A. Include thêm tất cả collection để dễ serialize.
B. ToList sớm rồi mới lọc toàn bộ trong memory.
C. Project trực tiếp sang DTO với trường cần thiết.
D. Tắt async vì trả ít trường hơn ban đầu.
Đáp án đúng: C

Câu 39. Một thao tác ghi EF Core gặp lỗi kết nối tạm thời và có thể được retry. Điều nào cần xác minh trước khi tự thử lại?
A. Chỉ kích thước JSON mà client đã gửi.
B. Chỉ số lượng endpoint trong controller hiện tại.
C. Chỉ cấu hình OpenAPI của response lỗi.
D. Kiểm tra an toàn retry và execution strategy.
Đáp án đúng: D

Câu 40. API gọi ToListAsync với truy vấn dài, nhưng client đã hủy request. Cách nào phù hợp khi hủy xử lý?
A. Truyền cancellation token tới tác vụ EF Core.
B. Tiếp tục query rồi giữ dữ liệu trong cache.
C. Chỉ hủy request sau khi SaveChanges thành công.
D. Bỏ token vì async tự nhận biết client ngắt.
Đáp án đúng: A

Câu 41. Nhóm xây SQL động bằng nối thẳng giá trị tìm kiếm từ client vào câu truy vấn. Biện pháp nào thích hợp?
A. Chỉ xóa dấu cách trước khi nối vào SQL.
B. Chỉ đổi tên cột để tránh dữ liệu nguy hiểm.
C. Dùng tham số hóa truy vấn thay vì ghép chuỗi.
D. Dùng URL encoding thay thế tham số SQL.
Đáp án đúng: C

Câu 42. Một Minimal API nhận DTO JSON nhưng OpenAPI chỉ hiện đường dẫn và không có mô tả response. Cần bổ sung gì?
A. Chỉ đổi tên handler thành tên route dễ đọc.
B. Chỉ thêm logger vào request để ghi kiểu dữ liệu.
C. Chỉ thêm giới hạn kích thước request body.
D. Metadata schema và response có thể trả về.
Đáp án đúng: D

Câu 43. Endpoint trả 200 khi thành công, 400 cho input sai và 404 khi không thấy bản ghi. Tài liệu OpenAPI cần thể hiện gì?
A. Chỉ schema thành công của trường hợp 200.
B. Các response code và schema tương ứng.
C. Chỉ tất cả giá trị trong database sản phẩm.
D. Chỉ cấu hình dependency injection của handler.
Đáp án đúng: B

Câu 44. API dùng bearer token nhưng file OpenAPI không mô tả cách xác thực. Nên bổ sung loại metadata nào?
A. Chỉ thêm header Content-Length của response.
B. Chỉ thêm tên controller trong phần description.
C. Chỉ thêm sample username không có cấu hình token.
D. Security scheme và security requirement.
Đáp án đúng: D

Câu 45. OpenAPI được tạo từ code nhưng client SDK phát sinh không khớp với response thực khi trả lỗi. Cách kiểm soát nào thích hợp?
A. Chỉ làm mới ảnh chụp Swagger UI trong CI.
B. Kiểm thử response thực với schema công bố.
C. Chỉ sửa tên route mà không sửa schema phản hồi.
D. Chỉ tắt validation của client SDK khi phát sinh.
Đáp án đúng: B

Câu 46. Một API giữ endpoint cũ nhưng đổi tên property bắt buộc trong JSON response. Tại sao cần đánh giá breaking change?
A. Response JSON sẽ tự chuyển về schema cũ.
B. Version route hiện tại sẽ tự hợp nhất hai tên.
C. OpenAPI tự chỉnh ứng dụng client đã cài.
D. Client dựa vào schema cũ có thể không đọc được.
Đáp án đúng: D

Câu 47. Ứng dụng web cần máy chủ chủ động gửi thông báo mới tới các trình duyệt đang mở. Giao tiếp nào phù hợp?
A. gRPC unary cho mỗi lần tải lại cả trang.
B. REST GET polling bắt buộc gọi mọi giây.
C. SignalR Hub cho kênh tương tác hai chiều.
D. OpenAPI schema thay thế kênh truyền sự kiện.
Đáp án đúng: C

Câu 48. Chat SignalR cần gửi tin cho thành viên của một phòng, không phát cho mọi kết nối. Thành phần nào phù hợp?
A. Broadcast Clients.All cho mọi cuộc trò chuyện.
B. SignalR Group có kiểm soát quyền thành viên.
C. Chỉ lưu room ID vào local storage của trình duyệt.
D. Chỉ dựa vào URL của Hub để phân tách thành viên.
Đáp án đúng: B

Câu 49. Client SignalR mất kết nối rồi kết nối lại với connection ID khác. Cách xử lý nào nên dự tính?
A. Khôi phục group và trạng thái cần đồng bộ.
B. Coi connection ID cũ luôn còn hợp lệ trên server.
C. Tin rằng tin nhắn bị lỡ tự lưu hết trong Hub.
D. Không cần xác thực lại khi tạo bất kỳ kết nối mới.
Đáp án đúng: A

Câu 50. Hai dịch vụ nội bộ cần trao đổi thông điệp typed qua HTTP/2, có schema .proto. Lựa chọn nào phù hợp?
A. SignalR Group thay thế schema request/response.
B. REST endpoint không thể dùng HTTP/2 trên server.
C. gRPC với service contract khai báo bằng Protobuf.
D. OpenAPI UI là giao thức truyền binary hai chiều.
Đáp án đúng: C

Câu 51. Thiết bị gửi một luồng số đo liên tục lên dịch vụ, server trả kết quả tổng kết sau khi hết luồng. Loại gRPC nào phù hợp?
A. Unary RPC bắt buộc gửi đúng một message.
B. Server streaming RPC chỉ server gửi nhiều message.
C. Client streaming RPC cho nhiều request message.
D. Bidirectional streaming RPC luôn phát nhiều chiều.
Đáp án đúng: C

Câu 52. Trình duyệt không hỗ trợ trực tiếp gRPC HTTP/2 theo mọi môi trường như native client. Khi chọn gRPC cho web cần xét gì?
A. Chỉ cấu hình codegen Protobuf là đủ kết nối.
B. gRPC-Web hoặc lớp proxy tương thích trình duyệt.
C. Chỉ bật SignalR group trên dịch vụ gRPC.
D. Chỉ đổi tên MIME type để dùng full gRPC.
Đáp án đúng: B
