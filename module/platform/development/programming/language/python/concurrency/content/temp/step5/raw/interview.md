Khi một dịch vụ Python vừa gọi API mạng vừa xử lý nén dữ liệu CPU nặng, bạn sẽ xác định phần nào nên chạy bằng thread và phần nào cần process để đo lợi ích thực tế như thế nào?
Nếu tăng số lượng Thread trong chương trình CPython truyền thống mà thời gian tính toán thuần Python không giảm, bạn sẽ giải thích vai trò của GIL và kiểm tra bằng phép đo nào?
Khi chuyển ứng dụng từ CPython có GIL sang bản build hỗ trợ free-threading, bạn sẽ rà soát những giả định về an toàn dữ liệu chia sẻ và thư viện mở rộng như thế nào?
Với một thư viện C mở rộng có thể nhả GIL lúc tính toán, bạn sẽ kiểm chứng liệu nhiều thread Python thực sự chạy song song trên nhiều lõi CPU như thế nào?
Khi nhiều thread cùng tăng bộ đếm và ghi danh sách sự kiện, bạn sẽ xác định đâu là phép toán cần đồng bộ và tránh dựa vào tính nguyên tử ngẫu nhiên của bytecode ra sao?
Nếu một thread đọc cấu hình gồm nhiều trường trong lúc thread khác thay cấu hình, bạn sẽ thiết kế snapshot hoặc vùng khóa để không đọc trạng thái nửa cũ nửa mới như thế nào?
Khi xây worker đọc dữ liệu từ socket, bạn sẽ quy định vòng đời thread, điều kiện thức dậy và cách ngắt một thao tác I/O đang chờ lúc shutdown như thế nào?
Với thread được tạo trong hàm xử lý request, bạn sẽ xác định quyền sở hữu dữ liệu đầu vào và tránh thread truy cập tài nguyên scoped đã đóng như thế nào?
Nếu một ứng dụng khởi tạo daemon thread để ghi dữ liệu quan trọng ra file, bạn sẽ đánh giá nguy cơ tiến trình kết thúc trước khi flush và thử nghiệm graceful shutdown ra sao?
Khi một non-daemon thread không thoát sau khi người dùng đóng ứng dụng, bạn sẽ dùng join, tín hiệu dừng và giới hạn thời gian chờ để tìm nguyên nhân như thế nào?
Nếu một thread worker ném exception giữa lúc xử lý công việc, bạn sẽ tổ chức logging, thông báo lỗi cho caller và trạng thái hàng đợi còn lại như thế nào?
Khi một API trả kết quả bất đồng bộ từ thread nhưng caller không theo dõi handle hay Future, bạn sẽ thiết kế cơ chế quan sát lỗi và hoàn tất thay vì fire-and-forget như thế nào?
Với thread nhận callback chứa object mutable, bạn sẽ xác định thời điểm object được sao chép hoặc chuyển quyền quản lý để tránh ghi đồng thời như thế nào?
Nếu thread A giữ Lock rồi gọi callback của plugin có thể vào lại cùng API, bạn sẽ phân tích khả năng self-deadlock và cách sửa contract callback như thế nào?
Khi hai thread cần khóa hai tài khoản để chuyển tiền theo hai hướng ngược nhau, bạn sẽ thiết kế thứ tự lấy khóa ổn định để ngăn deadlock như thế nào?
Nếu một hàm dùng RLock để cho phép lời gọi lồng nhau, bạn sẽ đánh giá liệu dữ liệu trung gian có thể bị quan sát sai và việc dùng khóa tái nhập có cần thiết như thế nào?
Khi xử lý transaction cập nhật nhiều field, bạn sẽ xác định vùng critical section tối thiểu và cách giữ invariant thay vì chỉ khóa từng phép gán như thế nào?
Với một cache có lượng đọc lớn và ít thay đổi, bạn sẽ cân nhắc lock, immutable snapshot hoặc copy-on-write và thiết kế benchmark tranh chấp như thế nào?
Nếu một thread giữ mutex trong lúc gọi HTTP API có độ trễ không ổn định, bạn sẽ tổ chức lại công việc để các request khác không phải chờ tài nguyên bên ngoài như thế nào?
Khi đọc một dictionary cùng lúc thread khác thêm hoặc xóa khóa, bạn sẽ kiểm chứng tính an toàn của chương trình mà không dựa vào kết quả chạy thử ngắn như thế nào?
Nếu một worker dùng Condition để chờ queue có phần tử, bạn sẽ viết predicate thế nào để chống wakeup giả và việc notify xảy ra trước khi bắt đầu wait như thế nào?
Khi nhiều producer gửi thông báo có dữ liệu mới đến một Condition, bạn sẽ quyết định notify hay notify_all và kiểm tra chi phí đánh thức thừa như thế nào?
Nếu một thread chờ Condition khi ứng dụng đã bắt đầu shutdown, bạn sẽ kết hợp predicate về trạng thái dừng và tín hiệu đánh thức để tránh kẹt như thế nào?
Với Semaphore giới hạn số kết nối tới dịch vụ ngoài, bạn sẽ bảo đảm release permit ở nhánh exception hoặc timeout và kiểm thử rò rỉ permit ra sao?
Khi một ThreadPoolExecutor có quá ít worker và task cha đợi Future của task con cùng pool, bạn sẽ tìm dấu hiệu thread starvation hoặc deadlock như thế nào?
Nếu một task dài chiếm toàn bộ worker của ThreadPoolExecutor, bạn sẽ thiết kế tách pool hoặc ưu tiên hàng đợi để request ngắn không bị chờ quá lâu như thế nào?
Khi dùng executor.map với nguồn dữ liệu rất lớn, bạn sẽ đánh giá cách nhiệm vụ được nạp, bộ nhớ và khả năng giới hạn số công việc đang chờ như thế nào?
Nếu sử dụng executor.submit và as_completed cho nhiều request, bạn sẽ giữ ánh xạ Future đến ID công việc và xuất kết quả theo thứ tự mong muốn như thế nào?
Khi một Future bị cancel trước lúc worker bắt đầu, bạn sẽ phân biệt hủy thành công với trạng thái đang chạy và đảm bảo cleanup của công việc như thế nào?
Nếu ThreadPoolExecutor được quản lý bằng context manager, bạn sẽ xác định hành vi chờ khi thoát scope và cách tránh request bị treo ở shutdown như thế nào?
Khi thiết kế timeout cho Future.result, bạn sẽ giải thích sự khác biệt giữa ngừng chờ và thực sự dừng hàm đang chạy trên thread như thế nào?
Với tác vụ I/O có thể kẹt lâu, bạn sẽ kết hợp socket timeout, Event dừng và shutdown executor để không giữ thread vĩnh viễn như thế nào?
Nếu một ứng dụng bắt đầu thread mới ở mỗi lần retry request lỗi, bạn sẽ đặt giới hạn số thread, backoff và metric hàng đợi để tránh bùng nổ tài nguyên như thế nào?
Khi worker nhận dữ liệu qua queue.Queue có maxsize, bạn sẽ phân tích backpressure, cách timeout khi put và hành vi producer lúc queue đã đầy như thế nào?
Nếu một consumer gọi queue.get rồi ném exception trước task_done, bạn sẽ phát hiện vì sao queue.join không bao giờ kết thúc và thiết kế cleanup ra sao?
Khi nhiều consumer dùng sentinel để dừng, bạn sẽ xác định số sentinel cần phát và trình tự đóng producer để không bỏ sót phần tử chưa xử lý như thế nào?
Với SimpleQueue và Queue giới hạn dung lượng, bạn sẽ lựa chọn theo yêu cầu backpressure, trạng thái hoàn tất và nguy cơ tăng bộ nhớ như thế nào?
Nếu một pipeline có các bước xử lý khác tốc độ, bạn sẽ đo chiều dài queue, thời gian chờ và throughput ở từng bước trước khi tăng số thread như thế nào?
Khi dùng threading.local lưu ngữ cảnh của request trong thread pool, bạn sẽ xác định rủi ro dữ liệu còn sót khi thread được dùng lại cho người khác như thế nào?
Nếu một thư viện đồng bộ yêu cầu được gọi từ đúng thread đã khởi tạo, bạn sẽ thiết kế cơ chế gửi lệnh qua queue thay vì gọi trực tiếp từ worker khác như thế nào?
Khi nhiều thread ghi log vào cùng một file, bạn sẽ xác định mức độ bảo đảm thứ tự sự kiện và trường hợp cần cấu trúc log có correlation ID như thế nào?
Với một Barrier chờ nhiều worker hoàn tất pha tính toán, bạn sẽ xử lý worker bị lỗi hoặc timeout để các worker còn lại không chờ vô hạn như thế nào?
Nếu một Event biểu thị trạng thái sẵn sàng, bạn sẽ phân biệt Event với Queue khi cần giữ từng thông báo chứ không chỉ một cờ trạng thái như thế nào?
Khi thư viện C được gọi từ nhiều thread Python có hàm không thread-safe, bạn sẽ thiết kế wrapper đồng bộ hoặc cách ly instance để tránh lỗi như thế nào?
Nếu chương trình có nhiều hoạt động I/O và CPU nhưng GIL gây hiểu nhầm kết quả benchmark, bạn sẽ phân tích wall time, CPU time và số lõi sử dụng như thế nào?
Khi lựa chọn ProcessPoolExecutor cho một phép tính CPU nặng, bạn sẽ xác định ngưỡng kích thước công việc đủ lớn để bù chi phí tạo process và trao đổi dữ liệu như thế nào?
Nếu một chương trình multiprocessing chạy được trên Linux nhưng lỗi lúc khởi chạy worker ở Windows, bạn sẽ phân tích cơ chế spawn, module import và main guard như thế nào?
Khi sử dụng multiprocessing với start method fork trong tiến trình đã có nhiều thread, bạn sẽ đánh giá các rủi ro kế thừa lock và trạng thái thư viện như thế nào?
Với các start method spawn, fork và forkserver, bạn sẽ so sánh tốc độ khởi động, khả năng chia sẻ trạng thái và tính phù hợp đa nền tảng như thế nào?
Nếu một hàm đưa vào process pool là closure giữ đối tượng không pickle được, bạn sẽ thiết kế lại ranh giới dữ liệu và kiểm chứng task được serialize ra sao?
Khi chuyển một mảng NumPy rất lớn cho mỗi process worker, bạn sẽ đo overhead serialization và cân nhắc shared memory hoặc phân vùng input như thế nào?
Với multiprocessing.Queue chuyển message giữa các process, bạn sẽ xác định quyền đóng queue, tín hiệu dừng và cách xử lý khi consumer chết giữa chừng như thế nào?
Nếu nhiều process ghi trực tiếp vào cùng một tệp kết quả, bạn sẽ kiểm tra thứ tự, nguyên tử của thao tác ghi và lựa chọn mô hình writer chuyên trách như thế nào?
Khi một worker process bị kill trong lúc giữ lock dùng chung, bạn sẽ đánh giá khả năng phục hồi trạng thái dữ liệu và quy tắc tránh kẹt các process còn lại như thế nào?
Với multiprocessing.Value và Array, bạn sẽ xác định các thao tác đọc–sửa–ghi cần khóa riêng và kiểm chứng kết quả khi tăng số worker như thế nào?
Nếu một chương trình truyền mutable object qua multiprocessing.Queue rồi tiếp tục sửa object ở producer, bạn sẽ giải thích lúc nào consumer nhận bản sao và kiểm tra ra sao?
Khi thiết kế API worker dùng shared_memory cho ảnh lớn, bạn sẽ quản lý tên segment, quyền sở hữu, close và unlink khi một worker thất bại như thế nào?
Với bộ nhớ chia sẻ giữa các process, bạn sẽ phân biệt việc một vùng có thể truy cập đồng thời với việc các cập nhật vào vùng đó là thread/process-safe như thế nào?
Nếu ProcessPoolExecutor đột nhiên trả BrokenProcessPool khi chạy tải lớn, bạn sẽ xác định khả năng worker crash, OOM hoặc lỗi native extension như thế nào?
Khi một task process pool trả về object rất lớn, bạn sẽ so sánh chi phí trả kết quả với cách worker ghi ra kho lưu trữ rồi trả metadata như thế nào?
Với ma trận lớn chia thành nhiều block xử lý độc lập, bạn sẽ thiết kế chunk size và kiểm chứng không mất block hoặc trùng vùng tính toán như thế nào?
Nếu một task ngắn được submit hàng triệu lần vào process pool, bạn sẽ đánh giá batching, kích thước hàng đợi và overhead IPC thay vì chỉ tăng worker như thế nào?
Khi các process dùng chung một multiprocessing.Manager dictionary, bạn sẽ đo chi phí proxy calls và cân nhắc chuyển sang gom dữ liệu tại một tiến trình như thế nào?
Với công việc xử lý tệp nhiều gigabyte, bạn sẽ quyết định process nào sở hữu file handle và cách phân vùng offset để tránh tranh chấp đọc như thế nào?
Nếu một pipeline đọc dữ liệu bằng thread rồi phân tích bằng process, bạn sẽ thiết kế queue trung gian, giới hạn memory và chính sách backpressure như thế nào?
Khi dùng ProcessPoolExecutor trên môi trường notebook tương tác, bạn sẽ phân tích giới hạn importability của callable và cách chạy thử trong module độc lập như thế nào?
Nếu process pool được tạo trong một thư viện có thể được import bởi worker child, bạn sẽ ngăn việc pool tự sinh thêm pool khi module được import lại như thế nào?
Với một worker tính toán cần thư viện native không thread-safe nhưng an toàn theo process, bạn sẽ xác định chiến lược cách ly và chi phí tài nguyên ra sao?
Khi một process nhận tín hiệu shutdown trước khi hoàn tất ghi checkpoint, bạn sẽ thiết kế thứ tự đóng tài nguyên, flush và báo trạng thái cho parent như thế nào?
Nếu một process con bị terminate khi đang sử dụng Queue, bạn sẽ kiểm tra trạng thái các message chưa flush và nguy cơ queue bị hỏng như thế nào?
Khi dùng executor.shutdown với cancel_futures, bạn sẽ phân biệt tác vụ đang chờ, đang chạy và đã hoàn thành để mô tả hành vi hủy như thế nào?
Với multiprocessing.Pool imap_unordered, bạn sẽ ghép kết quả về đúng ID đầu vào và kiểm chứng đầu ra không phụ thuộc thứ tự hoàn thành như thế nào?
Nếu bài toán cần tính tổng số thực song song, bạn sẽ đánh giá sai khác do thứ tự cộng và đặt tolerance kiểm thử theo yêu cầu nghiệp vụ như thế nào?
Khi cần thực thi tác vụ CPU dưới CPU quota của container, bạn sẽ chọn số worker dựa trên phép đo thực tế và tránh oversubscription như thế nào?
Với một tiến trình tiêu thụ bộ nhớ tăng qua mỗi job, bạn sẽ thiết kế giới hạn số tác vụ một worker phục vụ và đo lại memory footprint như thế nào?
Nếu một task process pool bị treo vì thư viện native blocking, bạn sẽ phân biệt timeout khi chờ Future với biện pháp thật sự kết thúc worker như thế nào?
Khi dùng tín hiệu hoặc terminate để dừng process đang ghi dữ liệu chung, bạn sẽ đánh giá rủi ro mất tính nguyên tử và thiết kế checkpoint phục hồi như thế nào?
Với các process cập nhật shared counter, bạn sẽ kiểm tra phép increment có thực sự nguyên tử và sử dụng synchronization primitive phù hợp như thế nào?
Nếu hệ thống phải truyền exception từ process worker về parent, bạn sẽ thiết kế nội dung lỗi, traceback và dữ liệu nhạy cảm không được log như thế nào?
Khi một tiến trình đọc log qua Pipe trong lúc parent không consume kịp, bạn sẽ phân tích khả năng buffer đầy làm child bị block và sửa giao thức như thế nào?
Với chương trình chia sẻ dữ liệu lớn chỉ để đọc, bạn sẽ so sánh memory mapping, shared memory và copy-on-write về tính di động và vòng đời như thế nào?
Nếu một producer enqueue job nhanh hơn process pool có thể xử lý, bạn sẽ đặt giới hạn hàng đợi và quy tắc từ chối để tránh tích tụ serialization memory như thế nào?
Khi process worker dùng random seed mặc định sau fork, bạn sẽ kiểm tra khả năng các worker sinh chuỗi giống nhau và thiết kế cách khởi tạo seed ra sao?
Với phép xử lý đa giai đoạn có phụ thuộc dữ liệu, bạn sẽ xác định bước nào có thể tách process song song và điểm đồng bộ kết quả như thế nào?
Nếu một thư viện dùng global cache được khởi tạo ở parent, bạn sẽ đánh giá liệu child process thực sự chia sẻ cập nhật cache đó hay chỉ có snapshot riêng như thế nào?
Khi ứng dụng hỗ trợ Windows, macOS và Linux, bạn sẽ thiết kế bộ test khởi chạy process và truyền dữ liệu để phát hiện giả định chỉ đúng một hệ điều hành như thế nào?
Với thao tác map trên nguồn dữ liệu có số lượng item rất lớn, bạn sẽ chọn giữa eager submit và iterator tiêu thụ dần để giới hạn bộ nhớ như thế nào?
Nếu một process worker phát sinh lỗi với dữ liệu cụ thể nhưng các worker khác vẫn chạy, bạn sẽ xây cơ chế thu kết quả từng item và phân loại lỗi không làm mất kết quả còn lại như thế nào?
Khi một chương trình kết hợp multiprocessing với thư viện BLAS tự tạo nhiều thread, bạn sẽ kiểm tra số worker nhân với số thread nội bộ và đo ảnh hưởng quá tải CPU như thế nào?
Với yêu cầu giảm tổng thời gian xử lý bằng process pool, bạn sẽ xây benchmark so sánh tuần tự, thread và process theo wall time, throughput và peak memory như thế nào?
Khi một ứng dụng phải gọi hàng trăm API mạng bằng asyncio, bạn sẽ mô tả event loop điều phối các coroutine chờ I/O khác với việc tạo hàng trăm thread như thế nào?
Nếu một hàm được định nghĩa bằng async def nhưng bên trong chạy một vòng tính toán CPU rất dài không await, bạn sẽ giải thích vì sao event loop bị chặn và cách đo ra sao?
Khi một coroutine gọi time.sleep thay vì asyncio.sleep, bạn sẽ nhận biết tác động đến các task còn lại và thiết kế test lịch chạy như thế nào?
Với coroutine được tạo ra nhưng không được await hoặc lên lịch bằng create_task, bạn sẽ xác định lỗi vòng đời và cách kiểm tra cảnh báo runtime như thế nào?
Nếu một service tạo Task bằng asyncio.create_task rồi bỏ tham chiếu, bạn sẽ thiết kế quyền sở hữu, quan sát exception và dừng tác vụ nền an toàn như thế nào?
Khi dùng asyncio.run cho điểm vào ứng dụng, bạn sẽ phân biệt việc quản lý event loop với gọi asyncio.run lồng bên trong một loop đang chạy như thế nào?
Với asyncio.gather chạy nhiều coroutine, bạn sẽ xác định hành vi khi một task lỗi và cách thu kết quả hay lỗi của từng task còn lại như thế nào?
Nếu chuyển sang asyncio.TaskGroup để quản lý tác vụ có quan hệ cha con, bạn sẽ mô tả cách lỗi một task ảnh hưởng việc hủy các task khác trong nhóm như thế nào?
Khi một task trong TaskGroup ném lỗi trong lúc các task khác đang cleanup, bạn sẽ thiết kế xử lý ExceptionGroup và giữ nguyên ngữ cảnh lỗi gốc như thế nào?
Nếu một nhóm cần kết quả ngay khi từng request hoàn tất thay vì đợi tất cả, bạn sẽ dùng as_completed hoặc cơ chế tương đương và kiểm soát thứ tự kết quả như thế nào?
Khi một tác vụ asyncio bị cancel trong lúc await đọc socket, bạn sẽ tổ chức try/finally để đóng stream và phân biệt hủy với lỗi mạng như thế nào?
Nếu một coroutine bắt CancelledError rồi không truyền tiếp hoặc không xử lý trạng thái hủy hợp lệ, bạn sẽ phân tích ảnh hưởng đến TaskGroup và shutdown như thế nào?
Với asyncio.wait_for hoặc asyncio.timeout, bạn sẽ phân biệt tác vụ bị hủy do timeout với việc chỉ dừng chờ và xác minh cleanup tài nguyên như thế nào?
Khi dùng asyncio.shield để bảo vệ bước commit ngắn, bạn sẽ xác định phần nào vẫn có thể bị hủy và cách chờ công việc bảo vệ hoàn tất như thế nào?
Nếu một coroutine được retry sau timeout nhưng vẫn dùng Task hoặc stream cũ, bạn sẽ kiểm tra state và tạo lại tài nguyên sao cho lần thử tiếp theo độc lập như thế nào?
Khi cần giới hạn tối đa mười request HTTP bất đồng bộ cùng lúc, bạn sẽ dùng asyncio.Semaphore và đo số request thực đang chạy để xác minh giới hạn như thế nào?
Nếu một coroutine chiếm semaphore rồi await một tác vụ có thể chờ vô thời hạn, bạn sẽ kết hợp deadline và cleanup để không làm thiếu permit như thế nào?
Khi coroutine A giữ asyncio.Lock và chờ B trong khi B cũng cần lock đó, bạn sẽ phân tích deadlock dù toàn bộ logic chạy trên một OS thread như thế nào?
Với asyncio.Lock bảo vệ nhiều trường cấu hình, bạn sẽ xác định critical section trước và sau await để không đọc một snapshot bị thay đổi giữa chừng như thế nào?
Nếu một module dùng threading.Lock từ coroutine và giữ khóa trong lúc await, bạn sẽ đánh giá khả năng chặn event loop hoặc gây deadlock và phương án thay thế như thế nào?
Khi nhiều coroutine đọc một object mutable nhưng chỉ một coroutine cập nhật, bạn sẽ chỉ ra điểm yield nào có thể gây interleaving và cách viết test xác nhận invariant như thế nào?
Với asyncio.Event báo dữ liệu sẵn sàng, bạn sẽ phân biệt cờ trạng thái với hàng đợi chứa từng thông điệp và thử trường hợp nhiều sự kiện liên tiếp như thế nào?
Nếu một consumer await asyncio.Queue.get nhưng producer đã dừng vì lỗi, bạn sẽ thiết kế tín hiệu kết thúc hoặc hủy để không treo task như thế nào?
Khi xử lý item từ asyncio.Queue, bạn sẽ bảo đảm task_done trong mọi đường thực thi và kiểm chứng Queue.join không chờ mãi sau exception như thế nào?
Với asyncio.Queue có maxsize, bạn sẽ quy định khi producer nên chờ, timeout hay bỏ công việc và đo độ trễ enqueue dưới tải cao như thế nào?
Nếu nhiều consumer nhận cùng một asyncio.Queue, bạn sẽ giải thích tại sao mỗi item chỉ đi tới một consumer và cách thực hiện broadcast nếu cần như thế nào?
Khi một pipeline asyncio có ba bước với queue riêng, bạn sẽ theo dõi backlog từng bước và tránh dồn dữ liệu không giới hạn vào bước chậm như thế nào?
Nếu một coroutine phải gọi thư viện blocking không có API async, bạn sẽ chọn asyncio.to_thread hoặc run_in_executor theo trường hợp và kiểm chứng không khóa loop ra sao?
Với task CPU nặng trong chương trình asyncio, bạn sẽ đánh giá đưa việc tính toán sang process pool cùng chi phí serialize và timeout như thế nào?
Khi code chạy trong thread khác cần gửi công việc về event loop, bạn sẽ phân biệt call_soon_threadsafe và run_coroutine_threadsafe theo nhu cầu như thế nào?
Nếu một coroutine tạo event loop mới ở thread phụ nhưng dữ liệu Future lại thuộc loop chính, bạn sẽ điều tra lỗi cross-loop và thiết kế ownership ra sao?
Khi một async generator mở kết nối để stream dữ liệu, bạn sẽ tổ chức aclose và vòng đời tài nguyên nếu consumer break khỏi async for sớm như thế nào?
Với async context manager giữ connection pool, bạn sẽ kiểm chứng __aexit__ được chờ đúng cách khi body ném exception hoặc bị cancel như thế nào?
Nếu một AsyncIterator đọc dữ liệu từ stream nhưng caller ngừng tiêu thụ, bạn sẽ xác định cách hủy nguồn, bỏ buffer còn chờ và tránh rò rỉ socket như thế nào?
Khi dùng asyncio.StreamReader đọc khung dữ liệu có phần header độ dài, bạn sẽ thiết kế giới hạn byte và phân biệt EOF với payload bị cắt như thế nào?
Nếu một server asyncio viết dữ liệu vào StreamWriter mà bỏ qua drain, bạn sẽ đánh giá backpressure của transport và nguy cơ giữ buffer lớn trong bộ nhớ như thế nào?
Với hàng nghìn websocket connection, bạn sẽ đặt giới hạn queue cho từng client và quy tắc drop hoặc disconnect client chậm để tránh ảnh hưởng client khác như thế nào?
Khi một asyncio task nhận lệnh shutdown trong lúc đang phát message cho nhiều client, bạn sẽ quyết định drain, timeout và đóng connection theo thứ tự như thế nào?
Nếu một callback đồng bộ được event loop gọi và chạy quá lâu, bạn sẽ dùng slow callback logging và profiler để phân biệt blocking CPU với chờ I/O như thế nào?
Khi kiểm thử coroutine có nhiều lần await, bạn sẽ dùng primitive đồng bộ thay sleep ngẫu nhiên để tái hiện một thứ tự interleaving dễ gây lỗi như thế nào?
Với ứng dụng có nhiều async tasks bị treo, bạn sẽ thu task stack và trạng thái await để xác định chúng đang chờ lock, queue hay network như thế nào?
Nếu một thư viện async sử dụng ContextVar để mang request ID, bạn sẽ kiểm tra ngữ cảnh được sao chép vào Task mới và các task nền dài hạn như thế nào?
Khi cần gọi một coroutine từ API đồng bộ đang ở thread khác, bạn sẽ thiết kế ranh giới cho việc khởi tạo và kết thúc loop để không tạo event loop tràn lan như thế nào?
Nếu sử dụng nested timeout giữa client, service và database, bạn sẽ truyền deadline còn lại qua các lớp để tổng thời gian không vượt SLA như thế nào?
Khi một TaskGroup chạy nhiều tác vụ có side effect và một tác vụ thất bại, bạn sẽ xác định trách nhiệm rollback hoặc bù trừ thay vì coi hủy task là hoàn tác như thế nào?
Khi một hệ thống nhận job nhanh hơn số worker có thể xử lý, bạn sẽ xác định kích thước hàng đợi, chính sách backpressure và cách phản hồi lúc quá tải như thế nào?
Với API đồng thời giới hạn số request gửi tới upstream, bạn sẽ phân biệt concurrency limit với rate limit và đo hiệu quả của từng cơ chế ra sao?
Nếu một scheduler dùng hàng đợi ưu tiên nhưng job quan trọng liên tục xuất hiện, bạn sẽ phát hiện starvation của job ưu tiên thấp và thiết kế công bằng như thế nào?
Khi một tác vụ chạy dưới deadline tổng, bạn sẽ phân bổ timeout cho queue, semaphore, network và xử lý kết quả để không vượt hạn mức như thế nào?
Với một ứng dụng dùng cả thread pool và process pool, bạn sẽ định nghĩa ownership của executor và thứ tự shutdown để không bỏ lại tài nguyên như thế nào?
Nếu một dịch vụ nhận SIGTERM khi hàng đợi còn dữ liệu, bạn sẽ xác định thời điểm ngừng nhận job, drain queue và đóng connection theo giới hạn thời gian như thế nào?
Khi một worker cần hoàn tất bước ghi transaction ngay cả sau khi nhận tín hiệu hủy, bạn sẽ giới hạn vùng cleanup được bảo vệ và vẫn bảo đảm kết thúc ra sao?
Với background task có thể đang xử lý job khi tiến trình bị kill, bạn sẽ thiết kế trạng thái durable, retry và idempotency để tránh làm trùng side effect như thế nào?
Nếu một coroutine, thread và process cùng ghi log cho một request, bạn sẽ truyền correlation ID và bảo đảm không trộn ngữ cảnh giữa các job như thế nào?
Khi dùng contextvars trong asyncio và chuyển sang asyncio.to_thread, bạn sẽ kiểm tra ngữ cảnh được truyền như thế nào và giới hạn việc chia sẻ dữ liệu mutable ra sao?
Nếu một worker thread dùng threading.local nhưng công việc được thực thi trong asyncio.to_thread ở nhiều lần gọi khác nhau, bạn sẽ đánh giá tính ổn định của ngữ cảnh ra sao?
Khi hàng trăm tác vụ async cùng chờ một tài nguyên từ pool, bạn sẽ dùng metric nào để phân biệt thiếu connection, pool quá nhỏ và upstream chậm như thế nào?
Với một pipeline ba giai đoạn đọc, xử lý CPU và ghi file, bạn sẽ chọn queue và số worker mỗi giai đoạn dựa trên đặc điểm I/O, CPU và áp lực bộ nhớ như thế nào?
Nếu tăng số process gấp đôi nhưng throughput không cải thiện, bạn sẽ xác định nghẽn ở disk I/O, truyền dữ liệu, bộ nhớ hay giới hạn CPU như thế nào?
Khi một task xử lý batch rất lớn khiến worker khác đói công việc, bạn sẽ chọn kích thước batch và chiến lược chia nhỏ để cân bằng overhead với fairness ra sao?
Với công việc song song cần duy trì thứ tự output như input, bạn sẽ tổ chức buffer kết quả và xử lý trường hợp task đầu tiên chậm hơn các task sau như thế nào?
Nếu hai tác vụ cùng ghi một file theo những đoạn khác nhau, bạn sẽ chứng minh phạm vi byte không chồng lấn và tránh thao tác seek chung không đồng bộ như thế nào?
Khi một worker phát hiện lỗi không thể phục hồi nhưng các worker khác đã có side effect, bạn sẽ phân biệt fail-fast, hoàn tác và tổng hợp lỗi cuối batch như thế nào?
Với hệ thống job queue cần at-least-once delivery, bạn sẽ giải thích vì sao xử lý trùng có thể xảy ra và thiết kế idempotency theo ID job như thế nào?
Nếu một service đặt timeout khi chờ kết quả process nhưng không có quyền hủy task đang chạy, bạn sẽ đề xuất cơ chế quản lý deadline và trạng thái job như thế nào?
Khi một pipeline có nhiều queue nối nhau, bạn sẽ đo độ trễ theo từng stage và xác định nguyên nhân backlog thay vì chỉ quan sát queue đầu vào như thế nào?
Với task ngắn và dài chạy chung executor, bạn sẽ lựa chọn hàng đợi, ưu tiên hoặc tách executor để bảo vệ p99 latency của task ngắn như thế nào?
Nếu một ứng dụng dùng polling bằng vòng while True với sleep rất ngắn để xem Future hoàn tất, bạn sẽ so sánh event-driven waiting và chi phí wakeup ra sao?
Khi xây benchmark concurrency, bạn sẽ định nghĩa warm-up, số lần chạy, độ biến thiên và các chỉ số wall time, throughput, CPU, memory để so sánh công bằng như thế nào?
Với một thử nghiệm threads so với processes, bạn sẽ tránh ảnh hưởng của cache, khởi tạo worker và chi phí serialization làm lệch kết luận về tốc độ như thế nào?
Nếu code chạy nhanh khi số worker bằng bốn nhưng chậm khi tăng lên ba mươi hai, bạn sẽ dùng profiler và thống kê chờ khóa để phân tích contention như thế nào?
Khi profiling ứng dụng asyncio, bạn sẽ phân biệt CPU thực thi Python, thời gian chờ await và thời gian event loop bị blocking để chọn hướng tối ưu như thế nào?
Với một hệ thống có lượng memory tăng theo số job đang chờ, bạn sẽ tìm điểm giữ reference trong Queue, Task và Future để phân biệt backlog hợp lệ với leak như thế nào?
Nếu số lượng thread ổn định nhưng latency tăng do nhiều thread đang chờ I/O, bạn sẽ lấy thread dump và metric nào để xác định điểm nghẽn như thế nào?
Khi một deadlock xảy ra giữa hai thread, bạn sẽ thu stack trace và dữ liệu lock ownership để xây đồ thị chờ và tìm thứ tự khóa gây chu trình như thế nào?
Với chương trình asyncio bị treo nhưng CPU vẫn thấp, bạn sẽ kiểm tra danh sách task đang đợi và xây lại quan hệ phụ thuộc giữa lock, queue, Future như thế nào?
Nếu một race condition chỉ xuất hiện thỉnh thoảng ở CI, bạn sẽ viết phép kiểm thử với Barrier hoặc Event để điều khiển lịch chạy thay vì ngủ ngẫu nhiên như thế nào?
Khi test một coroutine có timeout, bạn sẽ dùng đồng hồ giả hoặc cơ chế kiểm soát thời gian để kiểm tra các ranh giới deadline mà không làm test chậm như thế nào?
Với worker được phép ném exception ở từng bước, bạn sẽ tiêm lỗi vào Queue, lock, I/O và cleanup để chứng minh không còn task hay tài nguyên bị treo như thế nào?
Nếu process pool bị crash khi nhận dữ liệu lớn, bạn sẽ xây một phép kiểm thử có giới hạn RAM và log nguyên nhân để phân biệt OOM với lỗi serialization như thế nào?
Khi một thư viện khác yêu cầu gọi từ thread chính, bạn sẽ thiết kế giao diện đồng bộ hoặc queue để bảo đảm thread affinity và kiểm thử trên môi trường GUI như thế nào?
Với ứng dụng đa nền tảng, bạn sẽ kiểm thử sự khác biệt về start method và signal handling của process để bảo đảm shutdown không phụ thuộc một hệ điều hành như thế nào?
Nếu một hệ thống triển khai phiên bản Python mới với thay đổi về GIL hoặc semantics của executor, bạn sẽ chọn bộ regression test để kiểm tra data race và throughput như thế nào?
Khi một thread hoặc coroutine giữ connection trong lúc đợi hàng đợi nội bộ, bạn sẽ điều chỉnh thứ tự lấy tài nguyên để tránh deadlock do queue đầy như thế nào?
Với một async service gửi yêu cầu tới nhiều upstream, bạn sẽ áp dụng timeout, circuit breaker và semaphore ở đâu để không biến sự cố một upstream thành nghẽn toàn hệ thống như thế nào?
Nếu một thư viện cung cấp API async nhưng bên trong dùng lời gọi blocking, bạn sẽ thiết kế bài test latency của event loop và đánh giá việc đưa phần blocking sang executor như thế nào?
Khi hai lớp cùng có chính sách retry và timeout riêng, bạn sẽ phân tích tổng số lần thử có thể nhân lên và cách truyền deadline chung để hạn chế tải như thế nào?
Với việc phát hành kết quả theo dòng từ nhiều worker, bạn sẽ thiết kế giao thức kết thúc, lỗi một phần và cơ chế hủy consumer để không rò rỉ producer như thế nào?
Nếu một tác vụ cần chạy chính xác một lần theo nghiệp vụ nhưng queue có thể phát lại, bạn sẽ phân biệt bảo đảm của bộ lập lịch với bảo đảm từ giao dịch và idempotency như thế nào?
Khi viết tài liệu cho một API concurrent Python dùng chung, bạn sẽ làm rõ thread safety, process safety, quyền hủy, giới hạn tải và cách kiểm chứng các bảo đảm đó như thế nào?
