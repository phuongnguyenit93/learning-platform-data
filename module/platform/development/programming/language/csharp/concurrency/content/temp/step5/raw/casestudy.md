Một ứng dụng ASP.NET Core gọi API bên ngoài bằng phương thức async nhưng phía controller chặn bằng Task.Result; dưới tải cao thread pool cạn dần và độ trễ tăng bất thường.
Một ứng dụng desktop dùng await trong handler nút bấm nhưng thư viện phía dưới gọi .Wait trên tác vụ cần quay về UI SynchronizationContext; giao diện treo khi người dùng bấm lưu.
Một nhóm bọc lời gọi HttpClient.GetAsync trong Task.Run để làm cho API bất đồng bộ hơn, nhưng khi có hàng nghìn request số tác vụ và lần chuyển thread tăng mà throughput không cải thiện.
Một thư viện trả Task từ phương thức xử lý nhưng caller bỏ qua Task và tiếp tục ghi dữ liệu; exception phát sinh về sau không được quan sát đúng luồng nghiệp vụ.
Một service khởi chạy thao tác ghi cơ sở dữ liệu bằng async void trong hàm helper; caller không thể await hoàn tất và exception có thể làm ứng dụng dừng ngoài dự kiến.
Một hàm async có nhánh trả kết quả từ cache ngay và nhánh cần await truy vấn chậm; caller giả định mọi lần gọi đều hoàn tất bất đồng bộ trước khi các callback tiếp theo chạy.
Một thư viện sử dụng TaskCompletionSource để hoàn tất theo callback bên ngoài, nhưng callback chạy inline khi SetResult trong lúc đang giữ lock và tái nhập logic chưa sẵn sàng.
Một nhóm tạo Task bằng new Task rồi trả cho caller nhưng quên Start ở một đường đi; màn hình chờ vô hạn dù không có exception nào được ghi nhận.
Một API chạy đồng thời mười thao tác đọc độc lập bằng cách await từng lần ngay khi tạo Task; tổng thời gian gần bằng tổng độ trễ các endpoint thay vì độ trễ dài nhất.
Một màn hình tải dữ liệu hồ sơ và lịch sử bằng Task.WhenAll, nhưng một thao tác bị lỗi làm cả lệnh tổng hợp ném exception trong khi các thao tác khác đã hoàn tất thành công.
Một pipeline dùng Task.WhenAny để lấy kết quả đầu tiên nhưng không theo dõi các Task chưa thắng; những tác vụ còn lại tiếp tục gọi dịch vụ và giữ connection sau khi người dùng đã rời trang.
Một chương trình khởi tạo hàng chục nghìn Task cùng lúc để xử lý file, gây áp lực bộ nhớ và mở quá nhiều file handle dù mỗi công việc có ít CPU.
Một bộ xử lý muốn hoàn tất khi một trong ba dịch vụ phản hồi nhanh nhất, nhưng sau Task.WhenAny vẫn lấy Result của Task đầu tiên trong danh sách và vô tình chặn như cũ.
Một nhóm dùng Task.Delay với giá trị âm lấy từ cấu hình không được kiểm tra, khiến cơ chế retry lỗi ngay từ vòng đầu trên một số cấu hình triển khai.
Một service cần thử lại request có độ trễ tăng dần nhưng dùng Thread.Sleep trong phương thức async; lượng thread bị chiếm tăng mạnh khi upstream bị rate limit.
Một ứng dụng ghi log trạng thái task bằng cách so sánh IsCompleted với IsCompletedSuccessfully, rồi xử lý kết quả của Task bị hủy như thể đã trả về dữ liệu hợp lệ.
Một API xử lý nhiều tác vụ bằng ContinueWith nhưng không chỉ rõ scheduler và quy tắc xử lý lỗi; callback cập nhật UI chạy sai thread hoặc bỏ sót exception của task gốc.
Một hàm nhận Task trả về sau khi bắt đầu thao tác nhưng phần cập nhật trạng thái cuối lại nằm trong callback không được await; client nhận thành công khi công việc thực tế chưa xong.
Một service tạo nhiều Task lồng nhau từ Task.Factory.StartNew với async delegate nhưng chỉ quan sát Task ngoài, khiến exception ở bước await bên trong không được phát hiện.
Một công cụ CLI dùng async Task Main để đồng bộ dữ liệu, nhưng khi gặp lỗi chỉ ghi thông báo ra stdout rồi vẫn trả exit code 0 khiến lịch chạy hiểu nhầm là thành công.
Một hệ thống tạo fire-and-forget Task trên mỗi sự kiện và không ràng buộc vòng đời; khi dịch vụ shutdown nhiều công việc chưa kịp lưu dữ liệu hoặc báo lỗi.
Một ứng dụng console tạo worker dài hạn bằng Task.Run rồi kết thúc hàm Main ngay; tiến trình thoát trước khi worker ghi xong bản báo cáo trên đĩa.
Một component nhận Task đã hoàn thành nhưng callback continuation vẫn được lên lịch khác với giả định về thứ tự cập nhật UI; hai thao tác nối tiếp hiển thị trạng thái bị đảo.
Một thư viện công bố API bất đồng bộ nhưng bên trong thực hiện đọc file đồng bộ rất lâu trước await đầu tiên; gọi phương thức vẫn khóa UI tại thời điểm bắt đầu.
Một thao tác parse dữ liệu CPU nặng được viết dưới dạng async Task nhưng không có await và chạy đồng bộ toàn bộ; request khác cùng thread bị chặn dù tên phương thức có hậu tố Async.
Một ứng dụng tải file dùng HttpClient timeout nhưng sau khi hết thời gian vẫn tiếp tục giải nén trong Task khác; yêu cầu của người dùng đã hủy mà CPU còn bị sử dụng.
Một lớp client dùng ConfigureAwait(false) trong thư viện chung, nhưng callback sau await lại truy cập trực tiếp control của Windows Forms và gặp lỗi cross-thread.
Một ứng dụng UI dùng await trong vòng lặp để cập nhật progress, nhưng cập nhật control quá thường xuyên khiến message pump quá tải và hiệu suất thao tác giảm.
Một thư viện thiết kế ConfigureAwait(false) để tránh bắt context, nhưng caller nhầm rằng lựa chọn này tự bảo đảm không có deadlock ở các lớp đang block Task khác.
Một ứng dụng chạy trên ASP.NET Core giả định luôn có SynchronizationContext như UI và chẩn đoán mọi hiện tượng treo là deadlock do bắt context, bỏ qua khả năng cạn thread pool.
Một API có thao tác async trước và sau khi lấy lock dùng Monitor; luồng continuation chạy trên thread khác làm quy tắc sở hữu khóa bị vi phạm lúc thả lock.
Một tác vụ cần cập nhật nhiều field dùng chung, một số phần được thực hiện trước await và phần còn lại sau await; hai request xen vào làm object chứa trạng thái pha trộn.
Một dịch vụ xử lý dữ liệu theo từng lô và dùng Task.Yield trong mọi vòng lặp để tăng tính công bằng, nhưng scheduling overhead làm thời gian xử lý tăng đáng kể.
Một chương trình có nhiều callback CompletionSource chạy theo dữ liệu mạng; khi một callback hoàn tất ngay trong critical section, continuation gọi ngược lại phương thức lấy cùng semaphore.
Một service tái sử dụng cùng TaskCompletionSource cho hai lần nhận sự kiện, dẫn đến sự kiện lần sau cố hoàn tất trạng thái đã được đặt và ném InvalidOperationException.
Một module cần trả kết quả từ event của SDK cũ và dùng wrapper Task, nhưng event có thể được phát ngay trong lúc đăng ký nên một nhánh đánh mất kết quả đầu tiên.
Một listener cần hủy đăng ký event khi tác vụ wrapper thành công, lỗi hoặc bị hủy; implementation hiện tại chỉ gỡ handler khi thành công nên số callback tăng sau nhiều lần timeout.
Một API trả ValueTask cho đường cache nóng, nhưng caller lưu ValueTask để await lại nhiều lần; với nguồn IValueTaskSource tái sử dụng kết quả không còn hợp lệ.
Một thư viện chuyển Task thành ValueTask cho tất cả phương thức nhưng vẫn cấp phát Task bên trong, khiến code phức tạp hơn mà số allocation và throughput gần như không đổi.
Một chương trình dùng ValueTask từ pool cho thao tác đọc socket, nhưng consumer gọi AsTask và await ở nhiều nơi trong lúc nguồn có quy tắc chỉ tiêu thụ một lần.
Một ứng dụng thực hiện ghi file với async method nhận CancellationToken nhưng khi vòng đời request kết thúc không truyền token xuống stream, dữ liệu tiếp tục được ghi sau khi client hủy.
Một batch job tạo Task cho từng bản ghi rồi dùng WhenAll, nhưng hàng nghìn exception được gom lại và log thiếu ID tương ứng từng bản ghi nên khó chẩn đoán lỗi.
Một worker triển khai API đọc dữ liệu async nhưng caller dựa vào trạng thái IsCompleted kiểm tra ngay sau khi gọi, bỏ qua kết quả hợp lệ xuất hiện muộn và trả về dữ liệu trống.
Một service dùng Task.Run để cách ly lời gọi API không an toàn về thread, nhưng API đó lại yêu cầu thread affinity và phát sinh lỗi khi thread pool chọn worker khác.
Một bộ lập lịch thực hiện hai tác vụ ghi vào cùng một file bằng await độc lập; mỗi tác vụ hoàn thành đúng nhưng nội dung file cuối bị xen các đoạn theo thứ tự không mong đợi.
Một API trả IAsyncEnumerable để stream bản ghi theo lô nhưng query database chỉ được tạo khi consumer bắt đầu await foreach; caller giải phóng DbContext trước lúc enumerate thực tế.
Một client đọc async stream từ dịch vụ ngoài, nhưng thoát vòng await foreach giữa chừng mà không dọn đối tượng enumerator; connection vẫn bị giữ trong pool lâu hơn dự kiến.
Một ứng dụng dùng await foreach để xử lý hàng triệu message nhưng mỗi vòng lại lưu message vào List không giới hạn, làm ưu thế tiết kiệm bộ nhớ của streaming bị mất.
Một async iterator gọi API bên ngoài nhiều lần nhưng không truyền CancellationToken của consumer xuống các lời gọi I/O; người dùng hủy vòng lặp mà request nền vẫn tiếp diễn.
Một module cung cấp IAsyncEnumerable từ nguồn có thể lỗi giữa chừng, nhưng caller chỉ xử lý exception khi bắt đầu lấy enumerator và bỏ qua lỗi phát sinh ở MoveNextAsync.
Một async iterator đọc file từng phần rồi yield return dữ liệu, nhưng buffer được tái sử dụng trước khi consumer hoàn tất xử lý nên các phần đã trả đổi nội dung.
Một consumer dùng await foreach với dữ liệu mạng đến rất chậm, nhưng deadline tính từ lúc đăng ký nguồn không được áp dụng khi chờ phần tử kế tiếp.
Một async stream bao gói tài nguyên triển khai IAsyncDisposable nhưng caller chỉ gọi Dispose đồng bộ; quá trình flush và đóng kết nối không được chờ hoàn tất.
Một API xuất file lớn stream từng dòng nhưng thực hiện toàn bộ phép sort trong memory trước lần yield đầu, khiến thời gian chờ phần tử đầu gần bằng xử lý toàn bộ file.
Một thư viện chuyển một event source tốc độ cao thành IAsyncEnumerable nhưng không có cơ chế giới hạn buffer; khi consumer chậm, số event chờ tăng theo thời gian.
Một ứng dụng đọc nhiều async streams và ghép chúng bằng cách chờ tuần tự nguồn thứ nhất trước nguồn thứ hai; dữ liệu quan trọng đến từ nguồn sau bị trì hoãn không cần thiết.
Một client xử lý async stream với thao tác ghi database lâu ở mỗi item; throughput thấp nhưng producer vẫn đẩy dữ liệu liên tục và queue nội bộ ngày càng lớn.
Một trang dashboard theo dõi thiết bị dùng IAsyncEnumerable để cập nhật số đo, nhưng khi người dùng đóng trang callback không hủy luồng và socket vẫn mở.
Một async iterator được tạo từ đối tượng service có lifetime scoped nhưng enumerator được dùng trong background worker sau khi request kết thúc, gây lỗi đối tượng đã dispose.
Một nhóm tối ưu hiệu năng bằng ValueTask cho MoveNextAsync nhưng consumer cố await lại cùng lần MoveNextAsync khi xử lý lỗi, vượt quy tắc tiêu thụ của nguồn.
Một ứng dụng xử lý dữ liệu cảm biến theo thứ tự qua async stream nhưng cho nhiều consumer cùng enumerate đối tượng nguồn dùng chung, dẫn đến trạng thái đọc bị đan xen.
Một service dùng Channel không giới hạn để đưa dữ liệu từ endpoint vào worker, khi downstream chậm hàng đợi chiếm toàn bộ RAM dù producer không bị lỗi.
Một producer ghi vào bounded Channel bằng TryWrite rồi bỏ qua kết quả false; khi queue đầy, hàng nghìn thông điệp nghiệp vụ biến mất mà không có log.
Một ứng dụng dùng bounded Channel với FullMode DropOldest cho dữ liệu thanh toán, dẫn đến mất thông điệp cũ dù hợp đồng nghiệp vụ yêu cầu xử lý đủ và đúng thứ tự.
Một hệ thống thống kê realtime chọn DropWrite cho các số đo cũ nhưng không có metric số sự kiện bị bỏ, khiến dashboard hiển thị tốc độ thấp hơn thực tế mà không cảnh báo.
Một producer sử dụng WriteAsync khi channel đầy nhưng lại giữ mutex bảo vệ nguồn dữ liệu; consumer cần cùng mutex để giải phóng chỗ và toàn bộ pipeline bị deadlock.
Một pipeline đặt SingleReader=true cho channel để tối ưu, sau đó tăng số worker đọc lên bốn; các giả định ban đầu không còn phù hợp với cách truy cập mới.
Một hệ thống đặt SingleWriter=true cho channel nhưng hai producer cùng ghi trong đợt cao điểm; hiệu năng hoặc tính nhất quán bị ảnh hưởng bởi cấu hình không phản ánh thực tế.
Một producer liên tục dùng WaitToWriteAsync rồi ghi nhiều item, nhưng không xử lý trường hợp writer đã được complete trong lúc chờ, khiến lỗi shutdown xuất hiện ngẫu nhiên.
Một worker gọi ReadAllAsync trên ChannelReader nhưng producer không bao giờ gọi TryComplete; khi hết công việc, consumer vẫn chờ và tiến trình không kết thúc.
Một ChannelWriter hoàn tất bằng TryComplete ngay khi producer chính dừng nhưng producer phụ còn chạy; các task ghi của producer phụ bị từ chối và mất kết quả.
Một hệ thống dùng TryComplete với exception của producer nhưng consumer chỉ xử lý luồng kết thúc bình thường; lỗi từ upstream không được ghi nhận ở pipeline cuối.
Một channel có nhiều consumer, một consumer ném exception giữa xử lý item và dừng; message đã đọc ra khỏi queue không được ghi nhận kết quả hay phát lại.
Một service đóng channel khi user hủy request, nhưng các item đã enqueue trước đó cần được drain theo yêu cầu nghiệp vụ; shutdown hiện tại không định nghĩa số item được phép bỏ.
Một pipeline muốn bảo đảm từng người dùng được xử lý đúng thứ tự, nhưng tất cả sự kiện cùng đưa vào Channel có nhiều reader nên cập nhật bị áp dụng lệch thứ tự.
Một ứng dụng tách channel theo tenant để bảo toàn thứ tự, nhưng một tenant phát quá nhiều message làm channel của tenant đó chiếm phần lớn bộ nhớ và worker.
Một nhóm dùng Channel cho job queue bền vững giữa lần restart, nhưng khi container bị kill mọi item chưa xử lý trong bộ nhớ biến mất mà hệ thống không thể khôi phục.
Một consumer đọc batch từ channel và commit cả batch vào database; một item sai khiến batch rollback nhưng queue đã xóa các item, dẫn tới mất dữ liệu không phát lại.
Một hệ thống có producer kết thúc rất nhanh nhưng consumer xử lý chậm, channel bounded liên tục đầy và thời gian chờ WriteAsync được tính nhầm là CPU xử lý.
Một worker xử lý thông điệp với nhiều nhánh async nhưng một nhánh await việc enqueue lại cùng bounded channel; khi channel đầy và worker duy nhất chờ, pipeline tự khóa.
Một component gửi thông báo UI qua channel nhưng một vòng consumer luôn marshal từng message sang UI thread; tốc độ cao khiến hàng đợi message của UI tăng mất kiểm soát.
Một service kết hợp nhiều channel đầu vào và dùng ReadAsync tuần tự theo thứ tự cố định; một kênh ít dữ liệu làm chặn các kênh khác đang có backlog.
Một producer xử lý mất kết nối bằng cách tạo Channel mới nhưng các consumer vẫn đang chờ reader cũ; hệ thống có dữ liệu mới mà màn hình không nhận sự kiện.
Một hệ thống cần hỗ trợ hủy WaitToReadAsync nhưng chỉ truyền token cho vòng đọc cuối; khi shutdown, một consumer vẫn chờ ở thao tác chờ khác không có token.
Một ứng dụng dùng ChannelReader.TryRead trong vòng lặp bận khi queue rỗng, CPU tăng mạnh dù không có công việc; tải nền làm giảm hiệu năng các service khác.
Một pipeline dùng Channel để giảm đồng bộ nhưng trả ownership của object mutable từ producer sang consumer rồi producer vẫn sửa object; dữ liệu vẫn bị race ngoài chính queue.
Một service tạo Channel trong constructor và khởi động BackgroundService trong lúc DI chưa hoàn tất, khiến consumer đọc dữ liệu phụ thuộc vào dịch vụ khác chưa được khởi tạo.
Một bộ xử lý gửi kết quả từ nhiều worker vào channel output, nhưng người dùng yêu cầu thứ tự input còn output đến theo thời điểm hoàn tất; báo cáo sắp xếp sai.
Một nhóm benchmark Channel unbounded nhanh hơn bounded trên dữ liệu nhỏ rồi chọn cấu hình đó, nhưng production có producer đột biến gấp một trăm lần và RAM tăng.
Một API stream dữ liệu JSON qua network từ ChannelReader, nhưng khi client ngắt kết nối không hủy reader, khiến consumer tiếp tục chiếm worker và giữ tài nguyên.
Một ứng dụng nhận CancellationToken từ HTTP request nhưng chỉ kiểm tra IsCancellationRequested ở controller; các lời gọi database và mạng phía dưới vẫn chạy sau khi client ngắt.
Một worker nhận stop signal giữa lúc ghi nhiều bản ghi, nhưng xử lý việc hủy như một lỗi thông thường và rollback cả những thao tác đã được commit thành công trước đó.
Một client đặt timeout bằng CancellationTokenSource.CancelAfter, nhưng code dùng cùng token source cho các lần retry và những lần thử sau lập tức bị hủy vì deadline cũ.
Một service tạo linked cancellation token kết hợp shutdown và deadline của người dùng, nhưng hủy nguồn token quá sớm khiến callback đang dùng token thất bại không mong đợi.
Một tác vụ nhận yêu cầu hủy nhưng bên trong có vòng lặp CPU không quan sát token, làm nút dừng trên giao diện không có tác dụng cho tới khi xử lý xong toàn bộ batch.
Một thư viện bắt mọi OperationCanceledException và ghi thành lỗi hệ thống, khiến dashboard cảnh báo lỗi tăng mạnh khi người dùng chủ động hủy tải báo cáo.
Một consumer của Task.WhenAll bị hủy và chỉ theo dõi token của task tổng, nhưng các thao tác con không nhận token nên vẫn tiếp tục gọi dịch vụ sau khi trang đóng.
Một chương trình dùng CancellationTokenRegistration để giải phóng tài nguyên, nhưng callback chạy cùng lúc với hoàn tất bình thường và cả hai nhánh đều Dispose cùng resource.
Một lớp dùng CancellationTokenSource chung cho tất cả request và gọi Cancel khi một request timeout; nhiều yêu cầu không liên quan bị hủy theo ngoài ý muốn.
Một API đặt timeout bằng Task.WhenAny với Task.Delay nhưng quên hủy tác vụ thực tế khi delay thắng; khi nhiều request timeout, tác vụ cũ vẫn chiếm socket và bộ nhớ.
Một worker ném OperationCanceledException với token không tương ứng token tác vụ, khiến trạng thái canceled và faulted được phân loại khác kỳ vọng của caller.
Một batch job nhận Ctrl+C, nhưng chương trình thoát ngay khi nhận tín hiệu và không chờ các file đã mở được flush hoặc các giao dịch đang commit hoàn tất.
Một tác vụ tải dữ liệu cần huỷ giữa chừng nhưng nhiều tầng helper tự tạo CancellationToken.None, làm mất chuỗi truyền hủy dù phương thức public có nhận token.
Một service nhận yêu cầu hủy sau khi đã gửi giao dịch tài chính nhưng trước khi lưu kết quả; người dùng retry vì thấy cancelled và phát sinh giao dịch lặp.
Một thư viện bất đồng bộ dùng token từ một service có lifetime scoped, nhưng worker giữ token qua lúc scope kết thúc và cố đăng ký callback khi nguồn đã bị hủy.
Một scheduler nhận lệnh tạm dừng từ UI nhưng dùng Cancel cho cả job, làm job không thể tiếp tục tại điểm đã dừng như người dùng kỳ vọng.
Một chương trình dùng cancellation token để hủy chờ SemaphoreSlim.WaitAsync, nhưng sau khi bị hủy nhánh finally vẫn Release dù semaphore chưa cấp permit.
Một service giới hạn tối đa mười request đồng thời bằng SemaphoreSlim, nhưng một đường exception bỏ qua Release khiến hệ thống giảm dần số permit khả dụng.
Một nhóm đặt SemaphoreSlim với số lượng lớn để tối ưu I/O nhưng mỗi task sau khi lấy permit lại tạo thêm nhiều task con không giới hạn, khiến số kết nối thực tế vẫn vượt hạn mức.
Một producer giữ permit từ SemaphoreSlim trong toàn bộ thời gian chờ người dùng xác nhận, làm những request độc lập phải xếp hàng dù phần nghiệp vụ cần khóa chỉ rất ngắn.
Một màn hình gọi WaitAsync trên cùng SemaphoreSlim trong hai hàm lồng nhau mà không thả permit ở giữa; khi giới hạn là một, thao tác tự chờ chính mình.
Một ứng dụng dùng lock quanh việc kiểm tra và sửa Dictionary nhưng một code path mới lại đọc Dictionary không khóa; dữ liệu vẫn race dù writer đã dùng lock.
Một service cố dùng await trong critical section được bảo vệ bằng lock thông thường và đổi sang gọi .Wait bên trong lock; worker hoàn tất cần chính lock nên deadlock.
Một đối tượng cho phép hai thao tác ghi độc lập nhưng dùng một lock toàn cục cho cả tính toán dài; thời gian chờ khóa tăng theo số yêu cầu dù dữ liệu hiếm khi xung đột.
Một cache bảo vệ từng thao tác Get và Set bằng mutex riêng nhưng chuỗi đọc–sửa–ghi không nguyên tử; hai request đồng thời làm mất cập nhật của nhau.
Một chương trình dùng Monitor.Enter rồi ném exception trước khi Monitor.Exit, khiến các thread khác phải chờ mãi trên object sau khi nhánh lỗi đã trả về.
Một thư viện giữ lock A khi gọi callback plugin, plugin chờ một service đang giữ lock B và cần lock A; deadlock xảy ra chỉ với đúng chuỗi callback đặc biệt.
Một ứng dụng có hai lock cho tài khoản nguồn và đích, hai giao dịch chuyển tiền ngược nhau lấy khóa theo hai thứ tự khác nhau và bị deadlock dưới tải.
Một hàm dùng ReaderWriterLockSlim cho cache, nhưng trong lúc giữ read lock lại tìm cách lấy write lock để thêm kết quả khi miss; một số request bị kẹt khi cache chưa có key.
Một hệ thống chuyển sang ReaderWriterLockSlim để tối ưu đọc, nhưng writer chờ rất lâu dưới tải đọc liên tục và p99 latency của tác vụ cập nhật tăng mạnh.
Một thư viện cho phép caller nhận reference tới object trong cache rồi thả read lock; writer có thể thay object trong lúc caller vẫn dùng reference cũ.
Một bộ xử lý tính tổng dùng biến static cập nhật qua phép tăng thường trên nhiều thread; khi chạy Parallel.ForEach số kết quả mất đi tăng theo mức độ song song.
Một ứng dụng đổi biến đếm sang Interlocked.Increment và coi cả List chứa event cũng đã an toàn, nhưng nhiều worker cùng Add làm hỏng cấu trúc List.
Một thuật toán check số tồn kho rồi Interlocked.Decrement riêng rẽ, không kết hợp được điều kiện không âm; nhiều request đồng thời làm số tồn kho xuống dưới không.
Một service lưu trạng thái phiên bản và dữ liệu trong hai biến atomic riêng, consumer đọc ra trạng thái phiên bản mới nhưng dữ liệu cũ vì không có snapshot thống nhất.
Một nhóm dùng ConcurrentDictionary.GetOrAdd để khởi tạo resource bên ngoài, nhưng value factory có side effect và chạy nhiều lần đồng thời cho cùng một key.
Một cache dùng ConcurrentDictionary để lưu object mutable rồi nhiều worker sửa field trong object mà không đồng bộ; collection an toàn không làm giá trị bên trong an toàn.
Một chương trình dùng ConcurrentQueue kết hợp kiểm tra IsEmpty và TryDequeue rồi giả định hai thao tác nguyên tử với nhau; consumer khác lấy item giữa hai bước.
Một hệ thống đọc Count của ConcurrentDictionary để quyết định có nhận thêm công việc, nhưng lượng item thay đổi ngay sau phép đếm nên cơ chế giới hạn capacity không hoạt động.
Một ứng dụng dùng Interlocked.CompareExchange để thiết lập chỉ một lần nhưng sau khi thắng CAS chưa hoàn tất khởi tạo object; thread khác thấy pointer đã công bố và dùng trạng thái chưa sẵn sàng.
Một cấu trúc dữ liệu lock-free thay pointer tới object mới bằng Interlocked.Exchange nhưng giải phóng object cũ ngay, khiến reader chưa hoàn tất truy cập gặp use-after-free.
Một chương trình lưu biến cấu hình với Volatile.Write và đọc Volatile.Read nhưng hai field liên quan vẫn được cập nhật riêng; caller nhận cấu hình không nhất quán giữa các thế hệ.
Một cache lazy initialization dùng double-checked locking trên nhiều field nhưng chỉ kiểm tra một cờ không đồng bộ trước khóa; bản Release thỉnh thoảng nhận object chưa hoàn chỉnh.
Một API dùng AsyncLocal để gắn correlation ID qua async flow, nhưng một background task fire-and-forget kế thừa execution context của request và ghi log ID cũ sau khi request kết thúc.
Một worker pool dùng ThreadLocal để lưu dữ liệu theo request, nhưng continuation sau await có thể chạy ở thread khác nên dữ liệu không còn thuộc request hiện tại.
Một dịch vụ dùng Parallel.ForEach để gọi async API bằng lambda async, nhưng vòng lặp kết thúc trước khi các request hoàn tất và exception của chúng không được tổng hợp.
Một ứng dụng chuyển xử lý hàng nghìn tài liệu sang Parallel.ForEachAsync nhưng không đặt giới hạn song song phù hợp, khiến database nhận quá nhiều truy vấn cùng lúc.
Một nhóm song song hóa phép biến đổi CPU bằng Task.Run cho từng phần tử rất nhỏ, nhưng overhead lập lịch lớn hơn thời gian xử lý và throughput giảm.
Một service dùng MaxDegreeOfParallelism bằng số core cho công việc chờ mạng, nhưng lượng I/O đồng thời không phù hợp với giới hạn endpoint và latency tăng đột ngột.
Một pipeline xử lý file theo thứ tự đầu vào bằng Parallel.ForEachAsync, nhưng các kết quả được ghi ngay khi tác vụ hoàn tất nên thứ tự trong báo cáo bị đảo.
Một ứng dụng tạo task con bên trong mỗi vòng xử lý song song mà không giới hạn chúng; số công việc thực chạy vượt MaxDegreeOfParallelism mà nhóm tưởng đã áp.
Một batch job tải dữ liệu từ nhiều nguồn và dùng Task.WhenAll cho tất cả, nhưng số file descriptors và socket đồng thời vượt giới hạn môi trường container.
Một thư viện gộp các phép tính bằng Parallel.For nhưng code xử lý dùng chung Random instance mutable mà không đồng bộ, khiến kết quả bất thường ở tải cao.
Một chương trình tổng hợp số thực từ nhiều thread vào cùng biến qua phép cộng thường, tạo kết quả không lặp lại ngay cả khi dữ liệu đầu vào giống nhau.
Một service dùng Parallel.For với delegate có thể ném exception, nhưng nhánh gọi chỉ ghi nhận lỗi đầu tiên và không xử lý các phần đã hoàn tất hoặc còn đang chạy.
Một ứng dụng muốn giữ thứ tự nhập liệu khi xử lý song song nhưng dùng ConcurrentBag cho kết quả, làm thứ tự trình bày thay đổi giữa các lần chạy.
Một worker tạo Task.Run bên trong callback của ThreadPool chỉ để gọi một hàm đồng bộ rất ngắn, khiến queue công việc tăng mà không có lợi ích xử lý thực.
Một API có nhiều request đồng thời đều gọi .Result lên thao tác I/O, khiến thread pool starvation và CPU lại thấp; nhóm nhầm đó là nghẽn database.
Một dịch vụ có hàng nghìn tác vụ đang chờ SemaphoreSlim nhưng cảnh báo chỉ đo CPU, không theo dõi độ dài queue và thời gian chờ permit nên phát hiện nghẽn quá muộn.
Một web service không đặt giới hạn concurrency cho dependency chậm; khi upstream tăng latency, số request đang chờ tăng theo và chiếm cạn memory của ứng dụng.
Một hệ thống dùng Timer để chạy tác vụ đồng bộ dữ liệu mỗi phút, nhưng công việc thường lâu hơn một phút nên callback hai lượt chồng nhau và cùng ghi database.
Một worker dùng PeriodicTimer để poll trạng thái nhưng bỏ quên xử lý exception ở một vòng; background loop ngừng hoạt động trong khi service vẫn báo healthy.
Một nhóm lập lịch retry bằng Task.Delay cố định cho mọi request lỗi, khiến nhiều tác vụ tỉnh dậy cùng lúc và tạo đợt tải đột biến tới upstream vừa phục hồi.
Một service có ba tầng retry mỗi tầng tự áp toàn bộ deadline, làm tác vụ vượt thời gian tổng và các request bị hủy vẫn còn gọi mạng.
Một chương trình hủy batch khi một thao tác quan trọng lỗi, nhưng các task đang chạy vẫn commit side effect; báo cáo cuối coi toàn bộ batch đã rollback.
Một ứng dụng dùng BackgroundService để xử lý queue nhưng ExecuteAsync thực hiện đoạn mã blocking dài trước await đầu tiên, làm startup và shutdown của host bị trì hoãn.
Một worker được đăng ký là singleton nhưng giữ trực tiếp service scoped được tạo lúc startup; sau nhiều job, DbContext và dữ liệu request được dùng sai lifetime.
Một hosted service hủy token khi stop nhưng vẫn dispose ChannelWriter trước khi các producer khác dừng, khiến tác vụ ghi đang hoạt động nhận lỗi đóng channel.
Một batch processor xử lý job qua nhiều giai đoạn nhưng báo trạng thái hoàn tất khi task điều phối kết thúc, trong khi các task con fire-and-forget vẫn chưa commit.
Một service sử dụng queue trong bộ nhớ để xử lý đơn hàng sau response HTTP 202, nhưng khi ứng dụng restart các job chưa thực thi bị mất mà không có cơ chế phục hồi.
Một nhóm thêm distributed lock bên ngoài service nhưng vẫn dùng SemaphoreSlim như thể nó đồng bộ giữa các process; khi scale thành ba instance, dữ liệu chung bị sửa trùng.
Một API trả về trạng thái đã cập nhật ngay khi enqueue task vào worker, nhưng worker có thể thất bại và không có trạng thái job để client biết kết quả thực.
Một chương trình dùng IProgress<T> cập nhật UI từ worker, nhưng callback nhận hàng chục nghìn thông báo mỗi giây khiến UI thread bận render và bị lag.
Một thư viện cố chụp ExecutionContext cho mọi callback để giữ correlation ID, nhưng một số công việc dài hạn tiếp tục dùng thông tin người dùng của request đã kết thúc.
Một service SuppressFlow của ExecutionContext để giảm chi phí rồi tạo tác vụ xử lý nghiệp vụ; log của task mới mất trace ID khiến việc theo dõi chuỗi request bị đứt.
Một desktop app dùng TaskScheduler.FromCurrentSynchronizationContext cho continuation nhưng tạo scheduler từ worker thread không có UI context, gây lỗi chỉ ở nhánh gọi gián tiếp.
Một worker pool cập nhật một ConcurrentDictionary an toàn nhưng giá trị chứa List mutable; trong lúc một task thêm phần tử task khác duyệt list và lỗi bất thường.
Một ứng dụng dùng lock trên một đối tượng có thể bị thay tham chiếu theo cấu hình runtime; hai thread vô tình lấy hai monitor khác nhau nên không còn bảo vệ cùng dữ liệu.
Một nhóm dùng một semaphore toàn cục cho cả truy vấn nhanh và báo cáo nặng, khiến tác vụ nhanh phải chờ sau các báo cáo nhiều phút dù dùng tài nguyên khác nhau.
Một service lưu semaphore trong dictionary theo user ID nhưng không có cơ chế dọn khi user ngừng hoạt động; lượng object đồng bộ giữ lại tăng theo thời gian.
Một ứng dụng retry thao tác thanh toán sau OperationCanceledException mà không xác định giao dịch đã commit hay chưa, khiến việc hủy và phát lại có thể tạo hai thanh toán.
Một nhóm viết unit test bằng Task.Delay để chờ job nền hoàn tất; test qua trên laptop nhưng flaky trên CI chậm vì không đợi theo trạng thái hoàn thành thực.
Một test dùng TaskCompletionSource để kiểm soát thời điểm hai tác vụ giao nhau, nhưng quên RunContinuationsAsynchronously và continuation được chạy trong nhánh giữ khóa của test.
Một bài kiểm thử chỉ chạy một producer và một consumer, không bao phủ hai producer cùng ghi bounded Channel nên lỗi thứ tự và áp lực queue chỉ xuất hiện ngoài production.
Một bộ test giả lập timeout của service ngoài nhưng không xác minh tác vụ còn chạy đã được hủy, khiến test báo qua dù socket vẫn bị giữ sau khi response trả lỗi.
Một ứng dụng gặp deadlock hiếm và chỉ lưu stack trace của request đang treo; không có thông tin các thread khác, lock ownership hoặc Task dependencies để xác định vòng chờ.
Một nhóm dùng dotnet-counters để theo dõi thread pool queue length, worker count và exception rate, nhưng chỉ nhìn CPU nên chẩn đoán sai sự cố starvation là thiếu phần cứng.
Một service cần điều tra độ trễ async bằng dotnet-trace, nhưng hoạt động của các Task trải qua nhiều thread và log không có correlation ID nên khó ghép timeline.
Một công cụ phân tích memory dump cho thấy hàng nghìn Task đang chờ cùng semaphore, nhưng dashboard chỉ đo số request đã hoàn tất và bỏ qua số lượng tác vụ tồn đọng.
Một nhóm benchmark phiên bản lock-free trên máy nhàn rỗi, nhưng production có CPU quota và thread pool oversubscription khiến busy-wait làm p99 latency tăng mạnh.
