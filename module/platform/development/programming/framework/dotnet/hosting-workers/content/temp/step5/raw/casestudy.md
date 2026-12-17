Một ứng dụng đồng bộ danh mục chạy bằng Generic Host trên máy chủ Linux chỉ hoạt động khi có HTTP request dù được thiết kế là dịch vụ nền; hãy xác định cách tổ chức host, đăng ký worker và kiểm tra tác vụ bắt đầu khi tiến trình khởi động.
Một nhóm chuyển tiện ích console chạy một lần thành worker hoạt động liên tục, nhưng chương trình kết thúc ngay sau khi cấu hình dịch vụ; hãy phân tích vòng đời host và điều kiện giữ tiến trình hoạt động.
Một dịch vụ nhập dữ liệu cần thực hiện bước kiểm tra cấu hình, làm nóng cache và sau đó mới nhận công việc; hãy thiết kế ranh giới giữa startup bắt buộc và vòng lặp xử lý của BackgroundService.
Một tiến trình chạy nhiều HostedService nhưng một dịch vụ kết nối mạng chờ vô hạn trong StartAsync khiến các dịch vụ còn lại không khởi động; hãy xây dựng giới hạn thời gian và phương án khởi động an toàn.
Một hệ thống có worker xử lý thanh toán và worker thu thập báo cáo trong cùng Generic Host, nhưng một worker lỗi khiến toàn tiến trình dừng; hãy xác định chính sách lỗi và mức cô lập phù hợp.
Một doanh nghiệp muốn chạy cùng mã worker như console khi phát triển, Windows Service trong văn phòng và systemd trên Linux; hãy thiết kế cách tách logic nghiệp vụ khỏi cơ chế quản lý vòng đời.
Một ứng dụng nền cần biết thời điểm host đã khởi động hoàn tất để gửi tín hiệu sẵn sàng, nhưng hiện phát tín hiệu ngay trong constructor service; hãy xác định sự kiện vòng đời host và điều kiện readiness.
Một worker khởi động trước khi cơ sở dữ liệu sẵn sàng, liên tục lỗi và bị hệ thống quản lý tiến trình khởi động lại; hãy thiết kế cách phân biệt phụ thuộc tạm thời chưa sẵn sàng với lỗi cấu hình không thể phục hồi.
Một ứng dụng có nhiều worker và cần một quy trình đóng kết nối dùng chung khi host dừng, nhưng mỗi worker tự đóng tài nguyên ngay khi nhận tín hiệu; hãy tổ chức thứ tự dừng và sở hữu tài nguyên.
Một nhà phát triển đặt logic chạy dài trong constructor của BackgroundService nên cấu hình DI mất nhiều phút và không ghi log đúng; hãy xác định nơi chuyển logic và cách đo thời gian startup.
Một host chạy dịch vụ tính lịch hàng đêm nhưng môi trường container bị restart mỗi ngày, dẫn tới bỏ lỡ đợt xử lý; hãy thiết kế cơ chế theo dõi mốc thực thi bền vững thay vì dựa vào thời gian sống của process.
Một tiện ích xử lý file được chuyển thành Generic Host nhưng vẫn gọi Environment.Exit khi gặp một file lỗi, khiến công việc khác bị bỏ dở; hãy xây dựng quy tắc báo lỗi cục bộ và điều phối dừng host.
Một nhóm phát hiện host được cấu hình shutdown timeout ngắn hơn thời gian hoàn thành công việc đang chạy; hãy xác định cách đặt giới hạn và phân loại công việc có thể hoàn tất hoặc cần tiếp tục lần sau.
Một ứng dụng nền sử dụng nhiều môi trường và đường dẫn tương đối đến file cấu hình, nhưng khi chạy dưới Windows Service lại đọc nhầm thư mục; hãy thiết kế cách quản lý content root và đường dẫn ổn định.
Một worker cần chạy thêm thao tác một lần trước khi bắt đầu vòng lặp nhưng không được phép chặn tất cả HostedService khác; hãy thiết kế cách báo trạng thái khởi tạo và phân tách trách nhiệm startup.
Một BackgroundService xử lý dữ liệu theo ngày nhưng tự sử dụng DateTime.Now trên nhiều máy chủ có múi giờ khác nhau; hãy xác định mốc thời gian nghiệp vụ và cách tiêm nguồn thời gian để kiểm thử.
Một dịch vụ nền cần tạo DbContext riêng cho mỗi thông điệp nhưng bị đăng ký Singleton cùng với DbContext Scoped; hãy phân tích lỗi lifetime và thiết kế tạo scope cho từng công việc.
Một worker tạo IServiceScope một lần lúc khởi động rồi dùng suốt nhiều ngày, khiến DbContext theo dõi hàng triệu entity; hãy xác định vòng đời scope phù hợp và cách đo mức tăng bộ nhớ.
Một ứng dụng đăng ký repository Transient nhưng repository giữ kết nối lâu và được một singleton worker giữ vĩnh viễn; hãy đánh giá tác động thực tế của lifetime và cách giải phóng tài nguyên.
Một nhà phát triển inject HttpContextAccessor vào worker để lấy người dùng hiện tại, nhưng tác vụ chạy ngoài HTTP request nên không có context; hãy thiết kế cách truyền danh tính công việc qua payload.
Một hệ thống có nhiều implementation xử lý dữ liệu theo loại tệp, nhưng worker tạo đối tượng bằng switch và new trực tiếp nên khó kiểm thử; hãy xây dựng mô hình đăng ký và chọn strategy qua DI.
Một dịch vụ giữ cache cấu hình trong Singleton nhưng giá trị phụ thuộc từng tenant, khiến dữ liệu tenant trước bị dùng cho tenant sau; hãy xác định phạm vi cache và khóa định danh an toàn.
Một worker inject một service ghi log tự tạo vào nhiều handler, nhưng service giữ danh sách kết quả trong bộ nhớ không đồng bộ; hãy phân tích yêu cầu thread safety khi tăng số tác vụ song song.
Một ứng dụng tạo IServiceScope trong mỗi vòng lặp nhưng không Dispose khi nhánh xử lý ném exception; hãy thiết kế quản lý scope bảo đảm giải phóng tài nguyên.
Một worker tạo scope cho công việc rồi khởi chạy nhiều task con, sau đó thoát khỏi scope trước khi các task hoàn tất; hãy xác định cách quản lý thời gian sống của dependency theo các task con.
Một dịch vụ nền mở stream đọc file trong scope của từng công việc, nhưng một callback bất đồng bộ tiếp tục đọc sau khi scope đã đóng; hãy thiết kế cơ chế chờ và quyền sở hữu tài nguyên.
Một ứng dụng dùng singleton service làm bộ đếm tiến độ nhưng cập nhật bằng toán tử tăng thông thường từ nhiều worker; hãy kiểm tra race condition và lựa chọn thao tác nguyên tử phù hợp.
Một hệ thống đăng ký hai HostedService cần dùng chung state nhưng mỗi service tự tạo instance cùng loại, gây báo cáo tiến độ không nhất quán; hãy tổ chức đăng ký một nguồn sự thật trong DI container.
Một worker quản lý bộ xử lý theo loại thông điệp và muốn tạo handler mới trên mỗi lần nhận; hãy lựa chọn factory hoặc scope và kiểm tra khả năng giữ trạng thái giữa các lần chạy.
Một ứng dụng có thư viện tích hợp bên ngoài cung cấp service Singleton không an toàn khi gọi đồng thời; hãy phân tích cách giới hạn truy cập hoặc thay implementation để duy trì tính đúng đắn.
Một worker được tạo từ factory thủ công ngoài Generic Host nên không nhận cấu hình và logging nhất quán với các dịch vụ còn lại; hãy xác định cách đăng ký và giải phóng thành phần bằng DI.
Một hệ thống dùng named HttpClient cho nhiều nguồn dữ liệu nhưng mỗi worker vẫn tự new HttpClient rồi cấu hình proxy khác nhau; hãy thiết kế typed hoặc named client và chính sách kết nối.
Một dịch vụ giữ dependency IDisposable trong trường tĩnh để dùng lại sau khi host dừng; hãy xác định rủi ro và cách đồng bộ dispose với vòng đời ứng dụng.
Một worker dùng các service Scoped trong Parallel.ForEachAsync nhưng truyền chung cùng một DbContext cho mọi phần tử; hãy xác định ranh giới scope và kiểm soát concurrency để tránh dùng chung DbContext.
Một ứng dụng lưu token dịch vụ trong cấu hình JSON được commit vào repository, và worker log cả cấu hình khi khởi động; hãy thiết kế cách cung cấp secret và chỉ log thông tin cấu hình không nhạy cảm.
Một hệ thống nhận endpoint của dịch vụ ngoài từ appsettings, nhưng production dùng biến môi trường ghi đè sai dẫn đến gửi dữ liệu về sandbox; hãy xây dựng bước xác thực cấu hình và xác nhận môi trường đích.
Một worker phụ thuộc section cấu hình BatchSettings, nhưng giới hạn concurrency bị bỏ trống nên hệ thống chạy hàng nghìn task; hãy thiết kế validation cho options lúc khởi động và giá trị mặc định có kiểm soát.
Một ứng dụng dùng IOptionsSnapshot trong singleton BackgroundService để mong thấy cấu hình mới mỗi giờ; hãy phân tích khác biệt về lifetime với IOptionsMonitor và cách chọn cơ chế phù hợp.
Một dịch vụ đổi giới hạn đồng thời bằng IOptionsMonitor trong lúc đang có nhiều công việc chạy, dẫn đến số tác vụ active vượt giới hạn mới; hãy thiết kế phương án áp dụng cấu hình runtime an toàn.
Một worker lắng nghe OnChange của options nhưng không giải phóng subscription khi dừng, khiến callback gọi vào đối tượng đã hủy; hãy xác định trách nhiệm hủy đăng ký và kiểm thử vòng đời.
Một hệ thống có nhiều nguồn nhận dữ liệu và mỗi nguồn cần timeout khác nhau, nhưng chỉ có một giá trị cấu hình chung; hãy thiết kế named options và quy trình xác thực cho từng nguồn.
Một cấu hình interval được nhập là số âm hoặc quá nhỏ khiến PeriodicTimer hoạt động sai hay tải CPU tăng; hãy xây dựng ràng buộc và xử lý khi cấu hình không hợp lệ.
Một host tải nhiều tệp cấu hình theo môi trường, nhưng tệp tùy chọn ghi đè một phần danh sách khiến cấu hình cuối khó đoán; hãy xây dựng cách kiểm tra giá trị hiệu lực và công bố nguồn thay đổi.
Một worker đang đọc cấu hình theo từng thao tác và thấy các trường từ hai phiên bản khác nhau do reload giữa chừng; hãy thiết kế cách chụp snapshot cấu hình nhất quán cho mỗi job.
Một hệ thống quản lý dữ liệu khách hàng cần thay khóa xác thực khi đang chạy, nhưng client lâu sống vẫn dùng khóa cũ; hãy phân biệt thay secret an toàn với thay đổi options và vòng đời kết nối.
Một dịch vụ chạy nhiều instance nhưng một instance vô tình dùng định danh môi trường production khác các instance còn lại; hãy thiết kế log khởi động và health signal để phát hiện lệch cấu hình.
Một worker cho phép bật tắt nguồn dữ liệu bằng feature flag trong runtime, nhưng khi tắt nguồn vẫn còn công việc cũ đang xử lý; hãy thiết kế ranh giới nhận việc mới và kết thúc việc tồn đọng.
Một ứng dụng ghi lại toàn bộ giá trị options trong một log lỗi khi validation thất bại, gồm cả thông tin xác thực; hãy xác định quy tắc redaction nhưng vẫn giữ đủ ngữ cảnh chẩn đoán.
Một batch worker nạp dữ liệu cấu hình rất lớn vào bộ nhớ ở mỗi lần lặp, dù cấu hình chỉ thay vài lần mỗi ngày; hãy đánh giá cơ chế cache, reload và đo chi phí.
Một ứng dụng sử dụng IValidateOptions để kiểm tra liên hệ giữa kích thước batch và độ song song, nhưng chỉ xác thực từng trường riêng; hãy thiết kế các bất biến cấu hình kết hợp.
Một worker được thêm vào DI nhưng ExecuteAsync ném exception ngay trước lần await đầu, làm host không sẵn sàng; hãy thiết kế kiểm tra khởi động và thông báo lỗi rõ nguyên nhân.
Một dịch vụ dùng StartAsync để tải toàn bộ dữ liệu lịch sử trong nhiều giờ, gây chặn startup, dù dữ liệu có thể tải dần; hãy đề xuất tách tác vụ nền và tín hiệu readiness theo mức hoàn thiện.
Một BackgroundService override ExecuteAsync nhưng vòng lặp không chờ bất kỳ tác vụ bất đồng bộ nào, khiến một lõi CPU chạy 100%; hãy xác định cơ chế chờ theo sự kiện hoặc timer.
Một ứng dụng dùng Task.Delay theo chu kỳ nhưng tính thời gian chờ sau khi xử lý xong, khiến tác vụ chạy lệch ngày càng xa lịch định trước; hãy thiết kế cách đo và bù trôi lịch.
Một worker dùng PeriodicTimer mỗi phút để đồng bộ đơn hàng, nhưng một lần đồng bộ kéo dài ba phút; hãy xác định ngữ nghĩa tick bỏ lỡ và chính sách chống chạy chồng.
Một tác vụ chạy lúc nửa đêm theo giờ địa phương nhưng đêm chuyển giờ mùa hè có thời điểm lặp hoặc thiếu; hãy thiết kế phép tính lịch với time zone và quy tắc lần chạy đặc biệt.
Một hệ thống lên lịch mỗi giờ nhưng nhiều instance cùng chạy, khiến mỗi báo cáo được gửi nhiều lần; hãy thiết kế điều phối phân tán hoặc phân vùng công việc để tránh trùng.
Một dịch vụ cần thực hiện một tác vụ đúng đầu tháng nhưng host có thể tắt vào thời điểm đó; hãy xây dựng cơ chế lưu watermark và chạy bù khi trở lại.
Một worker quét bảng công việc đang chờ cứ mỗi giây, gây tải database cao ngay cả khi không có việc; hãy đánh giá cơ chế thông báo, backoff hoặc polling thích ứng.
Một batch xử lý báo cáo được lên lịch thứ hai hằng tuần, nhưng lần chạy trước vẫn chưa hoàn tất khi đến kỳ mới; hãy thiết kế chính sách skip, queue hoặc overlap có điều kiện.
Một chương trình đồng bộ nhận tín hiệu thủ công và tín hiệu từ timer cùng lúc, khiến một nguồn dữ liệu được xử lý hai lần; hãy thiết kế điều phối chung và định danh lần chạy.
Một ứng dụng lên lịch công việc trên nhiều vùng thời gian nhưng lưu lịch bằng giờ UTC cố định, khiến lịch địa phương lệch theo mùa; hãy thiết kế cách lưu định nghĩa lịch và tính lần chạy tiếp theo.
Một worker xử lý các file mới mỗi phút nhưng các file còn đang được ghi đã bị đọc sớm và tạo dữ liệu lỗi; hãy xây dựng điều kiện đánh dấu file sẵn sàng và giới hạn chờ.
Một hệ thống đồng bộ kho dùng các job có thời gian thực hiện rất khác nhau, trong đó job lớn gây đói job nhỏ khi chạy tuần tự; hãy thiết kế lịch và chỉ số công bằng.
Một service dùng Task.Run bọc thao tác I/O bất đồng bộ trong mọi vòng lặp để tăng tốc nhưng lại tiêu tốn nhiều thread pool; hãy đánh giá cách sử dụng async trực tiếp và đo khác biệt.
Một ứng dụng xử lý 50 nghìn thông điệp và tạo đồng thời một Task cho mỗi thông điệp, làm hết bộ nhớ trước khi hoàn thành; hãy thiết kế giới hạn số job in-flight và chiến lược đọc theo luồng.
Một worker dùng SemaphoreSlim để chặn concurrency ở mức mười nhưng quên release khi callback ném exception; hãy xác định cách bảo đảm semaphore luôn được trả lại.
Một dịch vụ tải dữ liệu từ ba API có giới hạn rate khác nhau nhưng dùng chung một mức song song; hãy thiết kế giới hạn riêng theo đích và điều phối công bằng.
Một job xử lý dữ liệu lớn gồm bước tải, giải mã và ghi database, mỗi bước có tài nguyên nghẽn khác nhau; hãy xây dựng pipeline nhiều giai đoạn với ngân sách concurrency riêng.
Một hệ thống có các tác vụ ưu tiên cao và thấp, nhưng sau đợt tải cao ưu tiên thấp không bao giờ được chạy; hãy thiết kế quy tắc ưu tiên có giới hạn đói công việc.
Một worker xử lý file theo từng khách hàng nhưng các file của cùng khách phải theo thứ tự, còn khách khác có thể song song; hãy xây dựng phương án phân vùng và khóa theo khóa nghiệp vụ.
Một batch chạy nhiều task con và dùng Task.WhenAll, chỉ một task lỗi nhưng log không thể xác định các task còn lại đã hoàn thành hay chưa; hãy thiết kế tập hợp kết quả và quản lý lỗi từng phần.
Một ứng dụng xử lý đồng thời nhiều đơn hàng và có bước cập nhật tổng doanh thu chung, khiến số liệu không nhất quán; hãy xác định nơi cần thao tác nguyên tử hoặc chuyển sang gom kết quả.
Một worker được giới hạn mười tác vụ nhưng mỗi tác vụ lại tạo thêm hàng trăm request downstream không giới hạn; hãy thiết kế ngân sách tổng thể cho lưu lượng ra ngoài.
Một ứng dụng cần tự giảm concurrency khi downstream trả lỗi quá tải, nhưng hiện tăng retry và concurrency cùng lúc; hãy đề xuất điều khiển thích ứng và tiêu chí đo phục hồi.
Một worker dùng Parallel.ForEachAsync với CancellationToken nhưng task nội bộ bỏ qua token, khiến dừng host vẫn còn nhiều tác vụ chạy; hãy thiết kế cách lan truyền hủy qua mọi tầng.
Một hệ thống có cả batch theo giờ và lệnh xử lý khẩn, nhưng khi batch đã chiếm hết worker thì lệnh khẩn chờ quá lâu; hãy thiết kế phân bổ năng lực dự trữ và mức ưu tiên.
Một dịch vụ xử lý hình ảnh có giới hạn CPU bốn lõi nhưng tính mức song song theo số request đầu vào, gây tranh chấp bộ nhớ; hãy thiết kế giới hạn theo tài nguyên và đo throughput.
Một quy trình đồng bộ tự động tạo nhiều task theo người dùng, nhưng các task ghi chung vào một List và đôi khi thiếu kết quả; hãy kiểm tra race condition và phương án gom kết quả bất biến.
Một worker thực hiện batch lớn rồi chỉ ghi tổng số thành công, che khuất những item lỗi; hãy thiết kế báo cáo kết quả theo đơn vị công việc và chính sách chạy lại.
Một hệ thống nhận yêu cầu qua HTTP rồi chuyển đến worker bằng Channel không giới hạn, khiến bộ nhớ tăng khi backend chậm; hãy thiết kế bounded channel và chính sách backpressure.
Một ứng dụng có bounded Channel và writer sử dụng WaitToWriteAsync, nhưng client đã timeout vẫn để lại dữ liệu chờ gửi; hãy xác định cách truyền cancellation và thu hồi công việc chưa chấp nhận.
Một dịch vụ nhận thông điệp quan trọng nhưng cấu hình Channel full mode là DropOldest, làm mất yêu cầu thanh toán mà không có cảnh báo; hãy lựa chọn chính sách đầy phù hợp và kiểm thử mất dữ liệu.
Một hệ thống muốn giữ thứ tự thông điệp theo tài khoản nhưng nhiều consumer đọc cùng Channel và xử lý song song, khiến kết quả đổi chỗ; hãy thiết kế ranh giới bảo đảm thứ tự theo tài khoản.
Một worker tạo nhiều producer ghi Channel khi host tắt, nhưng reader đã thoát nên writer chờ mãi; hãy thiết kế quy trình hoàn tất writer, dừng nhận mới và giải phóng các bên chờ.
Một pipeline đọc dữ liệu từ message broker vào Channel trong bộ nhớ, nhưng vừa ack broker đã mất điện trước khi xử lý; hãy xác định mốc xác nhận và chiến lược khôi phục thông điệp.
Một ứng dụng lưu queue hoàn toàn trong RAM nên mọi job chưa xử lý biến mất khi container restart; hãy phân loại công việc có thể mất và công việc cần hàng đợi bền vững.
Một worker lấy message từ broker nhưng thỉnh thoảng xử lý cùng message hai lần do redelivery; hãy thiết kế khóa idempotency và cách xác nhận kết quả nghiệp vụ.
Một hệ thống xử lý lệnh chuyển tiền có bước cập nhật database xong nhưng ack broker lỗi, khiến lần thử lại có nguy cơ trừ tiền lần hai; hãy xây dựng ranh giới transaction và kiểm tra trùng.
Một queue chứa thông điệp từ hai phiên bản schema cũ và mới khi rolling deployment, khiến consumer mới không giải mã được một phần dữ liệu; hãy thiết kế tương thích payload và nơi quyết định chuyển đổi.
Một message liên tục lỗi vì dữ liệu sai định dạng và bị đưa lại vào đầu queue, ngăn các message hợp lệ tiếp tục; hãy thiết kế dead-letter và giới hạn số lần thử.
Một hệ thống có queue dài đột biến nhưng dashboard chỉ hiển thị tốc độ consumer, không có số message tồn hay tuổi message; hãy xác định chỉ số áp lực đầu vào cần bổ sung.
Một ứng dụng cần tạm dừng nhận message mới để triển khai nhưng vẫn hoàn tất những message đang chạy; hãy thiết kế trạng thái drain và điều kiện ngừng đọc queue.
Một worker tạo channel riêng cho mỗi tenant nhưng số tenant tăng lên hàng chục nghìn, gây tăng bộ nhớ và task chờ; hãy đánh giá giới hạn phân vùng và cơ chế phân phối công bằng.
Một hàng đợi chứa tác vụ thường và tác vụ khẩn, nhưng dùng chung cơ chế FIFO nên công việc khẩn bị chậm hàng giờ; hãy thiết kế cách ưu tiên mà không làm công việc thường bị bỏ đói.
Một hệ thống nhận webhook bùng nổ trong ít phút nhưng downstream xử lý cố định, khiến API trả HTTP 200 dù chưa ghi nhận được job; hãy thiết kế hợp đồng chấp nhận việc và tín hiệu quá tải.
Một worker đồng bộ đối tác gặp HTTP 429 và lập tức thử lại trong vòng lặp nóng, khiến đối tác khóa truy cập; hãy thiết kế backoff theo Retry-After và giới hạn số lần thử.
Một chương trình xử lý hóa đơn gặp lỗi timeout sau khi gửi request tạo hóa đơn, không biết hệ thống ngoài đã thực hiện hay chưa; hãy xác định cách phân loại kết quả không chắc chắn và chống gọi trùng.
Một dịch vụ sử dụng retry cho mọi exception, kể cả validation error và lỗi xác thực không thể phục hồi; hãy thiết kế phân loại lỗi tạm thời, lỗi dữ liệu và lỗi cấu hình.
Một worker có exponential backoff đồng loạt trên nhiều instance, khiến tất cả cùng thử lại vào một thời điểm và tiếp tục làm quá tải upstream; hãy thiết kế jitter và giới hạn retry đồng thời.
Một hệ thống xử lý 20 nghìn job mỗi ngày nhưng một job đặc biệt luôn lỗi và khiến toàn bộ BackgroundService kết thúc; hãy xác định ranh giới bắt lỗi của từng job và chính sách lỗi host.
Một tác vụ ghi dữ liệu theo hai bước, bước thứ nhất thành công nhưng bước thứ hai lỗi, và retry lại làm bước đầu ghi trùng; hãy thiết kế thao tác có thể tiếp tục hoặc hoàn tác an toàn.
Một ứng dụng đồng bộ API bên ngoài có circuit breaker mở liên tục vì gộp lỗi xác thực và lỗi máy chủ vào cùng bộ đếm; hãy phân loại tín hiệu mở mạch và phép thử phục hồi.
Một worker cần timeout mỗi lời gọi 5 giây nhưng đồng thời có timeout tổng cho cả job 30 giây; hãy thiết kế vòng đời cancellation token để không vượt thời hạn tổng.
Một ứng dụng gặp lỗi cơ sở dữ liệu khi giao dịch dài, nhưng log chỉ ghi exception sau cùng và mất dấu những retry trước đó; hãy xây dựng cấu trúc log lần thử, job ID và hậu quả cuối.
Một hệ thống cảnh báo lỗi gửi email mỗi lần job thất bại, khiến người vận hành nhận hàng nghìn email từ cùng một nguyên nhân; hãy thiết kế gom nhóm sự cố và ngưỡng cảnh báo.
Một worker phát hiện dữ liệu đầu vào có định dạng không được hỗ trợ, nhưng vẫn coi đó là lỗi hạ tầng và restart tiến trình; hãy xây dựng cơ chế từ chối thông điệp và ghi lý do có thể xử lý.
Một tác vụ xử lý file cần làm sạch tài nguyên trong finally nhưng logic cleanup cũng có thể ném exception và che mất lỗi gốc; hãy xác định chính sách ghi nhận cả hai lỗi và thứ tự giải phóng.
Một host cấu hình BackgroundServiceExceptionBehavior để dừng toàn bộ ứng dụng khi lỗi, nhưng một trong các worker chỉ xử lý nội dung phụ trợ; hãy đánh giá tác động và phương án cô lập hoặc phục hồi.
Một batch gửi hàng loạt email tới đối tác và gặp lỗi 503 ngắt quãng; hãy thiết kế chính sách retry có backoff, giới hạn thời gian và nhật ký kết quả theo từng người nhận.
Một dịch vụ làm mới cache khi lỗi thì vẫn tiếp tục phục vụ dữ liệu quá cũ vô thời hạn; hãy xây dựng quy tắc stale data, cảnh báo và khi nào phải đánh dấu không sẵn sàng.
Một worker bị huỷ khi host tắt nhưng catch tất cả exception rồi tiếp tục vòng lặp, khiến tiến trình không thoát; hãy phân biệt OperationCanceledException do hủy hợp lệ với lỗi tác vụ.
Một ứng dụng nhận SIGTERM khi rolling deploy và phải ngừng nhận job mới nhưng vẫn hoàn tất job hiện tại; hãy thiết kế thứ tự tín hiệu, ngừng intake, chờ và báo trạng thái drain.
Một worker xử lý batch có thể mất 15 phút, còn orchestrator chỉ cho 30 giây dừng; hãy thiết kế checkpoint có thể khôi phục và chính sách chuyển tiếp công việc.
Một dịch vụ đang ghi file xuất lớn thì bị yêu cầu dừng, nếu hủy ngay sẽ để lại tệp tưởng là hoàn chỉnh; hãy thiết kế ghi tệp tạm, commit nguyên tử và dọn dữ liệu dở dang.
Một ứng dụng dùng CancellationTokenSource riêng cho từng job nhưng không liên kết token của host, nên StopAsync chờ mãi; hãy xác định cách liên kết nguồn hủy và thiết lập hạn mức.
Một worker có nhiều task song song, StopAsync chỉ hủy vòng lặp chính và bỏ qua các task con đang chạy; hãy thiết kế cách lưu và await danh sách task đang xử lý trước khi rời host.
Một tiến trình nhận tín hiệu tắt hai lần khi deploy, lần đầu cho phép drain còn lần sau cần dừng nhanh; hãy xây dựng chính sách ngừng có giới hạn và tránh mất trạng thái quan trọng.
Một hệ thống giữ kết nối tới message broker trong singleton, nhưng worker đóng kết nối trước khi hoàn tất ack cuối khiến message bị phát lại; hãy thiết kế thứ tự dừng xử lý, xác nhận và đóng tài nguyên.
Một dịch vụ định kỳ đang chờ PeriodicTimer khi host dừng nhưng không có cancellation token nên thoát trễ; hãy xác định cách kết thúc vòng chờ và Dispose timer đúng.
Một worker gọi Task.Delay dài giữa hai lần chạy, khi nhận hủy phải dừng ngay nhưng hiện chờ hết delay; hãy thiết kế cơ chế chờ có token và kiểm thử thời gian shutdown.
Một ứng dụng tạo scope và ghi database ngay sau tín hiệu dừng, rồi process bị kill trước commit; hãy thiết kế kiểm tra ranh giới transaction và checkpoint có thể chạy lại.
Một dịch vụ có nhiều IHostedService cần dừng theo thứ tự để bảo đảm queue reader hoàn thành trước khi logger và exporter đóng; hãy phân tích phụ thuộc dừng và cách chứng minh không mất thông tin.
Một hệ thống ghi trạng thái job là Done trước khi sự kiện kết quả được phát ra, mất điện xảy ra giữa hai bước; hãy thiết kế ghi outbox hoặc một cơ chế bảo toàn sự kiện sau restart.
Một host chạy trên Windows Service và log lỗi vào file, nhưng StopAsync treo do không đóng kết nối socket; hãy xây dựng kịch bản tái hiện shutdown và cách nhận biết tài nguyên còn giữ.
Một tiến trình .NET chạy trong container bị OOM Kill mà không nhận StopAsync, khiến mọi giả định dọn dẹp khi shutdown thất bại; hãy thiết kế xử lý công việc có thể phục hồi khi bị kết thúc đột ngột.
Một worker ghi log từng record thành công làm dung lượng log tăng khổng lồ và giảm throughput; hãy thiết kế mức log, tổng hợp theo batch và cơ chế sampling.
Một ứng dụng nhiều job song song không ghi job ID trong log, khiến các dòng từ nhiều tác vụ bị xen kẽ khó truy vết; hãy thiết kế logging scope và correlation ID theo công việc.
Một dịch vụ nền ghi exception bằng cách nối chuỗi nên mất stack trace và không lọc được theo nguồn dữ liệu; hãy thiết kế structured logging và trường ngữ cảnh tối thiểu.
Một worker đưa địa chỉ email và token đầy đủ vào log để kiểm tra lỗi nghiệp vụ; hãy xây dựng quy tắc che thông tin nhạy cảm và quyền truy cập log khi chẩn đoán.
Một host cần đo thời gian xử lý, số job thành công, thất bại, tồn đọng và đang chạy nhưng chỉ có log văn bản; hãy thiết kế metric và ý nghĩa từng mẫu số.
Một chương trình gắn mã message ID vào nhãn metric cho từng request, khiến cardinality tăng không kiểm soát; hãy đề xuất cách dùng nhãn hữu hạn và chuyển ID sang trace hoặc log.
Một ứng dụng ghi thời gian xử lý trung bình 200 ms nhưng thỉnh thoảng job kéo dài 30 phút; hãy thiết kế báo cáo phân vị và giới hạn thời gian để phát hiện tail latency.
Một hệ thống xử lý công việc qua nhiều dịch vụ nhưng không liên kết trace giữa lúc nhận job và lúc gọi API ngoài; hãy thiết kế truyền context qua message và span xử lý.
Một worker định kỳ gặp memory leak sau vài ngày, còn kiểm thử local chỉ chạy vài phút; hãy xây dựng phương pháp đo heap, số object còn sống và biến thiên theo batch.
Một chương trình chạy qua đêm không có API health nhưng orchestrator cần biết đang hoạt động hay đã kẹt; hãy thiết kế heartbeat theo tiến độ thực và phân biệt liveness với readiness.
Một host có hai worker, một worker xử lý đúng và một worker chết lặng không còn tiêu thụ message, nhưng process vẫn healthy; hãy xây dựng kiểm tra sức khỏe cho từng pipeline.
Một hệ thống chỉ phát cảnh báo khi số job lỗi tăng, bỏ qua việc queue tăng liên tục trong khi chưa có job hoàn thành; hãy xác định chỉ số backlog và tuổi việc chờ cần quan sát.
Một worker có thể tiếp tục xử lý job cũ sau khi mất kết nối nguồn cấp việc, nhưng dashboard luôn ghi trạng thái khỏe; hãy thiết kế health signal phân biệt khả năng xử lý và khả năng tiếp nhận.
Một ứng dụng .NET dùng mức log Debug ở production khiến CPU và I/O tăng mạnh; hãy lập phép đo chi phí logging và chính sách bật chẩn đoán có thời hạn.
Một chương trình đồng bộ gửi log đến hệ thống trung tâm nhưng khi hệ thống log lỗi lại chặn luôn xử lý nghiệp vụ; hãy thiết kế đường xuất log không gây phụ thuộc cứng vào sink.
Một worker có bộ nhớ tăng dần vì lưu toàn bộ kết quả job trong collection singleton để phục vụ dashboard; hãy thiết kế cửa sổ giữ dữ liệu và phương án lưu trữ ngoài tiến trình.
Một dịch vụ chạy job theo lịch cần ghi lịch sử xử lý nhưng ghi log thành công không đủ làm bằng chứng công việc đã commit; hãy xác định dữ liệu trạng thái bền vững và cách đối soát.
Một nhóm phát triển chỉ kiểm thử handler đơn lẻ, bỏ qua việc host khởi động bằng cấu hình thật và DI đăng ký đầy đủ; hãy thiết kế integration test khởi động Generic Host trong môi trường cô lập.
Một worker phụ thuộc dịch vụ SMTP thật nên bài test thường thất bại khi mất mạng; hãy thiết kế thay dependency bằng fake và kiểm chứng tác động gửi thông báo.
Một ứng dụng chạy nhiều BackgroundService trong test, khiến bộ test không kết thúc vì vòng lặp chờ mãi; hãy thiết kế cách dùng CancellationToken và kiểm soát đồng hồ trong test.
Một chương trình chạy định kỳ một phút mỗi lần, nhưng cần kiểm thử lịch và nhánh retry mà không đợi thời gian thật; hãy thiết kế nguồn thời gian thay thế và kịch bản tick giả lập.
Một handler nhận cùng một message hai lần khi test mô phỏng broker redelivery; hãy xây dựng phép kiểm thử chứng minh side effect nghiệp vụ không bị nhân đôi.
Một worker dùng Channel bounded nhưng test chỉ kiểm tra khi hàng đợi rỗng; hãy thiết kế phép thử áp lực producer nhanh hơn consumer và xác minh tín hiệu backpressure.
Một ứng dụng mở mười task đồng thời trong test và có bug race hiếm gặp; hãy thiết kế stress test có kiểm soát, barrier đồng bộ và kiểm tra invariant kết quả.
Một hệ thống chạy file import trong transaction nhưng test thường sử dụng database in-memory nên bỏ sót hành vi khóa và rollback; hãy thiết kế integration test với hệ quản trị gần production.
Một BackgroundService chỉ lộ lỗi khi host dừng giữa lúc đang ghi file; hãy thiết kế kiểm thử hủy, shutdown timeout và khởi động lại để kiểm tra phục hồi.
Một chương trình phải thử trường hợp một HostedService lỗi tại startup mà không làm rò service đã tạo; hãy xây dựng phép kiểm tra rollback khởi tạo và dispose tài nguyên.
Một worker lấy cấu hình mới qua IOptionsMonitor, nhưng test không phát hiện việc handler cũ vẫn giữ giá trị trước reload; hãy thiết kế trường hợp đổi options giữa hai job và kiểm tra snapshot.
Một ứng dụng sử dụng scoped repository nhưng test thay bằng singleton fake nên không phát hiện lỗi lifetime khi chạy production; hãy thiết kế cách bật scope validation và xác nhận registration.
Một hệ thống lưu trạng thái job trước và sau mỗi bước, nhưng kiểm thử chỉ chạy luồng thành công; hãy xác định các điểm fault injection để chứng minh khả năng khôi phục.
Một service cần phát hành trên Windows và Linux, nhưng đường dẫn ghi file hard-code bằng dấu phân cách của Windows; hãy thiết kế kiểm thử tương thích và quy tắc dựng đường dẫn.
Một Generic Host chạy ổn khi chạy lệnh thủ công nhưng không được Windows Service Manager khởi động sau reboot; hãy kiểm tra cấu hình service, quyền tài khoản và thư mục làm việc.
Một worker chạy bằng systemd trên Linux, khi process crash không tự restart và log bị thất lạc; hãy thiết kế file service, restart policy và thu thập log theo vòng đời.
Một host chạy container nhưng chương trình chỉ ghi log vào file nội bộ, khiến nền tảng không thu thập được log; hãy thiết kế log đầu ra tiêu chuẩn và chiến lược lưu trữ tập trung.
Một ứng dụng xử lý queue chạy trong Kubernetes nhưng liveness probe phụ thuộc vào broker đang gián đoạn, khiến pod bị restart liên tục; hãy phân biệt liveness, readiness và xử lý gián đoạn.
Một deployment scale từ một lên năm replica khiến cả năm worker đồng thời chạy tác vụ tổng hợp cuối ngày, tạo báo cáo trùng; hãy thiết kế lock phân tán hoặc phân chia trách nhiệm.
Một worker có kết nối database và broker phải chờ secret được cấp lúc runtime, nhưng image chứa mật khẩu mặc định; hãy thiết kế cung cấp secret an toàn và validation bắt buộc khi startup.
Một ứng dụng chạy dưới container với giới hạn bộ nhớ thấp hơn máy dev và bị kill khi xử lý batch lớn; hãy thiết kế kiểm soát kích thước batch, bounded queue và đo tiêu thụ bộ nhớ.
Một nhóm triển khai worker mới đồng thời thay schema message, trong thời gian chuyển đổi vẫn có bản cũ tiêu thụ queue; hãy thiết kế tương thích ngược và kế hoạch rollout theo đợt.
Một host cần xử lý SIGTERM trong thời gian grace period của orchestrator, nhưng công việc thường vượt hạn mức; hãy xây dựng kế hoạch checkpoint, cấu hình thời gian và nghiệm thu shutdown.
Một worker ở production chạy với múi giờ hệ thống khác staging nên tác vụ báo cáo cuối tháng chạy sai ngày; hãy thiết kế cấu hình time zone nghiệp vụ và test trên thiết bị đích.
Một chương trình cập nhật package .NET khiến thư viện logging và hosting khác phiên bản, chỉ lỗi ở bản publish; hãy lập kế hoạch khóa dependency và kiểm chứng output trước triển khai.
Một dịch vụ nền dùng kết nối riêng cho mỗi job, khi tải tăng thì cạn connection pool trước khi CPU đầy; hãy xây dựng thử nghiệm tải và đo giới hạn concurrency theo downstream.
Một hệ thống có SLO về độ trễ hoàn thành job nhưng chỉ đo thời gian handler chạy, bỏ qua nhiều giờ nằm trong queue; hãy thiết kế chỉ số end-to-end và điều kiện cảnh báo.
Một bản phát hành worker thay chiến lược retry và gây đột biến số yêu cầu tới đối tác, nhưng chỉ phát hiện sau khi toàn bộ replica chạy mới; hãy thiết kế canary và điều kiện rollback.
Một dịch vụ mới tích hợp nhiều nguồn dữ liệu cần bàn giao cho đội vận hành nhưng chưa có runbook dừng khẩn, chạy lại và xử lý dead-letter; hãy xác định nội dung runbook và tiêu chí thử trước release.
Một hệ thống phải đáp ứng yêu cầu dừng có kiểm soát dù nhận job mới liên tục đến thời điểm deploy; hãy thiết kế bài kiểm tra cuối cùng qua startup, backpressure, xử lý lỗi, drain và restart để chứng minh không mất job.
