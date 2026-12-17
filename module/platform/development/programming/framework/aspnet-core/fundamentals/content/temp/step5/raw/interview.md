Khi một yêu cầu HTTP đi từ client qua reverse proxy tới Kestrel, bạn sẽ mô tả các bước trước khi endpoint ASP.NET Core tạo response như thế nào?
Trong một ứng dụng ASP.NET Core dùng Generic Host, bạn sẽ giải thích vai trò của host đối với cấu hình, dependency injection, logging và vòng đời ứng dụng ra sao?
Nếu ứng dụng chạy tốt trực tiếp bằng Kestrel nhưng trả lỗi khi đặt sau Nginx, bạn sẽ lần theo luồng request và response giữa hai thành phần như thế nào?
Khi cùng ứng dụng phục vụ HTTP và HTTPS, bạn sẽ xác định cấu hình cổng lắng nghe, chứng chỉ TLS và điểm kết thúc mã hóa trong từng môi trường ra sao?
Nếu client đóng kết nối giữa lúc máy chủ đang truy vấn dịch vụ bên ngoài, bạn sẽ sử dụng tín hiệu hủy request để hạn chế công việc không còn cần thiết như thế nào?
Khi middleware muốn bổ sung header sau khi endpoint đã bắt đầu ghi body, bạn sẽ phân tích giới hạn thay đổi HTTP response và cách xử lý an toàn ra sao?
Nếu hai endpoint có cùng đường dẫn nhưng hỗ trợ các HTTP method khác nhau, bạn sẽ giải thích cách framework chọn endpoint và thông báo phương thức không hỗ trợ như thế nào?
Trong ứng dụng có nhiều request đồng thời, bạn sẽ mô tả những thành phần nào của HttpContext chỉ an toàn trong phạm vi một request và rủi ro lưu chúng lâu dài ra sao?
Khi client gửi nội dung JSON có Content-Type không phù hợp, bạn sẽ kiểm tra đường đi qua model binding và phản hồi HTTP trước khi kết luận dữ liệu sai như thế nào?
Đối với API trả dữ liệu rất lớn, bạn sẽ so sánh việc dựng toàn bộ response trong RAM với trả nội dung theo luồng và các giới hạn thực tế ra sao?
Nếu ứng dụng trả lỗi HTTP 500 nhưng proxy hiển thị lỗi 502, bạn sẽ dùng log hai lớp để phân biệt lỗi ứng dụng, kết nối upstream và thời điểm request thất bại như thế nào?
Khi cần hỗ trợ HTTP/2 hoặc HTTP/3, bạn sẽ kiểm tra tính tương thích giữa Kestrel, TLS, load balancer và cấu hình reverse proxy như thế nào?
Nếu một tác vụ xử lý blocking chiếm thread pool trong endpoint bất đồng bộ, bạn sẽ đánh giá tác động đến throughput và độ trễ các request khác ra sao?
Khi client gửi request body rất lớn, bạn sẽ giới hạn kích thước, thời gian đọc và bộ nhớ dùng trong xử lý upload để bảo vệ máy chủ như thế nào?
Trong ứng dụng sử dụng nhiều địa chỉ IP và port, bạn sẽ phân biệt URL cấu hình cho Kestrel với địa chỉ public do reverse proxy công bố cho client ra sao?
Nếu Kestrel được cấu hình lắng nghe localhost trong container, bạn sẽ chẩn đoán vì sao dịch vụ bên ngoài container không kết nối được dù tiến trình vẫn chạy như thế nào?
Khi ứng dụng xử lý một request trong nhiều middleware liên tiếp, bạn sẽ mô tả thứ tự gọi trước và sau next delegate để giải thích log được in ngược chiều như thế nào?
Nếu middleware xác thực được đặt sai thứ tự với middleware phân quyền, bạn sẽ xác định điểm cần chỉnh và dấu hiệu lỗi khi endpoint yêu cầu đăng nhập ra sao?
Khi middleware xử lý exception được đặt sau middleware có thể ném lỗi, bạn sẽ giải thích tại sao một số lỗi không được bắt và cách tổ chức pipeline phù hợp như thế nào?
Đối với request tới tệp tĩnh, bạn sẽ xác định khi nào middleware phục vụ tệp kết thúc pipeline và khi nào request tiếp tục tới các endpoint động ra sao?
Khi chính sách CORS không được áp dụng với một endpoint định tuyến, bạn sẽ kiểm tra thứ tự routing, CORS và endpoint execution như thế nào?
Nếu redirect HTTPS được bật sau reverse proxy nhưng ứng dụng luôn thấy request là HTTP, bạn sẽ phân tích vai trò của forwarded headers và nguy cơ vòng lặp redirect ra sao?
Trong một request có thể bị chặn sớm vì rate limit, bạn sẽ quyết định vị trí middleware để giảm chi phí xử lý và vẫn bảo đảm phân biệt đúng người dùng như thế nào?
Khi một middleware thêm correlation ID cho mỗi request, bạn sẽ xác định cách truyền ID qua log và dịch vụ downstream mà không làm lộ dữ liệu nhạy cảm ra sao?
Nếu middleware đọc toàn bộ body trước khi model binding chạy, bạn sẽ kiểm tra ảnh hưởng lên stream position, buffering và giới hạn kích thước như thế nào?
Trong ứng dụng có middleware tùy chỉnh cần dịch vụ scoped, bạn sẽ mô tả cách lấy dependency đúng vòng đời request mà không giữ đối tượng scoped trong singleton ra sao?
Khi cấu hình nhánh pipeline theo đường dẫn, bạn sẽ giải thích khác biệt giữa middleware chỉ áp dụng cho một nhánh và endpoint routing toàn ứng dụng như thế nào?
Nếu hệ thống cần trả response chuẩn khi một middleware chặn request, bạn sẽ phân tích cách đặt status code, header và body mà không gọi tiếp thành phần phía sau ra sao?
Khi một endpoint trả nội dung nén không đúng với Accept-Encoding, bạn sẽ kiểm tra middleware response compression, kiểu nội dung và cache trung gian như thế nào?
Nếu lỗi bất thường chỉ xảy ra khi nhiều middleware ghi response cùng lúc, bạn sẽ tìm dấu hiệu response đã bắt đầu và các thao tác ghi bất đồng bộ như thế nào?
Khi hệ thống có middleware đo thời gian, bạn sẽ phân biệt độ trễ toàn pipeline, thời gian endpoint và độ trễ nằm ở reverse proxy ra sao?
Đối với yêu cầu chạy theo nhiều tenant, bạn sẽ thiết kế middleware xác định tenant từ thông tin đáng tin cậy và bảo đảm context tenant không rò sang request khác như thế nào?
Nếu endpoint path được viết khác chữ hoa và chữ thường, bạn sẽ kiểm tra đặc tính đối sánh tuyến, quy tắc URL và tác động tới liên kết do ứng dụng tạo ra sao?
Khi hai route template có khả năng khớp cùng một URL, bạn sẽ phân tích route precedence, constraint và trường hợp endpoint selection bị mơ hồ như thế nào?
Đối với REST API có mã tài nguyên là GUID, bạn sẽ dùng route constraint và model binding để phân biệt URL không hợp lệ với tài nguyên không tồn tại ra sao?
Nếu API có optional route parameter và query parameter trùng tên, bạn sẽ giải thích cách dữ liệu được liên kết với tham số handler hoặc action và nguy cơ nhập nhằng như thế nào?
Khi ứng dụng dùng cả Minimal APIs và MVC controllers, bạn sẽ thiết kế quy ước route, validation và response thống nhất mà không nhân đôi logic nghiệp vụ ra sao?
Nếu một controller action nhận JSON hợp lệ nhưng validation thất bại, bạn sẽ kiểm tra quy tắc model validation và cách trả lỗi cho client nhất quán như thế nào?
Đối với request có trường số lượng âm hoặc quá ngưỡng, bạn sẽ phân biệt kiểm tra định dạng đầu vào với kiểm tra quy tắc nghiệp vụ trong endpoint ra sao?
Khi client gửi thuộc tính JSON không được API hỗ trợ, bạn sẽ quyết định chính sách từ chối hoặc bỏ qua và tác động tới tính tương thích của hợp đồng API như thế nào?
Nếu một endpoint tải tệp có tên do người dùng nhập, bạn sẽ ngăn việc kết hợp đường dẫn tùy ý dẫn đến đọc tệp ngoài phạm vi được phép như thế nào?
Trong API cập nhật tài nguyên, bạn sẽ phân biệt ngữ nghĩa POST, PUT và PATCH để kiểm soát tính lặp lại và thay đổi một phần dữ liệu như thế nào?
Khi một thao tác tạo tài nguyên thành công, bạn sẽ lựa chọn status code, Location header và nội dung response thế nào để client tra cứu được tài nguyên mới?
Nếu client yêu cầu một tài nguyên đã bị xóa, bạn sẽ cân nhắc trả 404 hoặc 410 cùng hợp đồng lỗi để thể hiện trạng thái tài nguyên như thế nào?
Đối với dữ liệu tìm kiếm phân trang, bạn sẽ xác định giới hạn page size và cách đảm bảo thứ tự ổn định khi bản ghi mới liên tục được thêm vào như thế nào?
Nếu endpoint trả lỗi 400, 401, 403 và 404 trong các tình huống khác nhau, bạn sẽ phân biệt ý nghĩa bảo mật và khả năng hành động tiếp theo của client ra sao?
Khi ứng dụng cần versioning API nhưng nhiều client vẫn dùng hợp đồng cũ, bạn sẽ so sánh version trên URL với header và lộ trình tương thích như thế nào?
Trong hệ thống có nhiều kiểu response, bạn sẽ thiết kế cơ chế trả lỗi chuẩn với mã, thông điệp và trace ID mà không phát tán stack trace production ra sao?
Khi nhận tệp upload từ trình duyệt, bạn sẽ kiểm tra tên tệp, kích thước, kiểu nội dung thực và cách lưu trữ trước khi công bố tệp như thế nào?
Nếu API phải gửi file lớn cho client kết nối chậm, bạn sẽ phân tích cơ chế streaming và hủy request để tránh giữ tài nguyên không cần thiết ra sao?
Khi một endpoint nhận body và query cùng chứa tham số định danh, bạn sẽ xây quy ước binding rõ ràng để ngăn client tạo các giá trị mâu thuẫn như thế nào?
Trong ứng dụng có nhiều endpoint health, bạn sẽ quyết định endpoint nào được công khai và thông tin chi tiết nào chỉ dành cho vận hành như thế nào?
Khi đăng ký một dịch vụ Singleton có dependency Scoped, bạn sẽ giải thích rủi ro capture scoped service và cách tái cấu trúc dependency graph ra sao?
Đối với DbContext xử lý dữ liệu theo request, bạn sẽ lựa chọn lifetime DI phù hợp và giải thích nguy cơ chia sẻ đối tượng không thread-safe giữa request như thế nào?
Nếu một Transient service được tạo nhiều lần trong cùng request và giữ cache riêng, bạn sẽ phân tích tác động tới tính nhất quán và cách chọn lifetime hợp lý ra sao?
Khi một Singleton cần đọc cấu hình thay đổi trong quá trình chạy, bạn sẽ so sánh các mô hình options phù hợp và lưu ý về thời điểm lấy giá trị ra sao?
Trong ứng dụng đa luồng, một dịch vụ Singleton giữ danh sách trạng thái có thể thay đổi, bạn sẽ đánh giá yêu cầu đồng bộ và lựa chọn cấu trúc dữ liệu như thế nào?
Khi có hai implementation cùng một interface theo loại thông báo, bạn sẽ tổ chức đăng ký và lựa chọn dịch vụ bằng DI mà không dùng điều kiện toàn cục khắp mã nguồn ra sao?
Nếu một Hosted Service cần xử lý dữ liệu bằng DbContext, bạn sẽ tạo scope riêng cho từng lần xử lý và giải phóng tài nguyên theo vòng đời như thế nào?
Đối với dịch vụ được đăng ký qua factory, bạn sẽ xác định trách nhiệm dispose của container khi đối tượng được tạo bên ngoài hay bên trong DI như thế nào?
Khi khởi tạo ứng dụng thất bại vì dependency cycle, bạn sẽ lần theo đồ thị phụ thuộc và phân tách trách nhiệm để loại vòng tham chiếu như thế nào?
Nếu một hàm xử lý tạo kết nối cơ sở dữ liệu mới cho mỗi thao tác và không giải phóng, bạn sẽ đo nguồn cạn kết nối và tích hợp resource management vào DI ra sao?
Khi cùng dịch vụ có trạng thái theo người dùng nhưng bị đăng ký Singleton, bạn sẽ phát hiện rò dữ liệu giữa request và chọn nơi giữ trạng thái phù hợp như thế nào?
Đối với middleware cần constructor injection, bạn sẽ phân biệt dependency được tạo khi pipeline khởi tạo với dependency cần lấy theo từng request như thế nào?
Khi một lớp dịch vụ yêu cầu HttpContext nhưng được gọi cả từ request và background worker, bạn sẽ thiết kế ranh giới truyền thông tin request sao cho không phụ thuộc ambient context ra sao?
Nếu một dịch vụ lưu trữ tệp được mock trong test nhưng chạy thật trên production, bạn sẽ thiết kế interface và đăng ký theo môi trường để kiểm thử hợp đồng như thế nào?
Khi ứng dụng phải khởi động hàng loạt Hosted Services, bạn sẽ xác định ảnh hưởng của tác vụ khởi tạo dài tới startup và cách báo trạng thái sẵn sàng phục vụ ra sao?
Trong ASP.NET Core, bạn sẽ mô tả thứ tự nạp cấu hình từ JSON, environment variables và command-line, rồi kiểm tra giá trị cuối theo môi trường như thế nào?
Nếu cấu hình môi trường production bị ghi đè bởi biến môi trường đặt sai trong container, bạn sẽ chẩn đoán nguồn cấu hình mà không in mật khẩu ra log như thế nào?
Khi một tùy chọn cấu hình bắt buộc thiếu lúc triển khai, bạn sẽ xác thực options ở giai đoạn startup để phát hiện lỗi trước khi nhận request như thế nào?
Đối với cấu hình có thể thay đổi trong lúc chạy, bạn sẽ phân biệt IOptions, IOptionsSnapshot và IOptionsMonitor theo lifetime cùng yêu cầu cập nhật như thế nào?
Nếu ứng dụng lưu chuỗi kết nối production trong tệp cấu hình được commit công khai, bạn sẽ thiết kế cách quản lý secrets theo môi trường và quay vòng thông tin xác thực như thế nào?
Khi cấu hình có danh sách endpoint của dịch vụ ngoài, bạn sẽ xử lý giá trị mặc định, URL không hợp lệ và chính sách kiểm tra lúc khởi động như thế nào?
Trong hệ thống nhiều môi trường, bạn sẽ tránh dùng tên môi trường làm cơ chế bảo mật duy nhất và kiểm tra những cờ bật tính năng nguy hiểm ra sao?
Nếu developer secrets hoạt động trên máy cá nhân nhưng deploy Linux không có giá trị tương ứng, bạn sẽ xác định nguồn secret runtime và chính sách cấu hình ứng dụng như thế nào?
Đối với các deployment slot có cấu hình khác nhau, bạn sẽ tổ chức cấu hình bất biến theo artifact và cấu hình phụ thuộc môi trường để tránh tạo lại image như thế nào?
Khi cấu hình log level quá chi tiết trong production làm tăng chi phí và lộ dữ liệu, bạn sẽ giới hạn category, field và cơ chế thay đổi mức log như thế nào?
Nếu cùng một exception bị ghi log tại middleware, controller và repository, bạn sẽ định nghĩa điểm ghi log có ngữ cảnh đầy đủ và tránh báo lỗi trùng như thế nào?
Khi hệ thống cần tra một request qua gateway và nhiều dịch vụ ASP.NET Core, bạn sẽ gắn correlation hoặc trace context vào log và lời gọi downstream như thế nào?
Đối với hoạt động bất đồng bộ qua nhiều task, bạn sẽ dùng distributed tracing và Activity để theo dõi span cùng mối quan hệ giữa các bước như thế nào?
Nếu metric request duration có nhãn gồm user ID hoặc URL cụ thể của mỗi tài nguyên, bạn sẽ phân tích rủi ro cardinality và cách chọn nhãn tổng hợp ra sao?
Khi chỉ số lỗi HTTP tăng nhưng CPU và RAM bình thường, bạn sẽ phân chia điều tra theo status code, endpoint, dependency và phiên bản triển khai như thế nào?
Đối với exception chỉ xảy ra trên production, bạn sẽ cấu hình trang lỗi an toàn cho người dùng và log chẩn đoán đủ thông tin cho đội kỹ thuật như thế nào?
Nếu hệ thống trả 200 cho request thất bại nghiệp vụ nhưng vẫn ghi lỗi trong log, bạn sẽ xác định hợp đồng status code và metric để tránh giấu lỗi khỏi monitoring như thế nào?
Khi cần đánh giá startup và readiness của ứng dụng phụ thuộc database, bạn sẽ phân biệt liveness với readiness và điều kiện nào nên khiến load balancer ngừng gửi request ra sao?
Nếu background queue liên tục đầy nhưng HTTP response vẫn nhanh, bạn sẽ bổ sung chỉ số queue length, processing lag và tỷ lệ thất bại để phát hiện vấn đề như thế nào?
Đối với request từ người dùng bị ngắt giữa chừng, bạn sẽ phân biệt sự kiện hủy hợp lệ với exception do server để tránh làm nhiễu tỷ lệ lỗi như thế nào?
Khi ứng dụng có nhiều instance phục vụ cùng một endpoint, bạn sẽ thiết kế log và trace với mã instance và version để điều tra lỗi chỉ xảy ra trên một node như thế nào?
Nếu một endpoint có latency p99 cao nhưng p50 thấp, bạn sẽ phân tích ảnh hưởng của contention, GC, truy cập mạng và cold start thay vì chỉ xem trung bình ra sao?
Trong một API kiểm tra quyền theo cookie, bạn sẽ phân biệt authentication và authorization và xác định nơi áp chính sách endpoint như thế nào?
Khi một endpoint có thuộc tính yêu cầu quyền nhưng lại truy cập được không đăng nhập, bạn sẽ kiểm tra middleware authorization, metadata endpoint và chính sách mặc định ra sao?
Nếu ứng dụng dùng cookie đăng nhập cho form có thể thay đổi dữ liệu, bạn sẽ đánh giá nguy cơ CSRF và vị trí cần dùng antiforgery protection như thế nào?
Đối với API dùng bearer token, bạn sẽ kiểm tra issuer, audience, thời hạn và chữ ký thay vì chỉ đọc claim trong token như thế nào?
Khi một trang Razor hoặc HTML hiển thị chuỗi người dùng cung cấp, bạn sẽ xác định chỗ cần output encoding để hạn chế XSS như thế nào?
Nếu CORS đã bật nhưng attacker vẫn có thể gửi request từ môi trường không phải trình duyệt, bạn sẽ giải thích vì sao CORS không thay thế cơ chế xác thực và phân quyền như thế nào?
Đối với ứng dụng sau reverse proxy, bạn sẽ cấu hình danh sách proxy tin cậy trước khi nhận forwarded headers để tránh client giả mạo scheme hoặc IP như thế nào?
Khi triển khai HTTPS qua load balancer, bạn sẽ phân tích vai trò HSTS, HTTPS redirect và cookie Secure trong kiến trúc chấm dứt TLS ở proxy ra sao?
Nếu hệ thống tạo URL tuyệt đối theo Host header do client gửi, bạn sẽ đánh giá rủi ro host header injection và cách kiểm soát host hợp lệ như thế nào?
Trong API có rate limiting theo danh tính, bạn sẽ xác định khóa phân vùng đáng tin cậy để tránh mọi người dùng sau một proxy bị tính chung hoặc bị giả mạo ra sao?
Khi người dùng tải file từ đường dẫn có thể đoán được, bạn sẽ thiết kế kiểm tra quyền truy cập từng tài nguyên thay vì chỉ bảo vệ endpoint đăng nhập ra sao?
Đối với ứng dụng đa tenant, bạn sẽ bảo đảm dữ liệu truy xuất được lọc bằng tenant context đáng tin cậy và không chỉ dựa vào mã tenant do client gửi ra sao?
Nếu upstream API thường xuyên chậm, bạn sẽ chọn timeout, retry có giới hạn và cancellation đúng cách để tránh khuếch đại tải khi nhiều request cùng thất bại như thế nào?
Khi một endpoint gọi HTTP API bên ngoài ở mỗi request, bạn sẽ sử dụng HttpClientFactory và chính sách vòng đời handler để tránh cạn socket hoặc DNS cũ như thế nào?
Đối với response có thể cache, bạn sẽ phân biệt HTTP caching theo header, output caching của server và tình huống dữ liệu người dùng không được chia sẻ ra sao?
Khi cache dữ liệu theo ID tài nguyên nhưng quyền xem thay đổi theo người dùng, bạn sẽ thiết kế cache key và vùng cache để không làm lộ nội dung riêng tư như thế nào?
Nếu một endpoint gửi nội dung nén cho response nhỏ nhưng CPU tăng mạnh, bạn sẽ đánh giá điều kiện kích hoạt compression và trade-off CPU so với băng thông như thế nào?
Trong API có nhiều request dùng cùng một dữ liệu tham chiếu, bạn sẽ đánh giá lợi ích của cache và cơ chế vô hiệu hóa khi cấu hình hoặc dữ liệu cập nhật như thế nào?
Khi nhiều instance ASP.NET Core cùng phát hành cookie auth, bạn sẽ kiểm tra khả năng chia sẻ Data Protection keys để request chuyển instance vẫn giải mã được cookie ra sao?
Nếu người dùng có phiên đăng nhập bị mất sau khi container được tạo lại, bạn sẽ kiểm tra cách lưu key ring và cấu hình session hoặc cookie như thế nào?
Đối với request tạo giao dịch không được lặp, bạn sẽ phân biệt retry an toàn ở transport với yêu cầu idempotency ở nghiệp vụ như thế nào?
Khi kết nối cơ sở dữ liệu bị giới hạn và lưu lượng tăng đột biến, bạn sẽ đánh giá thời gian giữ connection, pooling và các điểm blocking trong pipeline như thế nào?
Nếu ứng dụng sử dụng session state nội bộ trên một instance nhưng load balancer phân phối ngẫu nhiên, bạn sẽ kiểm tra ảnh hưởng của sticky sessions và distributed session storage ra sao?
Trong hệ thống dùng background queue trong bộ nhớ, bạn sẽ phân tích điều gì xảy ra khi instance bị restart và khi nào nên chuyển công việc sang hàng đợi bền vững như thế nào?
Đối với shutdown theo tín hiệu từ Kubernetes hoặc systemd, bạn sẽ xử lý cancellation của Hosted Services và chờ request đang chạy để ngừng an toàn như thế nào?
Khi triển khai trên IIS, bạn sẽ phân biệt hosting in-process với out-of-process và vai trò của ASP.NET Core Module trong việc chuyển request như thế nào?
Nếu ứng dụng chạy trong IIS nhưng cấu hình environment variables khác với terminal phát triển, bạn sẽ truy nguồn cấu hình của application pool và quy trình khởi động ra sao?
Trên Linux dùng systemd quản lý ứng dụng, bạn sẽ cấu hình restart policy, working directory và environment mà không lưu mật khẩu trực tiếp vào unit file như thế nào?
Khi Kestrel đặt sau Nginx trên Linux, bạn sẽ kiểm tra upstream port, forwarded headers, timeout và giới hạn body để nhất quán với cấu hình ứng dụng ra sao?
Đối với container ASP.NET Core, bạn sẽ xác định cổng lắng nghe bên trong, port mapping bên ngoài và sự khác nhau giữa bind localhost với mọi interface như thế nào?
Nếu container chạy dưới người dùng không có quyền root, bạn sẽ chuẩn bị quyền đọc cấu hình, ghi tệp tạm và dùng cổng phù hợp để ứng dụng khởi động như thế nào?
Khi Docker image dùng SDK đầy đủ cho production thay vì runtime image, bạn sẽ đánh giá dung lượng, bề mặt tấn công và cấu trúc multi-stage build ra sao?
Trong pipeline phát hành, bạn sẽ xác định cách ghim phiên bản .NET runtime và thực hiện kiểm tra tương thích giữa runtime được build với runtime image như thế nào?
Nếu cùng image được triển khai ở staging và production, bạn sẽ quản lý biến môi trường, secret và certificate để không cần build lại mã ứng dụng như thế nào?
Đối với ứng dụng chứa file upload vào filesystem container, bạn sẽ giải thích nguy cơ mất dữ liệu khi container thay thế và lựa chọn lưu trữ bền vững ra sao?
Khi một container bị health probe đánh dấu lỗi trong giai đoạn khởi động chậm, bạn sẽ phân biệt startup, liveness và readiness probe để tránh restart không cần thiết như thế nào?
Đối với rolling deployment có nhiều phiên bản API cùng hoạt động, bạn sẽ xác định điều kiện tương thích schema database và xử lý request đang chạy khi phiên bản cũ rời cụm ra sao?
Nếu load balancer nhận 502 ngay sau khi rollout, bạn sẽ điều tra listener Kestrel, port, readiness và thời điểm tiến trình thoát bằng bằng chứng nào?
Khi ứng dụng ASP.NET Core phục vụ tệp tĩnh sau CDN, bạn sẽ thiết kế cache headers và cơ chế đổi URL theo phiên bản asset để tránh client giữ tài nguyên cũ ra sao?
Trong ứng dụng có log từ nhiều container, bạn sẽ chuẩn hóa output ra stdout, metadata của instance và cơ chế thu gom thay vì ghi file log chỉ nằm trong container như thế nào?
Nếu một yêu cầu API timeout khi proxy đặt giới hạn ngắn hơn xử lý trong app, bạn sẽ xác định timeout của từng tầng và hậu quả của request vẫn tiếp tục chạy ra sao?
Khi triển khai sang Linux từ Windows, bạn sẽ kiểm tra độ nhạy chữ hoa chữ thường trong đường dẫn tệp, thư mục làm việc và cấu hình certificate ra sao?
Đối với ứng dụng dùng đường dẫn tương đối khi đọc file, bạn sẽ phân biệt content root, web root và working directory để tránh lỗi chỉ xuất hiện khi chạy bằng service ra sao?
Khi deployment cần mở rộng từ một lên nhiều instance, bạn sẽ rà soát những trạng thái lưu trong RAM, file cục bộ và khóa bảo vệ dữ liệu có thể gây sai lệch như thế nào?
Nếu ứng dụng cần giới hạn CPU và RAM trong container, bạn sẽ quan sát GC, thread pool và connection concurrency để giải thích hiệu năng khác môi trường máy chủ vật lý ra sao?
Trong ứng dụng dùng WebApplicationFactory để kiểm thử tích hợp, bạn sẽ thay dependency ngoài, cấu hình môi trường và cơ sở dữ liệu test mà không tác động production như thế nào?
Khi một unit test controller thành công nhưng request thực trả 404, bạn sẽ thiết kế integration test để kiểm tra cả middleware, route mapping và host cấu hình thực tế như thế nào?
Nếu endpoint bị bảo vệ phân quyền, bạn sẽ kiểm thử cả request không đăng nhập, user thiếu quyền và user hợp lệ mà không phụ thuộc dịch vụ định danh thật ra sao?
Đối với middleware tùy chỉnh có thể short-circuit request, bạn sẽ thiết kế test xác minh không gọi downstream và response được tạo đúng trường hợp ra sao?
Khi ứng dụng nhận file upload, bạn sẽ tổ chức các ca kiểm thử về kích thước vượt ngưỡng, MIME khai báo sai, tệp trống và lỗi lưu trữ như thế nào?
Nếu API hoạt động đúng với JSON bình thường nhưng lỗi khi nhận chuỗi Unicode hoặc dữ liệu thiếu trường, bạn sẽ thiết kế test về binding và validation như thế nào?
Khi kiểm thử đồng thời nhiều request, bạn sẽ phát hiện dịch vụ Singleton có trạng thái không an toàn bằng test tải và dữ liệu đối chiếu như thế nào?
Đối với một ứng dụng gọi API bên ngoài, bạn sẽ mô phỏng timeout, response lỗi và hủy request để kiểm chứng hành vi retry cùng log của endpoint ra sao?
Nếu một bài test tích hợp qua HTTP phụ thuộc thứ tự chạy vì database dùng chung, bạn sẽ cô lập dữ liệu, transaction hoặc fixture để bảo đảm kết quả ổn định như thế nào?
Khi một yêu cầu POST tạo tài nguyên đã thành công nhưng client gửi lại vì mất mạng, bạn sẽ thiết kế integration test cho tính idempotent và trạng thái dữ liệu sau hai request ra sao?
Đối với test so cấu hình staging và production, bạn sẽ xác minh các endpoint health, CORS, HTTPS redirect và mức hiển thị lỗi mà không cần secret production ra sao?
Khi benchmark cho thấy throughput cao nhưng độ trễ p99 tăng mạnh lúc tải đỉnh, bạn sẽ xây kịch bản tải, thu trace và phân tích thread pool trước khi tối ưu như thế nào?
Nếu ứng dụng sử dụng SQLite khi test nhưng SQL Server ở production, bạn sẽ xác định giới hạn của test provider và bổ sung kiểm thử nào để bắt khác biệt truy vấn ra sao?
Trong quy trình CI, bạn sẽ tổ chức test unit, test integration, kiểm tra bảo mật dependency và build publish sao cho lỗi bị phát hiện trước khi đóng gói như thế nào?
Khi ứng dụng chạy đúng trong Development nhưng trả lỗi sau publish trimming hoặc AOT, bạn sẽ kiểm tra các thành phần dùng reflection và tương thích publish mode như thế nào?
Đối với hoạt động ứng dụng liên tục, bạn sẽ thiết lập tiêu chí nghiệm thu gồm request success rate, p95/p99, error logs, readiness và khả năng rollback deployment ra sao?
