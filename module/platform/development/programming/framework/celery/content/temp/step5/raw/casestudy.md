Một trang Django xuất báo cáo PDF mất hơn 30 giây và thường vượt thời gian chờ HTTP; nhóm muốn chuyển phần tạo tệp sang Celery nhưng vẫn cung cấp trạng thái và liên kết tải cho người dùng.
Một API FastAPI nhận yêu cầu xử lý ảnh rồi gửi toàn bộ dữ liệu ảnh hàng chục MB vào message Celery, khiến broker tăng bộ nhớ nhanh; nhóm cần xem lại ranh giới dữ liệu truyền cho task.
Task gửi email nhận một đối tượng ORM Django thay vì khóa định danh, khiến worker không thể tuần tự hóa thông điệp; nhóm cần xác định dữ liệu đầu vào nào ổn định qua biên tiến trình.
Một task nhận ngày giờ Python và số tiền Decimal nhưng cấu hình serializer chỉ hỗ trợ kiểu dữ liệu đơn giản, làm yêu cầu bị từ chối; nhóm cần thiết kế định dạng payload nhất quán.
Một worker vừa xử lý ảnh tiêu tốn CPU vừa gửi thông báo I/O nhẹ trong cùng hàng đợi, khiến thông báo phải chờ lâu; nhóm cần phân tách loại công việc và khả năng xử lý.
Ứng dụng dùng task gửi hóa đơn để thực hiện cả tính giá, lưu dữ liệu và gửi email trong một lần chạy dài; khi bước cuối lỗi, nhóm không thể xác định phần công việc nên làm lại.
Một task được khai báo trong mô-đun Python mới nhưng worker đang chạy không nhận ra tên task, dù ứng dụng web có thể gửi thông điệp; nhóm cần rà việc đăng ký task khi khởi động worker.
Nhóm sửa chữ ký hàm task trong đợt phát hành, nhưng broker vẫn chứa thông điệp sinh từ phiên bản trước và worker mới liên tục lỗi tham số; nhóm cần xử lý tương thích thông điệp.
Một task chứa lệnh gọi API bên ngoài và ghi log ngay trong định nghĩa, nhưng khi ứng dụng import mô-đun thì tác dụng phụ xảy ra dù chưa có thông điệp; nhóm cần phân biệt khai báo task và thực thi.
Trang Flask gọi task xử lý video bằng cách chạy đồng bộ chờ kết quả ngay trong request, khiến chuyển sang Celery không cải thiện độ trễ; nhóm cần thiết kế lại giao diện kết quả bất đồng bộ.
Hai nhóm dùng chung broker và gửi task cùng tên nhưng triển khai hai phiên bản với ý nghĩa payload khác nhau; nhóm cần xác định namespace task và quy ước tương thích để tránh xử lý nhầm.
Hàng đợi mặc định nhận cả tác vụ khẩn và tác vụ xử lý hàng triệu bản ghi, khiến yêu cầu khẩn trễ dù còn worker khác rảnh; nhóm cần xem cơ chế định tuyến task tới các queue.
Một worker được cấu hình chỉ nghe queue thanh toán, nhưng tất cả thông điệp lại được đẩy vào queue mặc định; dashboard cho thấy nhiều task chờ dù worker thanh toán gần như không có việc.
Hệ thống đặt mức ưu tiên cao cho email xác nhận nhưng broker và cấu hình queue không bảo đảm phân phối như mong đợi; nhóm cần kiểm tra việc hỗ trợ và thực thi ưu tiên tại từng lớp.
Một khách hàng doanh nghiệp gửi hàng chục nghìn task cùng lúc và làm khách hàng khác chờ nhiều phút, dù hai bên cùng dùng chung worker; nhóm cần đo và giảm tình trạng chiếm dụng tài nguyên.
Worker nhận trước nhiều tác vụ dài trong khi worker khác đang rảnh, dẫn tới phân phối tải thiếu công bằng; nhóm cần phân tích prefetch, thời gian chạy và cách cấp phát thông điệp.
Một loại tác vụ dùng bộ nhớ lớn, chỉ cần tăng concurrency của worker đã khiến máy bị hệ điều hành kết thúc tiến trình; nhóm cần định cỡ số tiến trình theo tải tài nguyên thực tế.
Tác vụ gọi API chủ yếu chờ mạng nhưng worker chỉ dùng một tiến trình cho hàng nghìn yêu cầu, gây hàng đợi kéo dài; nhóm cần đánh giá loại pool và mức đồng thời theo đặc tính I/O.
Hệ thống tăng số lượng worker gấp đôi vào giờ cao điểm nhưng cơ sở dữ liệu hết kết nối, khiến throughput giảm; nhóm cần tìm giới hạn tài nguyên dùng chung trước khi tiếp tục mở rộng.
Task có hạn sử dụng kết quả sau một giờ nhưng yêu cầu cũ đã chờ trong queue hai ngày và vẫn chạy khi người dùng không cần nữa; nhóm cần phân biệt thời hạn thông điệp và thời hạn kết quả.
Ứng dụng lên lịch hàng chục nghìn task ETA cách vài tuần qua broker, làm worker giữ nhiều thông điệp được lên lịch và dùng nhiều RAM; nhóm cần xem lại chiến lược lập lịch xa.
Một lệnh xuất dữ liệu mất hàng chục phút nhưng đặt timeout tác vụ quá ngắn, khiến worker lặp lại cùng việc mà không tạo ra báo cáo hoàn chỉnh; nhóm cần đối chiếu thời gian chạy kỳ vọng với giới hạn.
Broker RabbitMQ ngắt kết nối giữa giờ cao điểm; một số request web báo đã gửi task thành công nhưng người dùng không thấy kết quả, khiến nhóm cần đối chiếu xác nhận gửi và giám sát thông điệp.
Nhóm chỉ khai báo queue RabbitMQ bền vững nhưng gửi message không có cấu hình lưu bền vững tương ứng, rồi mất công việc sau khi broker khởi động lại; nhóm cần kiểm tra toàn bộ đường lưu thông điệp.
RabbitMQ kích hoạt cảnh báo thiếu bộ nhớ và tạm dừng nhận từ publisher, làm API tạo đơn chậm tăng đột biến; nhóm cần xác định cơ chế áp lực ngược và hành vi ứng dụng khi broker quá tải.
Redis được dùng làm broker nhưng chính sách loại bỏ khóa khi gần đầy bộ nhớ có thể ảnh hưởng thông điệp chưa xử lý; nhóm cần phân tích cấu hình bộ nhớ và độ an toàn của queue.
Cả broker và bộ đệm ứng dụng dùng chung Redis với quy tắc xóa dữ liệu tự động, khiến backlog task biến động bất thường khi lưu lượng web tăng; nhóm cần rà việc cô lập chức năng.
Một task dài hơn visibility timeout của Redis bị chuyển lại cho worker khác trước khi bản gốc hoàn tất, dẫn tới hai lần ghi cùng một tệp; nhóm cần kiểm tra thời điểm trả thông điệp và chống chạy trùng.
Worker mất kết nối với RabbitMQ rồi kết nối lại, nhưng dashboard báo trộn giữa task đang chạy, chờ và đã xác nhận; nhóm cần rà trạng thái broker với trạng thái được worker ghi nhận.
Nhóm lưu hàng MB kết quả trung gian của mỗi task trong Redis result backend, khiến bộ nhớ tăng mạnh theo ngày; nhóm cần thiết kế dữ liệu kết quả tối thiểu và chính sách hết hạn.
Ứng dụng dùng AsyncResult để xem trạng thái của một task sau vài ngày nhưng kết quả đã bị dọn theo thời hạn lưu, làm giao diện báo không xác định; nhóm cần tách trạng thái nghiệp vụ bền vững khỏi backend tạm thời.
Nhiều task chỉ gửi thông báo một chiều nhưng vẫn lưu mọi kết quả vào backend, gây chi phí lưu trữ không cần thiết; nhóm cần chọn khi nào thực sự cần lưu và truy vấn kết quả thực thi.
Một màn hình kiểm tra trạng thái task bằng cách polling mỗi 200 ms cho hàng nghìn người dùng, khiến result backend quá tải dù worker không bận; nhóm cần đánh giá nhịp lấy trạng thái và chiến lược cập nhật.
Task gửi tin nhắn xác nhận sử dụng ack sớm, worker chết giữa lúc gọi dịch vụ SMS nên thông điệp không được xử lý lại; nhóm cần đánh giá đánh đổi giữa mất tác vụ và nhận lại thông điệp.
Sau khi bật xác nhận muộn cho task trừ điểm thưởng, worker chết ngay sau khi ghi cơ sở dữ liệu nhưng trước khi ack, khiến điểm bị trừ hai lần; nhóm cần thiết kế tác dụng phụ có tính lặp an toàn.
Một webhook thanh toán được nhà cung cấp gửi lại và API tạo hai thông điệp Celery cùng giao dịch, làm hai hóa đơn xuất hiện; nhóm cần chọn khóa định danh nghiệp vụ để chống trùng từ nguồn.
Hai worker cùng nhận task đồng bộ trạng thái của một đơn, đều kiểm tra chưa xử lý rồi cùng ghi dữ liệu; nhóm cần phân tích race condition và điểm đặt ràng buộc nhất quán.
Nhóm dùng khóa Redis chặn task trùng nhưng worker bị treo trước khi giải phóng, khiến đơn hàng không thể xử lý lại; nhóm cần xác định thời hạn khóa và cơ chế phục hồi khi chủ khóa biến mất.
Task tạo bản ghi xuất kho rồi gửi API xác nhận, nhưng lần gọi API bị timeout dù phía đối tác đã nhận; retry có thể gửi lại xác nhận và nhóm cần xác định trạng thái chưa chắc chắn của tác dụng phụ.
Một task ghi trạng thái thành công trước khi cập nhật cơ sở dữ liệu kết thúc, rồi tiến trình chết giữa hai thao tác; giao diện báo hoàn tất nhưng dữ liệu chưa có, cần thiết kế lại ranh giới ghi nhận kết quả.
Django tạo đơn trong transaction rồi gọi Celery trước khi commit, khiến worker chạy nhanh không tìm thấy đơn vừa tạo; nhóm cần kiểm tra thời điểm publish task so với cam kết giao dịch.
Một transaction Django bị rollback vì validation nhưng thông điệp đã được gửi cho worker và email xác nhận vẫn phát ra, khiến nhóm cần quản lý việc đưa tác vụ vào queue sau commit thành công.
Ứng dụng muốn cập nhật dữ liệu và gửi thông điệp Celery như một thao tác logic, nhưng broker không cùng transaction với DB; nhóm cần xem chiến lược xử lý khoảng hở giữa commit và publish.
Task đọc dữ liệu đơn hàng trong nhiều truy vấn nhưng trạng thái có thể thay đổi bởi request khác giữa lúc chạy, làm nội dung email không khớp dữ liệu cuối; nhóm cần chọn thời điểm chụp dữ liệu nghiệp vụ.
Một task dùng lại phiên kết nối cơ sở dữ liệu được tạo trong request Flask và lỗi khi chạy trong worker riêng, khiến nhóm cần tổ chức vòng đời session độc lập cho tiến trình nền.
Ứng dụng Flask gọi tiện ích chỉ hoạt động trong application context từ task Celery nên phát sinh lỗi ngoài request; nhóm cần thiết kế điểm khởi tạo cấu hình và ngữ cảnh ứng dụng cho worker.
Một task được gửi từ endpoint FastAPI cố giữ Depends và đối tượng request làm tham số, nhưng worker chạy ngoài vòng đời HTTP; nhóm cần tách tài nguyên theo request khỏi phụ thuộc của task.
FastAPI trả về 202 cùng mã task, nhưng endpoint kiểm tra tiến độ lại trả trạng thái của một người dùng khác do chỉ tra mã do client gửi; nhóm cần thiết kế quyền truy cập kết quả theo chủ sở hữu.
Một task Django dùng dữ liệu người dùng để gửi email nhưng không tái kiểm tra trạng thái tài khoản khi chạy sau nhiều giờ, dẫn đến gửi cho tài khoản đã bị khóa; nhóm cần xử lý dữ liệu nghiệp vụ thay đổi theo thời gian.
Task được tự động retry cho mọi exception, nên lỗi dữ liệu bắt buộc thiếu cũng bị thử lại hàng trăm lần và chặn queue; nhóm cần phân biệt lỗi tạm thời với lỗi không thể phục hồi.
Dịch vụ thanh toán áp giới hạn tốc độ, nhưng nhiều worker Celery retry ngay khi gặp HTTP 429 khiến mức quá tải tăng; nhóm cần quản lý backoff và phân tán thời điểm thử lại.
Một lỗi mạng ngắn làm hàng nghìn task tự retry cùng một khoảng thời gian cố định, gây đỉnh tải lớn ở phút kế tiếp; nhóm cần xem tác động của jitter và khoảng trì hoãn tăng dần.
Task nhập dữ liệu thất bại liên tiếp rồi đạt giới hạn retry nhưng không có nơi theo dõi hoặc quyết định xử lý thủ công; nhóm cần thiết kế trạng thái thất bại cuối và quy trình phục hồi.
Một task bắt exception rồi ghi log và trả về thành công, trong khi thực tế mới xử lý được một nửa dữ liệu; Flower hiển thị SUCCESS khiến nhóm cần phân biệt xử lý lỗi với kết quả nghiệp vụ.
Một task ghi 500 bản ghi theo từng lô, bị hủy giữa lô thứ tư rồi retry từ đầu và nhân đôi các lô trước; nhóm cần thiết kế điểm tiếp tục hoặc cách ghi lặp an toàn.
Worker đạt soft time limit ở bước gọi dịch vụ chậm, nhưng task không có cơ chế giải phóng tài nguyên và ghi nhận tiến độ; nhóm cần xem hành vi dọn dẹp trước khi tiến trình bị chấm dứt.
Một task bị hard time limit và tiến trình con bị kết thúc khi đang giữ khóa tài nguyên, khiến lần chạy sau không thể tiếp tục; nhóm cần phân tích phục hồi tài nguyên và quy tắc thực thi lại.
Task xử lý ảnh thỉnh thoảng tăng bộ nhớ không kiểm soát rồi worker child chết, còn supervisor khởi động lại tiến trình; nhóm cần đo xu hướng sử dụng bộ nhớ và xử lý tác vụ bị gián đoạn.
Hệ thống gọi API ngoài với timeout dài hơn toàn bộ giới hạn chạy của task, khiến worker bị dừng trước khi nhận lỗi có ý nghĩa; nhóm cần đồng bộ timeout theo từng bước với ngân sách thời gian tổng.
Một dịch vụ đối tác giới hạn 100 request mỗi phút cho toàn doanh nghiệp, nhưng mỗi worker có giới hạn riêng và tổng số vượt ngưỡng; nhóm cần đánh giá giới hạn ở phạm vi toàn cụm.
Task cần chờ dịch vụ đối tác phục hồi nhưng liên tục giữ worker bằng lệnh sleep trong hàng giờ, khiến các job khác bị ùn; nhóm cần thay đổi cách trì hoãn và quản lý lịch thử lại.
Chuỗi Canvas gồm chuẩn hóa dữ liệu, lưu kết quả và gửi thông báo, nhưng bước thứ hai lỗi còn bước cuối không được gọi; nhóm cần kiểm tra sự lan truyền lỗi và dấu vết từng bước trong chain.
Một chain ghép ba task nhưng dữ liệu trả về của bước đầu thay đổi kiểu, khiến chữ ký task sau nhận tham số ngoài dự kiến; nhóm cần rà hợp đồng truyền kết quả và chữ ký giữa các bước.
Nhóm nối callback vào chữ ký task Canvas nhưng callback nhận thêm kết quả từ bước trước, làm sai vị trí tham số nghiệp vụ; nhóm cần phân biệt kiểu chữ ký có nhận kết quả và chữ ký bất biến.
Một group chạy 200 task kiểm tra tài liệu song song, nhưng báo cáo cuối chỉ nhận vài kết quả do nhóm không có điểm tổng hợp phù hợp; nhóm cần tổ chức thu kết quả và nhận diện nhánh thiếu.
Nhóm cần chạy xử lý ảnh cho từng tệp rồi chỉ ghép báo cáo sau khi tất cả thành công, nhưng dùng chain tuần tự làm thời gian chờ kéo dài; nhóm cần đánh giá cấu trúc Canvas phù hợp.
Một chord có 50 task con, một task con lỗi không thể phục hồi nên callback tổng hợp không tạo kết quả như dự kiến; nhóm cần thiết kế theo dõi lỗi và cách xử lý dữ liệu từng nhánh.
Nhóm dùng chord để tạo báo cáo hàng loạt nhưng không cấu hình backend kết quả phù hợp, khiến bước tổng hợp không biết khi nào tất cả nhánh xong; nhóm cần kiểm tra phụ thuộc lưu kết quả.
Một group xử lý danh sách khách chứa hàng triệu mục được mở rộng thành quá nhiều thông điệp cùng lúc, làm broker và backend tăng tải; nhóm cần thiết kế chia lô và kiểm soát lượng fan-out.
Một bước trong workflow trả về tệp lớn dưới dạng dữ liệu nhị phân cho task tiếp theo, làm message và result backend phình to; nhóm cần cân nhắc hợp đồng dữ liệu giữa các task.
Một báo cáo được ghép từ kết quả ba nhóm chạy song song, nhưng một nhóm trả kết quả sau khi người dùng đã hủy yêu cầu; nhóm cần xử lý trạng thái hủy và kết quả đến muộn của Canvas.
Người dùng bấm Tạo báo cáo hai lần và hai chord xử lý cùng tập dữ liệu, khiến bước tổng hợp ghi đè lẫn nhau; nhóm cần xác định danh tính workflow và vùng dữ liệu kết quả.
Một task tổng hợp sau group chỉ ghi trạng thái DONE dù vài nhánh đã được bỏ qua theo quy tắc nghiệp vụ, khiến báo cáo thiếu số liệu; nhóm cần phân biệt nhánh thành công, bỏ qua và thất bại.
Nhóm tạo workflow nhiều tầng group và chord nhưng không giữ mã các bước, khiến khi một nhánh lỗi không truy ngược được dữ liệu nguồn; nhóm cần thiết kế tương quan và quan sát từng nhánh.
Hai tiến trình Beat cùng được bật để dự phòng nhưng mỗi tiến trình đều phát task khóa sổ lúc nửa đêm, làm công việc chạy hai lần; nhóm cần xem tính duy nhất của lịch phát và chống trùng.
Một lịch Beat chạy theo giờ địa phương bị lệch một giờ sau thay đổi múi giờ hoặc quy tắc giờ mùa hè, khiến báo cáo ngày sai thời điểm; nhóm cần kiểm tra timezone của scheduler và dữ liệu lịch.
Task tổng hợp hàng ngày thường mất 40 phút nhưng Beat phát tác vụ mới mỗi 30 phút, khiến hai phiên đè lên cùng bảng kết quả; nhóm cần xác định chính sách chống chồng lịch chạy.
Máy chạy Beat ngừng 5 giờ vì sự cố, sau khi khởi động lại nhóm không biết kỳ nào đã được xử lý và kỳ nào cần chạy bù; nhóm cần quản lý dấu mốc lịch nghiệp vụ và tái chạy an toàn.
Đội vận hành đổi lịch gửi bản tin từ mỗi giờ sang mỗi ngày nhưng worker vẫn nhận nhiều task cũ còn chờ; nhóm cần phân biệt thay đổi lịch tạo mới với việc xử lý thông điệp đã phát.
Một tác vụ Beat chạy 00:05 để tổng hợp dữ liệu hôm qua, nhưng dữ liệu nguồn thường tới muộn đến 01:00; nhóm cần phân biệt giờ kích hoạt và thời điểm dữ liệu đủ điều kiện chốt.
Một lịch gửi email khuyến mãi được đặt bằng giờ của khách hàng nhưng Beat dùng timezone máy chủ, khiến thư đến sai buổi; nhóm cần xác định cách quy đổi mốc giờ theo từng vùng.
Lịch cleanup chạy trên cùng queue với tác vụ đối soát khẩn cấp, khiến tác vụ định kỳ tiêu tốn hết worker trong lúc hệ thống cao điểm; nhóm cần điều phối queue và thời điểm chạy.
Một task được lên lịch ETA có hạn chót nghiệp vụ, nhưng tới giờ thực thi thì đơn đã hủy mà worker vẫn gửi thông báo; nhóm cần tái kiểm tra điều kiện hiện tại trước khi tạo tác dụng phụ.
Một chương trình thử nghiệm Celery chạy task eager trong test nên tất cả đều PASS, nhưng khi chạy worker thực lại lỗi import và serializer; nhóm cần phân biệt kiểm thử logic với kiểm thử qua broker.
Một bài unit test task gửi email không cô lập API bên ngoài nên gây gửi email thật trong CI, khiến nhóm cần thiết kế mock, dữ liệu giả và xác nhận lời gọi dịch vụ.
Bài kiểm thử tích hợp dùng worker và broker tạm, nhưng nhiều test dùng chung queue và thông điệp từ test trước làm kết quả không ổn định; nhóm cần chiến lược cô lập môi trường thực thi.
Một test muốn xác nhận retry sau lỗi tạm thời nhưng chờ thời gian backoff thật rất lâu, khiến pipeline vượt thời hạn; nhóm cần kiểm soát lịch thử lại trong kiểm thử mà vẫn chứng minh đúng hành vi.
Hai worker chạy đồng thời cùng khóa idempotency trong test, nhưng test tuần tự không phát hiện việc ghi trùng; nhóm cần thiết kế phép thử cạnh tranh và xác nhận ràng buộc dữ liệu.
Một bản deploy được thử bằng worker mới nhưng không thử message được tạo trước deploy, khiến lỗi chữ ký cũ chỉ xuất hiện tại production; nhóm cần kiểm tra tính tương thích hàng đợi qua các phiên bản.
Nhóm theo dõi Flower thấy nhiều task ở trạng thái RECEIVED nhưng không có tiến triển, trong khi broker còn backlog; nhóm cần phân biệt đã nhận, đang chạy và đang chờ tài nguyên.
Flower hiển thị task SUCCESS nhưng đối tác bên ngoài chưa nhận tác dụng phụ do task chỉ ghi nhận đã gửi yêu cầu; nhóm cần đối chiếu trạng thái thực thi với kết quả nghiệp vụ được xác nhận.
Một bảng điều khiển báo thời gian task trung bình thấp, nhưng người dùng vẫn chờ lâu do thông điệp nằm trong queue; nhóm cần đo riêng thời gian chờ, chạy và thời gian từ yêu cầu đến hoàn thành.
Một lỗi chỉ xuất hiện ở vài worker nhưng log không có mã task, mã đơn hoặc hostname, khiến nhóm khó liên kết với kết quả ở Flower; nhóm cần thiết kế log tương quan theo mỗi lần thực thi.
Flower được mở trực tiếp ra Internet với quyền theo dõi và thao tác worker, khiến nhóm bảo mật yêu cầu rà xác thực, phân quyền và mạng truy cập của hệ thống giám sát.
Một số worker không xuất hiện trên Flower sau khi thay đổi cấu hình event, dù chúng vẫn xử lý task và broker có thông điệp; nhóm cần kiểm tra nguồn dữ liệu giám sát trước khi báo worker chết.
Một lỗi ngắt mạng làm số task retry tăng đột biến, nhưng nhóm chỉ đặt cảnh báo CPU worker nên không phát hiện backlog tăng; nhóm cần xây chỉ số lỗi, retry, tuổi queue và thời gian chờ.
Worker bị dừng đột ngột khi đang xử lý bản ghi, rồi được khởi động lại tự động nhưng trạng thái trong DB chưa rõ; nhóm cần quy trình đối soát thông điệp và tác dụng phụ trước khi replay.
Trong đợt deploy rolling, worker cũ đang chạy các task dài còn worker mới nhận định dạng message mới, khiến vài phiên chạy không tương thích; nhóm cần lập kế hoạch chuyển phiên bản và rút worker an toàn.
Một thông điệp dữ liệu lỗi luôn làm worker thất bại và được đưa lại queue, chiếm năng lực xử lý của các task hợp lệ; nhóm cần xác định điểm dừng retry và khu vực cách ly để điều tra.
Nhóm muốn chạy lại tất cả task Failed từ hôm qua, nhưng một phần đã hoàn tất tác dụng phụ ở hệ thống ngoài trước khi báo lỗi; nhóm cần xác minh trạng thái nghiệp vụ trước khi phát lại.
Một hệ thống đa khách hàng dùng chung result backend và endpoint tra cứu chỉ dựa vào task ID, khiến người dùng có thể xem trạng thái việc của khách khác; nhóm cần rà phân tách quyền truy cập.
Thông tin kết nối Redis và RabbitMQ được lưu trực tiếp trong mã nguồn cùng dự án, khiến tài khoản broker bị lộ sau khi chia sẻ repository; nhóm cần tổ chức cấp phát và thay đổi bí mật an toàn.
Một dịch vụ đổi mật khẩu broker khi đang có hàng nghìn task trong queue, làm worker mất kết nối dù web vẫn tiếp nhận yêu cầu; nhóm cần xây trình tự cập nhật cấu hình và phục hồi kết nối.
Hệ thống dùng Redis làm broker và result backend chung, nhưng bộ nhớ kết quả cũ chiếm hết dung lượng khiến queue bị ảnh hưởng; nhóm cần cân nhắc cô lập và chính sách dọn theo mục đích.
Sau khi khắc phục sự cố broker, các task gửi thông báo bị dồn chạy cùng lúc làm API bên ngoài quá tải và tiếp tục lỗi; nhóm cần xây kế hoạch giải phóng backlog với giới hạn tốc độ phù hợp.
Đội hỗ trợ cần biết ai đã yêu cầu xuất báo cáo và phiên bản dữ liệu nào đã xử lý, nhưng log chỉ có mã task Celery; nhóm cần thiết kế liên kết trạng thái nghiệp vụ, người yêu cầu và lần xử lý.