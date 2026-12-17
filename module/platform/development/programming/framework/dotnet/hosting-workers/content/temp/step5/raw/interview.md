Khi xây dựng dịch vụ xử lý sự kiện chạy không phụ thuộc HTTP bằng .NET Generic Host, bạn sẽ chọn cấu trúc chương trình khởi động và quản lý vòng đời ứng dụng như thế nào?
Bạn sẽ giải thích vai trò của HostBuilder, dependency injection, configuration và logging trong Generic Host, cũng như ranh giới trách nhiệm giữa host và một worker cụ thể ra sao?
Một chương trình console cũ tự khởi tạo hàng chục service và không có cơ chế dừng thống nhất, bạn sẽ chuyển sang Generic Host để quản lý các thành phần đó như thế nào?
Khi cùng một tiến trình cần chạy ba worker có lịch làm việc và nguồn dữ liệu khác nhau, bạn sẽ tổ chức đăng ký hosted service và phụ thuộc chung như thế nào?
Một worker khởi động đúng khi chạy bằng terminal nhưng không chạy sau khi triển khai dưới dạng Windows Service, bạn sẽ kiểm tra môi trường thực thi và tích hợp host như thế nào?
Ứng dụng nền chạy trong container nhưng không xử lý đúng tín hiệu dừng khi được thu hồi, bạn sẽ rà cách host nhận tín hiệu và bắt đầu quy trình shutdown ra sao?
Bạn sẽ phân biệt hợp đồng IHostedService với cách hiện thực BackgroundService khi cần chọn vị trí đặt tác vụ khởi tạo, vòng lặp dài và logic giải phóng tài nguyên như thế nào?
Một IHostedService giữ StartAsync chờ toàn bộ công việc xử lý xong, khiến những hosted service khác không thể khởi động đúng hạn, bạn sẽ thiết kế lại luồng khởi động như thế nào?
Một BackgroundService kết thúc ExecuteAsync ngay sau khi đăng ký callback nhận thông điệp, trong khi callback vẫn được kỳ vọng chạy lâu dài, bạn sẽ phân tích vòng đời của service này như thế nào?
Một worker có bước làm nóng bộ đệm mất nhiều phút trước khi bắt đầu nhận việc, bạn sẽ xác định việc nào phải hoàn thành trước khi host được xem là sẵn sàng và việc nào nên chạy sau như thế nào?
Bạn sẽ phân biệt thời điểm constructor, StartAsync, ExecuteAsync, StopAsync và Dispose được sử dụng trong một hosted service nhằm tránh khởi tạo hoặc dọn dẹp sai giai đoạn ra sao?
Một worker tạo Task nền theo kiểu fire-and-forget rồi trả về khỏi ExecuteAsync, khiến ngoại lệ không được quan sát và host không thể chờ công việc kết thúc, bạn sẽ thiết kế lại việc sở hữu Task như thế nào?
Hai hosted service cùng cần dữ liệu cấu hình đã được khởi tạo, nhưng thứ tự chạy phụ thuộc quá chặt vào đăng ký dịch vụ, bạn sẽ tổ chức phụ thuộc và điểm xác nhận sẵn sàng như thế nào?
Một tác vụ chỉ cần thực hiện một lần khi ứng dụng khởi động, còn tác vụ khác chạy liên tục, bạn sẽ phân biệt cách tổ chức hai loại công việc trong vòng đời host như thế nào?
Một worker xử lý bản tin liên tục nhưng phải tạm dừng nhận dữ liệu khi bộ lưu trữ chưa sẵn sàng, bạn sẽ quản lý trạng thái sẵn sàng mà không chặn toàn bộ quá trình khởi động ra sao?
Một đối tượng BackgroundService được đăng ký như hosted service và cũng được yêu cầu trực tiếp qua interface khác, tạo hai instance với trạng thái không đồng nhất, bạn sẽ rà cách đăng ký DI như thế nào?
Bạn sẽ giải thích vì sao hosted service thường sống như singleton và điều gì có thể xảy ra nếu constructor nhận trực tiếp DbContext được đăng ký scoped trong ứng dụng như thế nào?
Khi mỗi thông điệp cần một DbContext riêng, bạn sẽ sử dụng IServiceScopeFactory để tạo và kết thúc phạm vi phụ thuộc theo từng tác vụ như thế nào?
Một worker tạo một scope duy nhất lúc khởi động rồi dùng cùng DbContext cho hàng nghìn bản tin trong nhiều giờ, bạn sẽ phát hiện và xử lý vấn đề vòng đời dữ liệu như thế nào?
Hai task chạy song song được truyền cùng một DbContext từ service singleton và xuất hiện lỗi truy cập đồng thời, bạn sẽ tổ chức phạm vi DI theo đơn vị công việc ra sao?
Một scoped service chứa dữ liệu tenant của yêu cầu trước vẫn được worker dùng cho tenant tiếp theo, bạn sẽ kiểm tra ranh giới scope và việc truyền ngữ cảnh nghiệp vụ như thế nào?
Khi worker cần sử dụng HttpClient cho nhiều yêu cầu tới dịch vụ ngoài, bạn sẽ lựa chọn cách quản lý vòng đời client và cấu hình phụ thuộc qua host như thế nào?
Một singleton service giữ tham chiếu đến đối tượng transient có trạng thái thay đổi qua thời gian, khiến hành vi không như kỳ vọng, bạn sẽ kiểm tra quan hệ lifetime của các phụ thuộc ra sao?
Một dependency được đăng ký nhiều lần dưới cùng interface khiến worker nhận implementation ngoài dự kiến, bạn sẽ xác định nguồn đăng ký và cách cấu hình nhiều implementation như thế nào?
Bạn sẽ phân biệt việc nhận IServiceProvider trực tiếp với inject một service có giao diện rõ ràng khi thiết kế worker dễ kiểm thử và tránh phụ thuộc ẩn như thế nào?
Một worker gọi dịch vụ bên ngoài ngay trong constructor, gây lỗi khởi tạo toàn host nếu mạng tạm gián đoạn, bạn sẽ chuyển trách nhiệm kết nối và thử lại sang giai đoạn thích hợp ra sao?
Một service dùng tài nguyên IDisposable nhưng worker chỉ dừng vòng lặp mà không giải phóng phiên kết nối, bạn sẽ thiết kế cơ chế sở hữu và dọn dẹp theo scope như thế nào?
Một worker nhận configuration qua nhiều biến môi trường và tệp JSON nhưng giá trị triển khai không khớp giá trị phát triển, bạn sẽ xác định nguồn cấu hình và thứ tự ưu tiên như thế nào?
Một ứng dụng có thông số số worker tối đa, kích thước queue và timeout được đọc rải rác bằng chuỗi khóa, bạn sẽ tổ chức lớp options có kiểu và kiểm soát hợp lệ ra sao?
Một worker nhận cấu hình thời gian chờ bằng giá trị âm hoặc quá lớn nhưng vẫn chạy và lỗi muộn, bạn sẽ kiểm tra options lúc khởi động và báo lỗi cấu hình như thế nào?
Khi một lớp xử lý công việc cần cấu hình cố định trong suốt vòng đời của nó, bạn sẽ cân nhắc IOptions và ý nghĩa thời điểm đọc giá trị như thế nào?
Một nhóm đổi mức đồng thời qua cấu hình lúc runtime nhưng worker vẫn dùng giá trị cũ, bạn sẽ phân biệt IOptions, IOptionsSnapshot và IOptionsMonitor trong ngữ cảnh singleton như thế nào?
Khi cấu hình có thể cập nhật trong lúc xử lý, bạn sẽ quyết định thay đổi nào được áp dụng ngay và thay đổi nào cần chờ lô công việc kế tiếp để bảo đảm nhất quán ra sao?
Một callback theo dõi thay đổi options tạo bộ tài nguyên mới mỗi lần cấu hình reload nhưng không dọn bộ cũ, bạn sẽ kiểm tra vòng đời đăng ký và giải phóng tài nguyên như thế nào?
Một bí mật kết nối được đưa trực tiếp vào tệp cấu hình và đôi khi bị ghi nguyên văn vào log, bạn sẽ tách cấu hình không nhạy cảm khỏi secret và kiểm soát ghi log ra sao?
Khi cấu hình nhiều endpoint theo môi trường, bạn sẽ xác định giá trị nào phải được xác minh trước khi worker nhận thông điệp và cách từ chối khởi động nếu cấu hình không hợp lệ ra sao?
Một worker được deploy qua hai môi trường nhưng dùng culture và timezone của máy chủ để tính lịch tổng hợp, bạn sẽ kiểm tra giả định về thời gian và dữ liệu cấu hình như thế nào?
Một tác vụ định kỳ được lên lịch mỗi phút nhưng thời gian chạy đôi khi lên đến hai phút, bạn sẽ xác định chính sách chạy chồng, bỏ kỳ hay chờ hoàn tất trước khi chạy lần tiếp theo như thế nào?
Bạn sẽ so sánh vòng lặp Task.Delay với PeriodicTimer khi muốn chạy công việc theo chu kỳ và nhận CancellationToken để dừng dịch vụ như thế nào?
Một worker dùng vòng lặp while liên tục để kiểm tra hàng đợi rỗng và tiêu thụ gần hết một lõi CPU, bạn sẽ thay cơ chế chờ công việc bằng tín hiệu hoặc cấu trúc bất đồng bộ ra sao?
Tác vụ tổng hợp được kích hoạt mỗi ngày nhưng máy chủ tạm dừng trong vài giờ, bạn sẽ quản lý kỳ đã chạy và kỳ bỏ lỡ để có thể tái chạy an toàn như thế nào?
Một service vừa đọc thông điệp vừa định kỳ dọn dữ liệu cũ, khiến lịch dọn bị chậm lúc queue bận, bạn sẽ quyết định có nên tách luồng công việc và giới hạn tài nguyên ra sao?
Hệ thống nhận tác vụ nhanh hơn khả năng xử lý, danh sách in-memory tăng liên tục rồi bị hết RAM, bạn sẽ thiết kế hàng đợi có dung lượng giới hạn và áp lực ngược như thế nào?
Bạn sẽ so sánh các chính sách chờ khi đầy, từ chối mới và loại bỏ cũ của bounded Channel theo tính chất nghiệp vụ và yêu cầu bảo toàn dữ liệu ra sao?
Một producer ghi vào Channel khi queue đầy nhưng không có cách báo yêu cầu bên ngoài rằng hệ thống quá tải, bạn sẽ thiết kế tín hiệu backpressure và giới hạn chấp nhận công việc như thế nào?
Một Channel có nhiều producer và nhiều consumer, nhưng thứ tự hoàn thành công việc khác thứ tự enqueue, bạn sẽ giải thích sự khác nhau giữa thứ tự nhận và thứ tự xử lý ra sao?
Nhóm tăng số consumer Channel để giảm backlog nhưng API đích chỉ cho phép một số request đồng thời, bạn sẽ kết hợp giới hạn ở queue và giới hạn truy cập tài nguyên như thế nào?
Một consumer gặp ngoại lệ rồi thoát vòng lặp, khiến Channel còn nhiều thông điệp chờ nhưng không ai xử lý, bạn sẽ xác định chiến lược phát hiện và khởi động lại consumer ra sao?
Một producer hoàn tất nhưng không đánh dấu Channel kết thúc, làm consumer chờ mãi dù không còn dữ liệu, bạn sẽ xác định hợp đồng hoàn tất và cách truyền lỗi qua Channel như thế nào?
Một worker có nhiều consumer cùng ghi vào tệp báo cáo chung và dữ liệu bị xen kẽ, bạn sẽ lựa chọn cơ chế đồng bộ hoặc tuần tự hóa phần ghi tài nguyên như thế nào?
Bạn sẽ xác định mức đồng thời tối đa cho worker khi mỗi công việc cần cả CPU, bộ nhớ và kết nối cơ sở dữ liệu, thay vì tăng số Task không giới hạn ra sao?
Một ứng dụng dùng SemaphoreSlim để giới hạn số tác vụ nhưng khi công việc bị hủy lại không trả semaphore, khiến hệ thống cạn lượt thực thi, bạn sẽ kiểm soát toàn bộ nhánh hoàn tất ra sao?
Một worker nhận 10.000 yêu cầu và tạo 10.000 Task chờ semaphore, khiến bộ nhớ vẫn tăng dù mỗi lúc chỉ xử lý 20 việc, bạn sẽ thiết kế lại cơ chế đưa công việc vào queue như thế nào?
Khi một công việc lớn chặn lâu trong cùng queue với yêu cầu nhỏ, bạn sẽ đánh giá ảnh hưởng head-of-line blocking và cách chia nhóm công việc để bảo đảm độ trễ ra sao?
Một hệ thống có tác vụ của nhiều khách hàng trên cùng hàng đợi, khách có lưu lượng lớn khiến khách nhỏ bị đói tài nguyên, bạn sẽ thiết kế giới hạn và phân phối công bằng như thế nào?
Một worker tự xử lý công việc đồng thời bằng Task.Run dù bản thân thao tác đã là I/O bất đồng bộ, bạn sẽ đánh giá lợi ích và chi phí của cách điều phối đó như thế nào?
Một số tác vụ nặng CPU làm ThreadPool thiếu thread, còn tác vụ async truy cập dịch vụ khác bị chậm bất thường, bạn sẽ đo và tách các kiểu tải như thế nào?
Khi tốc độ producer thay đổi đột ngột theo giờ, bạn sẽ dùng những số đo nào về độ sâu queue, tuổi công việc và thời gian xử lý để điều chỉnh năng lực an toàn ra sao?
Một worker có timeout tổng cho cả công việc và timeout riêng cho gọi API, nhưng hai giới hạn xung đột làm công việc thất bại khó giải thích, bạn sẽ xây ngân sách thời gian thế nào?
Bạn sẽ phân biệt CancellationToken yêu cầu dừng host với token của riêng từng công việc để tránh hủy nhầm công việc độc lập khi một người dùng rút yêu cầu như thế nào?
Một BackgroundService dùng Task.Delay không truyền stoppingToken nên khi tắt ứng dụng phải chờ hết khoảng trễ, bạn sẽ xác định điểm cần truyền hủy như thế nào?
Một task đang gọi HTTP khi host nhận lệnh shutdown nhưng phía đối tác phản hồi rất chậm, bạn sẽ phối hợp token hủy, timeout và bước ghi trạng thái công việc thế nào?
Một worker đọc từng bản tin rồi ghi cơ sở dữ liệu, nhưng host bị dừng ở giữa transaction, bạn sẽ lựa chọn điểm cam kết, đánh dấu tiến độ và xử lý việc thực thi lại như thế nào?
Một tác vụ gửi email đã hoàn tất ở dịch vụ ngoài nhưng worker bị dừng trước khi ghi trạng thái thành công, bạn sẽ chống gửi trùng khi công việc được tiếp tục như thế nào?
Một worker in-memory nhận tác vụ từ API rồi process container bị khởi động lại trước khi xử lý, làm mất việc đang chờ, bạn sẽ phân tích giới hạn độ bền của hàng đợi và nhu cầu lưu bền vững ra sao?
Khi host dừng có kiểm soát, bạn sẽ quyết định từ lúc nào phải ngừng tiếp nhận công việc mới và cách chờ các công việc đang xử lý hoàn tất như thế nào?
Một StopAsync chờ tất cả tác vụ nhưng có một tác vụ bị treo vô hạn, khiến shutdown vượt thời hạn hệ điều hành cho phép, bạn sẽ thiết kế giới hạn chờ và phương án kết thúc như thế nào?
Bạn sẽ giải thích tác động của HostOptions.ShutdownTimeout lên quy trình dừng và những gì worker phải tự bảo đảm khi hết thời gian chờ ra sao?
Một worker nuốt OperationCanceledException rồi báo công việc thất bại như lỗi hệ thống, khiến số cảnh báo tăng mỗi lần deploy, bạn sẽ phân biệt hủy dự kiến với lỗi thực sự như thế nào?
Khi một vòng lặp BackgroundService gặp exception không được xử lý, bạn sẽ xem xét chính sách BackgroundServiceExceptionBehavior và độ an toàn của việc tiếp tục chạy host ra sao?
Một team cấu hình bỏ qua exception từ BackgroundService để giữ tiến trình sống, nhưng worker quan trọng đã dừng mà readiness vẫn xanh, bạn sẽ tổ chức phát hiện lỗi và phản ứng như thế nào?
Một worker retry tất cả exception, gồm lỗi dữ liệu không hợp lệ, tạo vòng lặp thất bại liên tục, bạn sẽ phân loại lỗi tạm thời và lỗi không thể phục hồi để chọn chính sách xử lý ra sao?
Dịch vụ bên ngoài trả HTTP 429 khi quá tải, nhưng các worker retry cùng một khoảng cố định và làm đỉnh tải trầm trọng hơn, bạn sẽ điều phối backoff và jitter như thế nào?
Một tác vụ đã ghi một phần kết quả rồi thất bại ở bước sau, retry từ đầu tạo bản ghi trùng, bạn sẽ xây tính idempotency và điểm kiểm tra tiến độ theo đơn vị công việc thế nào?
Hai worker có thể nhận cùng một công việc sau sự cố kết nối, cả hai đều kiểm tra chưa xử lý rồi ghi dữ liệu, bạn sẽ xác định cơ chế chống tranh chấp và ràng buộc ở kho lưu trữ ra sao?
Một worker gửi sự kiện qua mạng sau khi ghi DB thành công nhưng thông điệp không đi được, bạn sẽ phân tích khoảng hở giao dịch và các phương án ghi nhận công việc cần gửi ra sao?
Một worker xử lý dữ liệu nhạy cảm và ghi nguyên payload vào log khi có exception, bạn sẽ giới hạn dữ liệu quan sát được nhưng vẫn giữ thông tin đủ để chẩn đoán thế nào?
Bạn sẽ thiết kế log có cấu trúc cho từng công việc với các trường correlation ID, mã loại công việc, độ trễ và trạng thái để truy vết qua nhiều dịch vụ như thế nào?
Một ứng dụng xử lý nhiều tenant đồng thời nhưng log chỉ có tên worker và timestamp, khiến không phân biệt được lỗi thuộc đơn vị nào, bạn sẽ sử dụng logging scope thế nào?
Một worker tạo log thông tin ở mỗi lần polling rỗng, gây hàng triệu dòng mỗi ngày và che khuất lỗi thật, bạn sẽ lựa chọn mức log và chính sách sampling như thế nào?
Một nhóm đưa chuỗi lỗi tùy biến thành template log động, khiến hệ thống tổng hợp khó nhóm sự kiện giống nhau, bạn sẽ tổ chức message template ổn định như thế nào?
Khi một task đang xử lý chuyển qua nhiều tầng service, bạn sẽ truyền logger và ngữ cảnh tương quan như thế nào mà không biến toàn bộ dữ liệu nghiệp vụ thành biến toàn cục?
Một worker báo SUCCESS trong log ngay sau khi gửi yêu cầu tới đối tác dù chưa được xác nhận, bạn sẽ phân biệt trạng thái thực thi nội bộ và kết quả nghiệp vụ cuối cùng thế nào?
Bạn sẽ chọn các chỉ số nào để theo dõi một worker có hàng đợi, bao gồm backlog, thời gian chờ, throughput, tỷ lệ lỗi và tuổi công việc lâu nhất như thế nào?
Một worker CPU thấp nhưng backlog tăng đều và số kết nối tới DB đang chạm trần, bạn sẽ diễn giải những số đo nào trước khi tăng số consumer như thế nào?
Một tác vụ mất 20 giây thực thi nhưng phải đợi trong queue 10 phút, bạn sẽ thiết kế cách đo end-to-end latency tách thời gian chờ và thời gian xử lý ra sao?
Khi một worker mất khả năng đọc queue nhưng tiến trình host vẫn chạy, bạn sẽ thiết kế health check hoặc tín hiệu tiến triển để phân biệt liveness và readiness như thế nào?
Một hệ thống gắn health check chỉ kiểm tra kết nối tới broker nhưng không phát hiện consumer đã chết, bạn sẽ xác định các tín hiệu nào chứng minh worker thực sự còn tiến triển như thế nào?
Một worker giữ trạng thái xử lý trong bộ nhớ nên sau restart không biết bản ghi nào đã hoàn tất, bạn sẽ thiết kế mốc công việc và cơ chế phục hồi từ kho lưu trữ bền vững ra sao?
Một lần deploy thay đổi schema của dữ liệu công việc nhưng phiên bản cũ vẫn còn tồn tại trong queue, bạn sẽ xây chiến lược tương thích thông điệp giữa các phiên bản worker như thế nào?
Trong quá trình rolling deployment, worker cũ và mới chạy song song, cùng nhận một loại công việc nhưng dùng cách tính khác nhau, bạn sẽ kiểm soát định tuyến và chuyển giao phiên bản ra sao?
Khi muốn dừng một node để bảo trì mà không mất tác vụ, bạn sẽ lập trình tự ngừng nhận, drain queue, đợi công việc đang chạy và xác nhận điểm phục hồi như thế nào?
Một worker cập nhật dự liệu theo batch lớn và chỉ checkpoint sau hàng nghìn bản ghi, khiến restart phải làm lại rất nhiều, bạn sẽ đánh đổi tần suất checkpoint và chi phí ghi như thế nào?
Một worker được chạy nhiều replica trong Kubernetes nhưng tác vụ tổng hợp cuối ngày chỉ được phép có một phiên thực thi, bạn sẽ thiết kế cơ chế chọn người thực hiện và xử lý khi replica chết ra sao?
Một worker có cấu hình số consumer tối đa không phù hợp với hạn mức kết nối của PostgreSQL và gây lỗi chỉ ở production, bạn sẽ thiết kế kiểm chứng cấu hình và tải trước triển khai như thế nào?
Một nhóm dùng Task.Run trong StartAsync để tạo tác vụ nền nhưng không giữ tham chiếu Task, làm unit test không xác định được lúc công việc hoàn tất, bạn sẽ cải thiện thiết kế cho khả năng kiểm thử như thế nào?
Khi viết unit test cho vòng lặp định kỳ, bạn sẽ thay thế đồng hồ hoặc nguồn tick như thế nào để kiểm tra lịch hoạt động mà không phải đợi thời gian thực?
Một worker nhận công việc từ Channel và xử lý bằng scoped service, bạn sẽ thiết kế phép thử xác minh mỗi công việc được cấp scope mới và giải phóng đúng cách như thế nào?
Bạn sẽ mô phỏng producer nhanh hơn consumer trong integration test như thế nào để xác minh chính sách bounded queue không làm mất dữ liệu trái với hợp đồng ra sao?
Một bài test kiểm tra hủy task có lúc treo vì mock không tôn trọng CancellationToken, bạn sẽ thiết kế test đồng bộ được và xác minh token đã được truyền tới từng phụ thuộc như thế nào?
Khi tích hợp Generic Host trong bài kiểm thử, bạn sẽ kiểm soát start/stop của hosted service và cách thu thập kết quả log mà không phụ thuộc môi trường triển khai như thế nào?
Một lỗi chỉ xuất hiện khi xử lý nhiều công việc song song, trong khi mọi unit test chạy tuần tự đều PASS, bạn sẽ thiết kế phép thử tranh chấp tài nguyên và tính nhất quán ra sao?
Một worker gặp lỗi từ dịch vụ ngoài sau ba lần retry nhưng bài kiểm thử chỉ kiểm tra số lần gọi, bạn sẽ bổ sung các xác nhận nào về trạng thái cuối, log và công việc cần phục hồi như thế nào?
Khi kiểm thử graceful shutdown, bạn sẽ mô phỏng tín hiệu dừng giữa công việc dài và kiểm tra điều kiện nào để chắc chắn không nhận việc mới hay báo hoàn tất sai như thế nào?
Một worker chạy tốt khi debug nhưng bị chậm và cấp phát bộ nhớ tăng khi triển khai nhiều giờ, bạn sẽ thu thập số liệu nào để phân biệt rò rỉ tài nguyên, áp lực GC và giới hạn đồng thời như thế nào?
Khi một dependency bắt buộc không thể khởi tạo lúc startup nhưng một worker tùy chọn vẫn có thể chạy, bạn sẽ quyết định chính sách khởi động từng thành phần và báo trạng thái host thế nào?
Một hệ thống cần chuyển từ xử lý độc lập trong worker sang cơ chế queue ngoài tiến trình, bạn sẽ giữ ranh giới giữa producer, consumer và hợp đồng kết quả để giảm ảnh hưởng tới mã nghiệp vụ như thế nào?