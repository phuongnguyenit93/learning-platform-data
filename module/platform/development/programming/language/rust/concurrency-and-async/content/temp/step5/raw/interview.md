Bạn giải thích cách hệ thống ownership và borrowing của Rust ngăn những dạng data race nào khi nhiều thread cùng truy cập dữ liệu có thể thay đổi?
Khi truyền một String từ thread chính sang thread được tạo bằng std::thread::spawn, bạn sẽ phân tích yêu cầu về lifetime và move closure như thế nào?
Một service tạo hàng nghìn OS thread để xử lý từng kết nối ngắn hạn, bạn sẽ đánh giá chi phí stack, scheduling và lựa chọn mô hình worker pool ra sao?
Bạn mô tả sự khác nhau giữa trait Send và Sync trong Rust, đồng thời giải thích vì sao một kiểu có thể thỏa mãn một trait mà không thỏa mãn trait còn lại như thế nào?
Khi một struct chứa Rc<RefCell<T>> được chuyển vào thread khác và compiler từ chối, bạn sẽ truy tìm nguyên nhân trait bounds và lựa chọn thay thế phù hợp ra sao?
Bạn sẽ lý giải vì sao Arc<T> cho phép chia sẻ ownership giữa các thread nhưng không tự biến nội dung T thành dữ liệu có thể thay đổi đồng thời an toàn như thế nào?
Một chương trình chia sẻ Arc<Mutex<Vec<Event>>> giữa worker và có độ trễ tăng theo số thread, bạn sẽ đo vùng critical section và giảm tranh chấp như thế nào?
Khi hai thread khóa Mutex A và B theo thứ tự ngược nhau, bạn sẽ tái hiện deadlock và xây dựng quy tắc thứ tự lấy khóa để phòng ngừa ra sao?
Bạn phân biệt Mutex và RwLock trong workload đọc nhiều, ghi ít, và sẽ benchmark khả năng starvation của writer theo điều kiện nào?
Một thread panic khi đang giữ std::sync::Mutex và các thread khác nhận PoisonError, bạn sẽ đánh giá trạng thái dữ liệu và chính sách phục hồi an toàn như thế nào?
Bạn giải thích vì sao đặt nhiều Mutex bảo vệ các field liên quan mà không có transaction chung có thể làm lộ trạng thái bất biến nghiệp vụ bị phá vỡ ra sao?
Một hệ thống giữ MutexGuard trong khi gọi dịch vụ ngoài hoặc thực hiện I/O chậm, bạn sẽ tìm ảnh hưởng lên throughput và thiết kế lại ranh giới khóa như thế nào?
Bạn sẽ so sánh cách sử dụng std::sync::mpsc::channel với dữ liệu chia sẻ qua Arc<Mutex<T>> trong trường hợp truyền quyền xử lý một job giữa các worker ra sao?
Một producer gửi tác vụ vào std::sync::mpsc nhưng consumer đã thoát, bạn sẽ dùng lỗi send để phát hiện trạng thái pipeline và xử lý phần việc chưa chuyển giao như thế nào?
Khi một consumer bị chậm khiến hàng đợi channel không giới hạn tăng mãi, bạn sẽ lựa chọn cơ chế giới hạn tải và phép đo backlog phù hợp ra sao?
Một chương trình dùng sync_channel có sức chứa nhỏ và producer bị block trong lúc giữ khóa chung, bạn sẽ truy nguyên vòng phụ thuộc gây deadlock như thế nào?
Bạn mô tả sự khác biệt giữa recv, try_recv và recv_timeout đối với tính phản hồi của một worker khi hệ thống yêu cầu shutdown như thế nào?
Khi clone Sender để nhiều thread cùng gửi vào một channel, bạn sẽ xác định thời điểm Receiver thấy kết thúc luồng dữ liệu và cách đóng tất cả sender ra sao?
Một luồng xử lý dùng recv liên tục nhưng giữ Sender dự phòng trong chính coordinator, bạn sẽ giải thích vì sao vòng nhận không bao giờ kết thúc dù worker thực đã dừng như thế nào?
Bạn sẽ thiết kế cách shutdown có kiểm soát cho các thread đang chờ trên channel và thứ tự join thread để tránh chương trình treo như thế nào?
Một ứng dụng ghi các sự kiện theo đúng thứ tự tạo ở nhiều thread nhưng nhận qua một channel chung, bạn sẽ phân biệt thứ tự trên từng sender với thứ tự toàn cục như thế nào?
Khi một thread đang giữ std::sync::RwLock read guard lâu và writer chờ cập nhật cấu hình, bạn sẽ phân tích độ trễ cập nhật và chiến lược dùng snapshot ra sao?
Bạn so sánh giá trị của AtomicUsize với Mutex<usize> trong bộ đếm có tần suất cập nhật cao, kể cả vấn đề contention giữa các CPU core như thế nào?
Một nhóm dùng Ordering::Relaxed cho cờ báo dữ liệu sẵn sàng và kỳ vọng thread khác nhìn thấy toàn bộ dữ liệu vừa ghi, bạn sẽ giải thích rủi ro thứ tự bộ nhớ ra sao?
Bạn sẽ phân biệt Acquire, Release và SeqCst khi publish một trạng thái bất biến giữa thread ghi và thread đọc trong một giao thức cụ thể như thế nào?
Khi chuyển một cặp field liên quan thành hai atomic riêng biệt, bạn sẽ kiểm tra tính nhất quán của snapshot được đọc qua các thread bằng cách nào?
Một chương trình dùng compare_exchange trong vòng lặp và có nhiều thread tranh chấp, bạn sẽ giải thích trường hợp CAS thất bại cùng chiến lược backoff hợp lý như thế nào?
Bạn sẽ phân biệt nguyên nhân của cache-line false sharing với tranh chấp trên cùng atomic và phương pháp profile để nhận ra từng loại như thế nào?
Một worker chờ std::sync::Condvar rồi thức dậy mà điều kiện nghiệp vụ vẫn chưa đúng, bạn sẽ giải thích quy tắc chờ trong vòng lặp và spurious wakeup ra sao?
Khi một chương trình dùng Barrier để bắt đầu đồng thời nhiều worker nhưng một worker panic trước điểm đồng bộ, bạn sẽ đánh giá rủi ro các thread khác chờ mãi như thế nào?
Bạn sẽ dùng std::thread::scope để cho phép thread mượn dữ liệu local như thế nào và phân biệt nó với yêu cầu 'static của std::thread::spawn ra sao?
Một API đa luồng dùng callback tổng quát với ràng buộc Send + Sync + 'static, bạn sẽ xác định trait nào thực sự cần thiết thay vì thêm mọi bound theo thói quen như thế nào?
Khi một thư viện khai báo unsafe impl Send cho kiểu bọc raw pointer, bạn sẽ xác định những bất biến ownership và đồng bộ nào phải được chứng minh trước khi chấp nhận ra sao?
Bạn sẽ giải thích vì sao RefCell<T> cho phép mutable borrow được kiểm tra lúc chạy nhưng không phải một giải pháp thay Mutex<T> cho truy cập đa luồng như thế nào?
Một đội muốn dùng thread-local storage để cache dữ liệu trên mỗi worker, bạn sẽ phân tích tuổi thọ state và hành vi khi thread pool tái sử dụng thread giữa các request ra sao?
Bạn giải thích vì sao lời gọi một async fn chỉ tạo Future mà chưa thực thi hết phần thân hàm, và thời điểm công việc bắt đầu tiến triển được quyết định như thế nào?
Khi hai Future được tạo nhưng chỉ một Future được await, bạn sẽ phân tích tác vụ nào có cơ hội chạy và những side effect nào chưa thể xảy ra ra sao?
Bạn mô tả ý nghĩa của Poll::Ready và Poll::Pending trong phương thức poll của Future, đồng thời giải thích điều kiện để trả Pending một cách đúng đắn như thế nào?
Một Future tùy biến trả Poll::Pending nhưng không lưu hoặc đăng ký Waker phù hợp, bạn sẽ chẩn đoán nguyên nhân bị treo dù tài nguyên I/O đã sẵn sàng ra sao?
Bạn sẽ giải thích vai trò của Context và Waker trong việc thông báo executor cần poll lại Future mà không phải liên tục busy polling như thế nào?
Khi một Future được poll nhiều lần sau khi đã hoàn tất, bạn sẽ xác định hợp đồng sử dụng Future và rủi ro của implementation tùy biến ra sao?
Một ứng dụng có Future tự viết gọi wake_by_ref liên tục khi chưa có tiến triển thực tế, bạn sẽ đánh giá vòng lặp scheduler và mức tiêu thụ CPU như thế nào?
Bạn phân biệt việc một Future đang Pending với việc OS thread bị block, và sẽ quan sát hành vi này trong runtime bất đồng bộ ra sao?
Khi một tác vụ bất đồng bộ vô tình thực hiện vòng tính toán rất dài không có điểm yield, bạn sẽ giải thích vì sao các task khác trên cùng worker bị trễ như thế nào?
Bạn sẽ giải thích cách async/await được biên dịch thành state machine và vì sao các biến còn sống qua điểm await có thể ảnh hưởng đến kích thước Future ra sao?
Một hàm async giữ một buffer rất lớn qua nhiều điểm await dù chỉ cần sử dụng trong giai đoạn đầu, bạn sẽ phân tích retention và cách thu hẹp lifetime của buffer như thế nào?
Bạn phân biệt giữa Future do async block tạo ra với một task đã được spawn vào executor, nhất là khi nói về ownership và việc chạy độc lập như thế nào?
Khi một hàm trả impl Future + Send nhưng bên trong giữ một giá trị không Send qua await, bạn sẽ truy tìm chính xác nguồn gốc của trait-bound error ra sao?
Bạn giải thích tại sao một MutexGuard thuộc thư viện chuẩn không nên được giữ qua await trên runtime đa luồng và cách thiết kế lại critical section như thế nào?
Một Future chứa tham chiếu tới dữ liệu từ scope ngoài, bạn sẽ xác định lifetime nào cần được bảo toàn khi await trực tiếp so với khi spawn thành task như thế nào?
Bạn mô tả lý do tồn tại của Pin khi một Future có dữ liệu tự tham chiếu và vì sao di chuyển object sau khi poll có thể phá bất biến địa chỉ như thế nào?
Khi compiler cho biết một Future không Unpin và không thể dùng theo cách mong đợi trong một combinator, bạn sẽ phân biệt pinning trên stack với Box::pin ra sao?
Bạn giải thích sự khác nhau giữa Pin<&mut T> và Pin<Box<T>> về ownership, khả năng di chuyển của con trỏ và bất biến vị trí của giá trị được ghim như thế nào?
Một developer cho rằng Pin luôn làm object bất biến hoàn toàn, bạn sẽ dùng ví dụ field có thể sửa để giải thích giới hạn của bảo đảm pinning như thế nào?
Bạn sẽ trình bày điều kiện an toàn khi chiếu Pin<&mut Struct> tới một field và rủi ro khi dùng get_unchecked_mut mà chưa chứng minh invariant ra sao?
Một lớp wrapper cho Future tự triển khai Drop và có thể di chuyển field đang được pin, bạn sẽ phân tích quy tắc cần giữ để không phá invariant của Future bên trong như thế nào?
Khi một thư viện tự tạo self-referential struct rồi trả tham chiếu vào buffer nội bộ, bạn sẽ xác định phần nào cần pin và phần nào vẫn có thể di chuyển an toàn ra sao?
Bạn giải thích vì sao không cần sử dụng Pin trong mọi hàm async ở mức ứng dụng dù các Future state machine vẫn phải được executor poll đúng hợp đồng như thế nào?
Một adapter Future lưu Waker cũ nhưng task được chuyển sang executor khác hoặc dùng Waker mới, bạn sẽ đánh giá cách cập nhật Waker để tránh bỏ lỡ thông báo ra sao?
Bạn mô tả vai trò của AtomicWaker hoặc cơ chế tương đương trong phối hợp thread phát sự kiện với Future đang Pending mà không tạo lost wakeup như thế nào?
Khi một nguồn dữ liệu sẵn sàng giữa bước kiểm tra trạng thái và bước đăng ký Waker, bạn sẽ phân tích race condition khiến Future không được đánh thức như thế nào?
Bạn sẽ phân biệt Stream<Item=T> với Future<Output=T> ở góc độ số lần sinh kết quả, backpressure và trạng thái kết thúc như thế nào?
Một bộ xử lý tự định nghĩa Stream trả Poll::Pending sau khi hết dữ liệu thay vì Poll::Ready(None), bạn sẽ phân tích vì sao consumer chờ vô hạn như thế nào?
Khi một async iterator tạo nhiều item rất nhanh nhưng consumer xử lý chậm, bạn sẽ xác định vị trí cần giới hạn buffer thay vì chỉ tăng concurrency ra sao?
Bạn giải thích sự khác nhau giữa timeout áp lên một Future và hủy một thao tác từ xa đã được server tiếp nhận, nhất là khi có side effect như ghi dữ liệu như thế nào?
Một async block sử dụng dấu hỏi để truyền lỗi ra ngoài nhưng giữ nhiều tài nguyên đang mở, bạn sẽ xem xét thời điểm Drop và cleanup khi Future kết thúc sớm như thế nào?
Bạn sẽ phân tích tại sao gọi std::thread::sleep trong async fn có thể gây tắc worker thread, còn timer của runtime có thể nhường quyền thực thi như thế nào?
Khi một async fn chứa thao tác đồng bộ nặng nhưng không có await trước đó, bạn sẽ phân biệt chuyện tạo Future với thời điểm thao tác nặng thực sự chạy ra sao?
Bạn giải thích vì sao một Future chỉ tự tiến triển khi được poll và cách executor dùng cơ chế wake để lập lịch lại mà không thể tự suy đoán mọi sự kiện bên ngoài như thế nào?
Một chương trình sử dụng join hai Future có phụ thuộc ngầm vào cùng một Mutex, bạn sẽ phân tích khả năng chờ lẫn nhau và cách biểu diễn dependency rõ ràng hơn ra sao?
Bạn giải thích cấu trúc một Tokio runtime đa luồng và sự khác nhau giữa worker thread, task bất đồng bộ và OS thread trong tình huống phục vụ nhiều kết nối như thế nào?
Khi chọn Tokio current_thread runtime thay vì multi_thread runtime cho một dịch vụ nhúng, bạn sẽ đánh giá giới hạn song song và yêu cầu về các task chạy như thế nào?
Một HTTP handler gọi tokio::spawn cho mỗi yêu cầu đến nhưng không giới hạn số task đang chạy, bạn sẽ đánh giá nguy cơ backlog và cách đo tài nguyên của runtime ra sao?
Bạn phân biệt tokio::spawn với tokio::task::spawn_blocking khi xử lý thao tác CPU hoặc thư viện đồng bộ có thể block trong thời gian dài như thế nào?
Khi một nhóm dùng spawn_blocking cho tác vụ CPU-bound rất nhiều mà không áp hạn mức, bạn sẽ kiểm tra giới hạn blocking thread pool và độ trễ các công việc khác ra sao?
Bạn giải thích vì sao một JoinHandle của Tokio có thể bị drop mà task vẫn tiếp tục chạy, và hệ quả khi caller tưởng thao tác đã được hủy như thế nào?
Một service cần biết task con panic hay trả lỗi nghiệp vụ khi await JoinHandle, bạn sẽ phân biệt JoinError với Result bên trong output của task như thế nào?
Khi một background task được spawn nhưng không lưu handle và luôn retry API, bạn sẽ xây dựng cách quan sát vòng đời và shutdown của task đó ra sao?
Bạn sẽ so sánh tokio::join! với việc spawn hai task rồi await chúng khi một trong hai công việc có thể tốn CPU và giữ thread lâu như thế nào?
Một chương trình dùng tokio::select! để chờ phản hồi hoặc tín hiệu dừng, bạn sẽ giải thích nhánh không được chọn bị xử lý ra sao đối với những Future có state nội bộ như thế nào?
Bạn phân tích khi nào việc dùng tokio::select! trên cùng một Future qua nhiều vòng lặp đòi hỏi pin và bảo toàn tiến độ thay vì tạo Future mới ở mỗi lượt như thế nào?
Một consumer dùng select! với một nhánh luôn sẵn sàng và một nhánh hiếm khi sẵn sàng, bạn sẽ kiểm tra fairness và thiết kế ưu tiên nghiệp vụ ra sao?
Bạn phân biệt tokio::time::sleep với std::thread::sleep trong một task, và sẽ đánh giá hậu quả lên scheduler khi dùng nhầm thao tác chặn như thế nào?
Một ứng dụng thực thi tokio::time::timeout quanh lời gọi API có thể gây side effect, bạn sẽ giải thích điểm timeout, việc drop Future và rủi ro request đã được xử lý từ xa ra sao?
Bạn sẽ phân tích sự khác nhau giữa tokio::time::interval và việc lặp tokio::time::sleep trong một job định kỳ, nhất là khi mỗi lần chạy lâu hơn chu kỳ ra sao?
Một task định kỳ dùng MissedTickBehavior không phù hợp sau khi process bị chậm, bạn sẽ đánh giá hiện tượng chạy bù liên tục hoặc bỏ nhịp theo mục tiêu nghiệp vụ như thế nào?
Bạn giải thích vì sao tokio::sync::Mutex hỗ trợ giữ guard qua await nhưng điều đó vẫn có thể tạo điểm nghẽn lớn và không mặc nhiên là lựa chọn tối ưu như thế nào?
Khi nhiều request cùng cập nhật một Arc<tokio::sync::Mutex<State>>, bạn sẽ đo thời gian chờ khóa và xem xét actor hay phân vùng state để giảm contention ra sao?
Một server dùng std::sync::Mutex trong async fn nhưng khóa chỉ bảo vệ phép cập nhật rất ngắn không có await, bạn sẽ xác định khi nào cách dùng này vẫn hợp lý như thế nào?
Bạn sẽ so sánh tokio::sync::mpsc với std::sync::mpsc trong luồng xử lý async và giải thích sự khác biệt giữa chờ bất đồng bộ với block OS thread ra sao?
Một producer dùng tokio::sync::mpsc::channel bounded và send().await thường xuyên chờ, bạn sẽ diễn giải tín hiệu backpressure và nơi cần đo độ sâu hàng đợi như thế nào?
Một chương trình dùng try_send vào channel bounded rồi bỏ qua lỗi Full, bạn sẽ phân tích tác động lên tính toàn vẹn dữ liệu và chính sách xử lý mất sự kiện như thế nào?
Khi receiver của Tokio mpsc bị drop còn producer tiếp tục send, bạn sẽ xử lý lỗi đóng kênh và thu hồi công việc chưa được xác nhận ra sao?
Bạn phân biệt Tokio oneshot, watch và broadcast theo số người nhận, giữ giá trị hiện hành và khả năng bỏ lỡ sự kiện trong ba kịch bản thực tế như thế nào?
Một client subscribe Tokio broadcast sau khi nhiều message đã được gửi, bạn sẽ giải thích dữ liệu lịch sử nào có thể nhận và cách xử lý lỗi lagged ra sao?
Khi dùng watch channel để thông báo cấu hình mới, một receiver chậm bỏ qua nhiều phiên bản trung gian, bạn sẽ đánh giá tính phù hợp với yêu cầu cần xử lý từng sự kiện như thế nào?
Một hệ thống dùng oneshot để trả kết quả request từ worker, nhưng caller hủy trước khi worker gửi; bạn sẽ quyết định xử lý tính toán còn lại và kết quả không người nhận ra sao?
Bạn sẽ giải thích vai trò của tokio::net trong phối hợp reactor và scheduler cho hàng nghìn kết nối mà không cần một thread riêng cho mỗi socket như thế nào?
Một server gọi thao tác đọc socket nhưng không áp dụng giới hạn kích thước gói tin, bạn sẽ thiết kế framing và điều kiện dừng để tránh memory exhaustion như thế nào?
Bạn phân biệt read readiness với việc chắc chắn đã đọc được toàn bộ message trong Tokio TCP, và sẽ xây dựng parser chịu được partial read ra sao?
Khi một task dùng AsyncWriteExt::write thay vì write_all để gửi frame, bạn sẽ phân tích partial write và cách kiểm tra dữ liệu đã được gửi đủ ra sao?
Một hệ thống dùng Tokio để tạo tác vụ CPU-bound xử lý mã hóa dữ liệu lớn, bạn sẽ xác định dấu hiệu thiếu cooperative scheduling và quyết định khi nào phải tách sang pool khác như thế nào?
Bạn sẽ so sánh LocalSet cùng spawn_local với tokio::spawn trong trường hợp Future chứa Rc và không Send, đồng thời giải thích ranh giới thread mà runtime áp dụng như thế nào?
Một ứng dụng cài nhiều Tokio runtime độc lập trong các module và lồng block_on không phù hợp, bạn sẽ tìm lỗi khởi tạo runtime và thiết kế lại quyền sở hữu runtime ra sao?
Bạn sẽ lựa chọn cấu hình số worker và blocking threads của Tokio bằng kết quả tải, CPU quota và loại tác vụ thay vì chỉ tăng thread count theo trực giác như thế nào?
Một server dùng tokio::select! giữa thao tác ghi database và tín hiệu shutdown, bạn sẽ đánh giá tính cancellation-safe của từng nhánh để tránh ghi dở dang như thế nào?
Khi một task bị hủy ngay sau khi nhận một message từ channel nhưng trước khi ghi checkpoint, bạn sẽ thiết kế cơ chế xác nhận và xử lý lại để không mất công việc ra sao?
Bạn giải thích vì sao Drop Future khi hủy không đồng nghĩa với rollback side effect bên ngoài, đặc biệt với request thanh toán đã được máy chủ nhận như thế nào?
Một hệ thống gọi JoinHandle::abort cho background task nhưng sau đó giả định tác vụ đã dừng ngay lập tức, bạn sẽ mô tả điểm hủy và cách chờ xác nhận kết thúc ra sao?
Bạn sẽ phân biệt tác động của abort lên một async task có await với một tác vụ đồng bộ đang chạy trong spawn_blocking và xác định giới hạn kiểm soát hủy như thế nào?
Khi application shutdown có nhiều worker xử lý nửa chừng, bạn sẽ xây dựng quy trình ngừng nhận job mới, drain hàng đợi và chờ tác vụ đang chạy ra sao?
Một consumer đang await một nguồn stream không bao giờ gửi thêm dữ liệu và nhận yêu cầu shutdown, bạn sẽ bố trí tín hiệu cancellation để task thức dậy kịp thời như thế nào?
Bạn giải thích sự khác biệt giữa cancellation thông qua drop Future, cờ trạng thái dùng chung và token có thể phát tín hiệu đến nhiều task như thế nào?
Một nhóm dùng CancellationToken của hệ sinh thái Tokio để hủy tác vụ con, bạn sẽ thiết kế phân cấp token để hủy một request mà không làm dừng toàn bộ server ra sao?
Khi một task sở hữu lock guard và bị hủy tại điểm await, bạn sẽ kiểm tra trình tự Drop, invariant dữ liệu và các thao tác cleanup bắt buộc như thế nào?
Một dịch vụ gửi bản ghi theo batch qua mạng và bị hủy sau khi gửi một phần bytes, bạn sẽ phân biệt bảo đảm giao thức, retry và tính idempotent ở bên nhận như thế nào?
Bạn sẽ xác định những bước nào cần cancellation-safe trước khi đặt chúng trong tokio::select! và những bước nào cần tách thành task có trạng thái bền vững ra sao?
Một tiến trình dùng timeout cho toàn bộ pipeline gồm ba API, bạn sẽ phân bổ deadline còn lại qua các bước và tránh reset timeout riêng gây vượt SLA như thế nào?
Khi client ngắt kết nối HTTP, bạn sẽ xác định vòng đời của Future xử lý request và những background side effect nào vẫn cần chạy có chủ đích như thế nào?
Một service dùng semaphore giới hạn số request tới database, bạn sẽ đặt điểm acquire permit trước hay sau khi tạo Future và giải thích ảnh hưởng tới queueing như thế nào?
Bạn so sánh Semaphore::acquire và try_acquire trong tình huống API phải trả phản hồi quá tải nhanh thay vì chờ không giới hạn như thế nào?
Một batch processor dùng semaphore nhưng giữ permit khi chờ một dịch vụ độc lập, bạn sẽ đánh giá việc các task khác thiếu permit và tái thiết kế vùng giới hạn ra sao?
Khi số job gửi đến lớn hơn khả năng xử lý liên tục, bạn sẽ kết hợp bounded channel, semaphore và từ chối sớm để bảo đảm backpressure như thế nào?
Một hệ thống sử dụng unbounded channel vì send không cần await, bạn sẽ phân tích kịch bản bộ nhớ tăng không kiểm soát khi consumer chậm ra sao?
Bạn sẽ xây dựng chính sách xử lý queue đầy như chờ, trả lỗi, ghi bền vững hay loại bỏ sự kiện theo tính quan trọng nghiệp vụ như thế nào?
Khi timeout chờ semaphore thường xuyên xảy ra nhưng CPU còn rảnh, bạn sẽ đo xem bottleneck nằm ở database connections hay giới hạn concurrency cấu hình ra sao?
Một dịch vụ triển khai retry với exponential backoff và jitter cho các thao tác bất đồng bộ, bạn sẽ ngăn nhiều task cùng retry đồng thời làm bão hòa server ra sao?
Bạn phân biệt timeout dùng để kiểm soát thời gian phản hồi với circuit breaker và rate limiter dùng bảo vệ hệ thống khỏi lỗi dây chuyền như thế nào?
Một worker tự retry lỗi nhất thời nhưng giữ nguyên permit trong suốt thời gian backoff, bạn sẽ đánh giá nguy cơ giảm throughput và cách quản lý quyền truy cập tài nguyên ra sao?
Bạn sẽ dùng Tokio task::JoinSet để theo dõi nhiều task con và thu lỗi của từng task, đồng thời tránh để task chưa thu hồi tiếp tục sống ngoài scope như thế nào?
Một hàm spawn ba task con rồi trả lỗi ngay khi task thứ nhất thất bại, bạn sẽ xác định trách nhiệm hủy hoặc chờ hai task còn lại để tránh tác vụ mồ côi ra sao?
Bạn giải thích ưu và nhược điểm của thiết kế structured concurrency đối với lifetime task, truyền lỗi và shutdown so với fire-and-forget tasks như thế nào?
Một service sử dụng select! để chạy một nhánh thắng rồi bỏ các nhánh khác, bạn sẽ phân tích hậu quả khi nhánh thua đang giữ một bước xử lý có tiến độ không thể khôi phục ra sao?
Khi producer đặt dữ liệu vào bounded channel rồi cancel trước khi nhận acknowledgment, bạn sẽ xây dựng quy tắc xác định ai còn sở hữu trách nhiệm xử lý dữ liệu ra sao?
Một hàng đợi xử lý sự kiện cần bảo đảm ít nhất một lần, bạn sẽ phối hợp message ID, deduplication và ack để tránh nhân đôi side effect sau task cancellation như thế nào?
Một ứng dụng dùng notify signal để đánh thức worker nhưng coi mỗi notify như một message cần được đếm, bạn sẽ phân tích khác biệt giữa signal và queue dữ liệu bền vững như thế nào?
Khi một timeout bị reset liên tục bởi lượng dữ liệu nhỏ đến rải rác, bạn sẽ phân biệt idle timeout với absolute deadline để tránh một tác vụ kéo dài vô hạn ra sao?
Bạn sẽ thiết kế cơ chế graceful shutdown có giới hạn thời gian, đồng thời ghi nhận danh sách job chưa hoàn tất để lần khởi động sau tiếp tục như thế nào?
Một API dùng mutex bảo vệ state nhưng khi nhiệm vụ bị hủy có thể mới cập nhật một nửa các field, bạn sẽ thiết kế thao tác nguyên tử ở mức nghiệp vụ ra sao?
Bạn sẽ kiểm tra một quy trình hủy theo nhiều điểm await bằng cách tiêm cancellation tại các mốc khác nhau và xác minh tài nguyên, dữ liệu còn nhất quán như thế nào?
Bạn sẽ viết test có thể tái hiện race condition trong một hệ thống Rust đa luồng mà không phụ thuộc vào sleep ngẫu nhiên và thứ tự chạy may rủi như thế nào?
Khi một test bất đồng bộ có timer và thường thất bại trên CI chậm, bạn sẽ sử dụng thời gian mô phỏng hoặc cơ chế điều khiển đồng hồ để giảm độ bất định ra sao?
Bạn sẽ phân biệt kiểm thử logic với mô phỏng nhiều lịch xen kẽ của các phép atomic và khóa, đồng thời xác định khi nào công cụ như loom hữu ích như thế nào?
Một thư viện triển khai lock-free queue bằng atomic pointer và unsafe, bạn sẽ xác minh thứ tự bộ nhớ, lifetime node và an toàn thu hồi vùng nhớ ra sao?
Bạn mô tả cách dùng stress test và sanitizer hoặc công cụ kiểm tra tương thích của Rust để bổ sung bằng chứng an toàn cho code đồng thời có unsafe như thế nào?
Khi hai task async trả kết quả đúng trong unit test nhưng deadlock dưới tải production, bạn sẽ thu stack dump và thông tin chờ lock để xác định chu trình phụ thuộc ra sao?
Bạn sẽ tổ chức tracing spans xuyên qua nhiều Tokio task để gắn hoạt động con với cùng request ID mà không lộ dữ liệu nhạy cảm trong log như thế nào?
Một ứng dụng chỉ log thời gian xử lý từng hàm nhưng không đo thời gian task chờ được scheduler poll lại, bạn sẽ bổ sung loại telemetry nào để phân biệt hai khoảng trễ như thế nào?
Bạn sẽ dùng tokio-console hoặc instrumentation tương đương để chẩn đoán task bị busy, task chờ tài nguyên và thời gian wake-to-poll trong môi trường thử tải ra sao?
Khi runtime có nhiều task đang Pending nhưng CPU thấp, bạn sẽ phân biệt trạng thái chờ hợp lệ với task leak và quyết định metric cảnh báo như thế nào?
Một service có throughput giảm sau khi tăng số task xử lý đồng thời, bạn sẽ đo lock contention, số connection và thời gian queue trước khi kết luận nguyên nhân ra sao?
Bạn sẽ xây benchmark so sánh std::thread, Tokio task và thread pool cho hai workload CPU-bound và I/O-bound mà không nhầm overhead scheduling với công việc thực ra sao?
Một nhóm tối ưu hóa bằng cách thay Mutex bằng atomic phức tạp, bạn sẽ đặt tiêu chí kiểm chứng correctness và lợi ích hiệu năng ở mức tải thực tế như thế nào?
Bạn sẽ xác định khi nào mô hình actor nhận command qua channel phù hợp hơn shared mutable state trong một server có nhiều loại thao tác đọc và ghi ra sao?
Một actor xử lý message tuần tự nhưng handler của nó await một I/O rất chậm, bạn sẽ phân tích head-of-line blocking và cách tách xử lý phụ ra sao?
Một service chạy hàng nghìn actor và mỗi actor giữ một task cùng queue riêng, bạn sẽ đánh giá chi phí idle task, buffer và khả năng lập lịch ở quy mô lớn ra sao?
Bạn sẽ đánh giá khi nào nên sử dụng Rayon cho công việc tính toán song song thay vì Tokio spawn và cách phối hợp hai loại executor mà không tạo oversubscription ra sao?
Một tác vụ giải mã dữ liệu rất nặng chạy trong Tokio worker trong khi nhiều socket đang chờ phản hồi, bạn sẽ thu dữ liệu nào để chứng minh tình trạng starvation do CPU như thế nào?
Khi hệ thống kết hợp async I/O và hàm FFI có thể block, bạn sẽ đặt ranh giới giữa Tokio worker, blocking pool và thread chuyên biệt theo tiêu chí nào ra sao?
Bạn sẽ thiết kế API async có thể nhận borrowed data thay vì buộc clone mọi buffer như thế nào, đồng thời làm rõ giới hạn khi task phải được spawn với lifetime 'static?
Một thư viện công khai hàm async trả về Future không Send vì một kiểu nội bộ, bạn sẽ phân tích nhu cầu hỗ trợ runtime đa luồng so với môi trường local executor ra sao?
Khi chuyển một async trait API từ cách trả boxed Future sang ngôn ngữ hỗ trợ async fn trong trait, bạn sẽ cân nhắc object safety và yêu cầu Send theo phiên bản Rust như thế nào?
Bạn sẽ phân tích tác động của backpressure end-to-end từ client HTTP qua queue, worker và database, thay vì chỉ giới hạn mỗi endpoint độc lập như thế nào?
Một hệ thống giảm capacity của channel để tiết kiệm RAM nhưng P99 latency tăng, bạn sẽ so sánh thời gian chờ producer, độ sâu backlog và mức mất sự kiện ra sao?
Khi một tác vụ giữ Arc tới state lớn dù đã hết nhu cầu xử lý, bạn sẽ truy retained ownership và phân biệt task leak với cache có thời hạn như thế nào?
Bạn sẽ giải thích ảnh hưởng của số lượng Arc clone lớn trong hot path đối với atomic reference counting và khi nào cần thay đổi mô hình truyền ownership ra sao?
Một pipeline truyền các buffer lớn giữa các task bằng clone dữ liệu thay vì di chuyển quyền sở hữu, bạn sẽ đo allocation, copy và lifetime để chọn thiết kế phù hợp như thế nào?
Khi một queue ưu tiên trộn yêu cầu nhanh và yêu cầu chậm, bạn sẽ đánh giá starvation, fairness và admission control để bảo đảm latency cho từng loại như thế nào?
Bạn sẽ xác định các vị trí nên đưa retry vào pipeline bất đồng bộ, tránh nhân số lần thử ở nhiều tầng và gây retry storm khi dịch vụ phụ chập chờn như thế nào?
Một hệ thống yêu cầu dừng trong 10 giây nhưng có worker đang gọi blocking FFI không thể hủy, bạn sẽ thiết kế cô lập và xử lý shutdown deadline theo chính sách nào như thế nào?
Bạn sẽ tổ chức kiểm thử việc drop receiver, đóng mọi sender và ngắt runtime giữa chừng để chứng minh không mất dữ liệu hoặc không treo task vô hạn như thế nào?
Khi một bản Tokio mới thay đổi hành vi lập lịch hoặc runtime metrics, bạn sẽ xây dựng benchmark hồi quy và xác minh tính tương thích thay vì suy đoán dựa trên phiên bản cũ ra sao?
Bạn sẽ kết hợp tracing, profile CPU, allocation và metric queue length để tìm nguyên nhân của tail latency trong một ứng dụng Rust async được triển khai nhiều replica như thế nào?
Một ứng dụng thử tải với 10.000 connection nhưng chỉ vài client thực gửi dữ liệu, bạn sẽ đánh giá yêu cầu tài nguyên của connection idle khác task xử lý đang chạy như thế nào?
Bạn sẽ trình bày kế hoạch kiểm chứng một thay đổi kiến trúc từ thread-per-request sang Tokio với tiêu chí về correctness, cancellation, throughput, memory và khả năng vận hành như thế nào?
