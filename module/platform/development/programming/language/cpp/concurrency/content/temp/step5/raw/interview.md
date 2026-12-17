Bạn phân biệt concurrency với parallelism trong C++ bằng những ví dụ nào, và khi nào việc chạy nhiều luồng không làm giảm tổng thời gian xử lý?
Khi chia một tác vụ CPU-bound thành nhiều phần chạy song song, bạn xác định mức độ hạt công việc đủ lớn để bù chi phí tạo và đồng bộ luồng như thế nào?
Bạn dùng std::thread::hardware_concurrency như một gợi ý thiết kế thread pool ra sao, và vì sao không nên xem kết quả là giới hạn cứng?
Bạn giải thích vòng đời của std::thread từ khi tạo đến join hoặc detach, và điều gì xảy ra nếu hủy một đối tượng thread vẫn joinable?
Khi một luồng cần trả kết quả cho luồng tạo, bạn so sánh join với detach về đồng bộ hoàn tất, ownership và thời gian sống dữ liệu như thế nào?
Bạn thiết kế một wrapper quản lý std::thread theo RAII để đảm bảo không bỏ sót join trong các nhánh ném exception ra sao?
Trong C++20, bạn lựa chọn std::jthread thay std::thread khi cần quản lý dừng tác vụ và giải phóng tài nguyên như thế nào?
Bạn giải thích stop_token và stop_source hỗ trợ hủy hợp tác trong std::jthread, và giới hạn của tín hiệu hủy đối với tác vụ đang chặn ra sao?
Khi một worker nhận yêu cầu dừng đúng lúc đang xử lý một giao dịch, bạn xác định điểm kiểm tra stop_token để không bỏ dở trạng thái nghiệp vụ như thế nào?
Bạn xử lý trường hợp lambda của std::thread giữ tham chiếu tới biến cục bộ nhưng luồng chạy lâu hơn phạm vi của biến đó như thế nào?
Khi lambda chạy bất đồng bộ capture this, bạn xác định điều kiện lifetime của đối tượng và giải pháp tránh dangling pointer ra sao?
Bạn tổ chức truyền ownership của một buffer lớn sang worker bằng move semantics để tránh copy và dùng lại buffer đã chuyển như thế nào?
Bạn kiểm soát exception phát sinh bên trong hàm của std::thread để không làm terminate tiến trình mà vẫn báo lỗi cho tác vụ gọi như thế nào?
Bạn đánh giá khi nào dùng thread_local để lưu trạng thái mỗi luồng, và hệ quả về memory footprint cùng việc tái sử dụng luồng trong pool ra sao?
Khi một thuật toán yêu cầu kết quả được xử lý ở một luồng cụ thể, bạn thiết kế cơ chế thread affinity và bàn giao công việc như thế nào?
Bạn xác định khi nào dữ liệu bất biến có thể chia sẻ qua nhiều thread mà không cần lock, và điều kiện để công bố dữ liệu an toàn là gì?
Một container dùng chung có thể realloc khi một thread push_back trong lúc thread khác đọc phần tử; bạn phân tích các nguy cơ invalidation và data race như thế nào?
Bạn phân biệt một hàm thread-safe với một hàm reentrant trong C++, và đưa ra tình huống hàm an toàn đa luồng nhưng không an toàn khi gọi lồng như thế nào?
Bạn thiết kế API của một lớp cache để người gọi biết những thao tác nào được phép chạy đồng thời và những iterator hoặc reference nào có thể mất hiệu lực ra sao?
Khi nhiều worker cần cập nhật bộ đếm và sửa một cấu trúc dữ liệu phức tạp, bạn quyết định phần nào dùng atomic và phần nào cần mutex như thế nào?
Bạn xác định phạm vi critical section cần được bảo vệ bằng std::mutex trong một thao tác đọc-sửa-ghi để không xuất hiện race condition ra sao?
Bạn giải thích lợi ích của std::lock_guard so với lock/unlock thủ công, nhất là khi code có nhiều nhánh return và exception như thế nào?
Khi cần mở khóa trước cuối scope hoặc dùng std::condition_variable, bạn chọn std::unique_lock thay std::lock_guard vì lý do nào?
Bạn sử dụng std::scoped_lock để giữ đồng thời nhiều mutex và giảm rủi ro deadlock do thứ tự khóa khác nhau như thế nào?
Bạn phân tích một trường hợp hai thread khóa mutex A rồi B và B rồi A, từ đó chỉ ra điều kiện hình thành deadlock ra sao?
Bạn thiết kế lock hierarchy nhất quán giữa nhiều module để một thay đổi nhỏ không vô tình tạo chu trình chờ khóa như thế nào?
Khi callback từ bên thứ ba được gọi trong lúc đang giữ mutex, bạn nhận diện rủi ro deadlock, reentrancy và độ trễ không giới hạn như thế nào?
Bạn đánh giá những trường hợp std::recursive_mutex có vẻ giải quyết lỗi khóa lồng nhưng lại che giấu cấu trúc phụ thuộc chưa tốt ra sao?
Với dữ liệu cấu hình được đọc thường xuyên nhưng hiếm khi sửa, bạn cân nhắc std::shared_mutex và std::shared_lock dựa trên đặc điểm tải như thế nào?
Bạn phân tích nguy cơ writer starvation khi nhiều reader liên tục giữ shared lock, và cách đo ảnh hưởng lên độ trễ cập nhật như thế nào?
Bạn quyết định chia một mutex lớn thành nhiều khóa nhỏ dựa trên contention và tính nhất quán cần giữ giữa các trường dữ liệu như thế nào?
Bạn thiết kế một đối tượng có nhiều invariant liên quan để không công bố trạng thái cập nhật một nửa khi từng trường được bảo vệ bằng khóa khác nhau ra sao?
Bạn phân biệt deadlock, livelock và starvation bằng các kịch bản tái hiện của hai hoặc nhiều thread như thế nào?
Khi một thread có ưu tiên cao chờ mutex của thread ưu tiên thấp, bạn phân tích priority inversion và giới hạn của cách tăng số thread ra sao?
Bạn dùng std::try_lock hoặc try_lock_for ở những tình huống nào, và xử lý việc không lấy được lock mà không biến thành vòng lặp bận như thế nào?
Bạn thiết kế nhật ký chẩn đoán lock contention để biết thời gian chờ mutex, thời gian giữ khóa và call site gây nghẽn ra sao?
Bạn giải thích condition variable cần đi kèm trạng thái điều kiện dùng chung, thay vì chỉ dựa vào số lần notify, như thế nào?
Khi dùng std::condition_variable::wait, bạn viết predicate và vòng kiểm tra lại điều kiện để chống spurious wakeup ra sao?
Bạn phân tích tình huống notify xảy ra trước khi consumer thực sự wait, và cách thiết kế trạng thái predicate để không bị lost wakeup như thế nào?
Trong hàng đợi nhiều consumer, bạn quyết định notify_one hay notify_all dựa trên số task sẵn có và chi phí đánh thức thừa như thế nào?
Bạn xác định những cập nhật trạng thái nào cần thực hiện dưới mutex trước khi notify condition variable để bảo đảm không làm mất thông báo ra sao?
Bạn cân nhắc việc mở khóa trước hay sau notify với condition variable dựa trên tính đúng đắn, contention và hành vi scheduler như thế nào?
Bạn thiết kế thao tác pop của blocking queue sao cho thức dậy khi có dữ liệu hoặc hàng đợi đóng, mà không chờ vô hạn khi shutdown ra sao?
Bạn quản lý trạng thái closed của producer-consumer queue khi producer vẫn có thể đang push và consumer có thể đang wait như thế nào?
Trong C++20, bạn dùng condition_variable_any kết hợp stop_token để chờ có thể hủy, và kiểm tra những điều kiện dừng nào?
Bạn so sánh std::counting_semaphore với mutex và condition variable trong bài toán giới hạn số kết nối đồng thời như thế nào?
Bạn giải thích vì sao semaphore không thay thế trực tiếp mutex cho mọi dữ liệu dùng chung, đặc biệt khi yêu cầu ownership của khóa ra sao?
Bạn lựa chọn std::latch để chờ nhiều task hoàn thành một giai đoạn ban đầu trong tình huống nào, và vì sao latch không tái sử dụng được?
Bạn dùng std::barrier cho tính toán gồm nhiều vòng lặp đồng bộ theo pha như thế nào, và xử lý thread bỏ cuộc giữa chừng ra sao?
Bạn tổ chức khởi tạo tài nguyên dùng chung chỉ một lần bằng std::call_once hoặc static local initialization, kể cả khi hàm khởi tạo ném exception, như thế nào?
Khi một tác vụ trả về giá trị hoặc exception sau khi chạy ở luồng khác, bạn phân biệt std::future với việc chia sẻ trực tiếp biến dưới mutex như thế nào?
Bạn lựa chọn std::async với chính sách std::launch::async hoặc std::launch::deferred dựa trên yêu cầu thực thi và thời điểm bắt đầu tác vụ như thế nào?
Bạn giải thích rủi ro khi không quy định launch policy cho std::async, nhất là khi caller giả định công việc luôn chạy trên thread riêng như thế nào?
Bạn phân tích vì sao hủy future trả về từ std::async có thể chặn trong một số trường hợp, và cách điều này ảnh hưởng tới latency ra sao?
Bạn thiết kế truyền kết quả từ std::promise sang std::future sao cho consumer nhận được exception thay vì chờ không có kết quả như thế nào?
Bạn nhận biết tình huống broken_promise khi producer bị hủy trước khi đặt giá trị, và viết đường xử lý lỗi phía future như thế nào?
Khi nhiều observer cần đọc cùng kết quả bất đồng bộ, bạn dùng std::shared_future thay std::future theo tiêu chí nào?
Bạn giải thích vai trò của std::packaged_task khi biến callable thành tác vụ có future và quản lý nơi thực thi riêng như thế nào?
Bạn kiểm tra trạng thái valid của future trước khi gọi get, và phân biệt việc get tiêu thụ trạng thái của future thường ra sao?
Bạn sử dụng wait_for hoặc wait_until để giới hạn thời gian đợi future như thế nào mà không nhầm timeout với việc hủy tác vụ nền?
Bạn xây dựng thread pool giới hạn số worker và hàng đợi công việc thay vì tạo một std::thread mới cho mỗi request như thế nào?
Khi một thread pool có hàng đợi không giới hạn và producer tăng nhanh, bạn chọn cơ chế backpressure hoặc từ chối công việc dựa trên tín hiệu nào?
Bạn thiết kế task queue hỗ trợ priority mà không khiến task ưu tiên thấp bị starvation kéo dài như thế nào?
Bạn phân tích khi nào work stealing có thể giảm idle worker và khi nào lại làm tăng chi phí đồng bộ do chia sẻ hàng đợi như thế nào?
Bạn so sánh chia task tĩnh với dynamic scheduling khi thời gian xử lý của từng phần tử biến động mạnh như thế nào?
Bạn tổ chức phép reduce song song có kết quả ổn định khi phép toán số thực không hoàn toàn kết hợp, và phân biệt yêu cầu đúng số học với tính tái lập ra sao?
Bạn đánh giá chi phí oversubscription khi nhiều thread pool thư viện cùng chạy trong một tiến trình, dù số core vật lý không đổi như thế nào?
Bạn phân tích cách một callback chặn lâu trong worker pool làm nghẽn các task khác và khi nào cần tách I/O blocking khỏi CPU pool ra sao?
Khi đóng thread pool, bạn xác định có nhận thêm task hay không, cách xử lý task đang chạy và các future chưa hoàn thành như thế nào?
Bạn thiết kế đường truyền stop request vào task đang chạy để shutdown không dựa hoàn toàn vào việc chờ vô hạn như thế nào?
Bạn xác định các race có thể xảy ra giữa submit task và shutdown thread pool, rồi thiết lập hợp đồng chấp nhận hoặc từ chối task ra sao?
Bạn phân biệt data race theo C++ memory model với race condition logic trong hai thao tác có atomic nhưng vẫn kiểm tra-rồi-thực hiện không an toàn như thế nào?
Bạn giải thích happens-before relation trong C++ được hình thành từ sequenced-before và synchronizes-with bằng một ví dụ truyền dữ liệu giữa thread như thế nào?
Bạn chỉ ra cách unlock mutex ở một thread và lock thành công ở thread khác tạo quan hệ đồng bộ cho dữ liệu được bảo vệ như thế nào?
Khi dùng atomic flag báo dữ liệu đã sẵn sàng, bạn sắp xếp ghi payload, release store và acquire load để reader nhìn thấy dữ liệu như thế nào?
Bạn phân biệt memory_order_relaxed với acquire-release trong ví dụ đếm thống kê không dùng giá trị counter để công bố object như thế nào?
Bạn giải thích vì sao std::atomic chỉ bảo vệ thao tác trên biến atomic mà không tự động làm cho mọi invariant giữa nhiều biến trở nên nguyên tử như thế nào?
Bạn đánh giá khi nào memory_order_seq_cst phù hợp để ưu tiên tính dễ suy luận, và khi nào có thể chứng minh yêu cầu order yếu hơn như thế nào?
Bạn phân tích việc compiler và CPU reorder thao tác bộ nhớ trong code đa luồng, và những quan hệ nào hạn chế quan sát reorder không hợp lệ ra sao?
Bạn làm rõ sự khác biệt giữa atomic load/store và atomic read-modify-write đối với việc tăng counter dưới tranh chấp như thế nào?
Khi dùng compare_exchange_weak trong vòng lặp, bạn xử lý khả năng thất bại giả và cập nhật expected value như thế nào?
Bạn phân biệt compare_exchange_strong với compare_exchange_weak trong thuật toán CAS có tranh chấp và chi phí lặp ra sao?
Bạn xác định memory order thành công và thất bại của compare_exchange trong việc công bố dữ liệu, kể cả các giới hạn hợp lệ cho failure order như thế nào?
Bạn mô tả cách release sequence có thể ảnh hưởng đến quan hệ đồng bộ khi nhiều thread cập nhật một atomic bằng read-modify-write ra sao?
Bạn giải thích modification order của từng atomic khác gì so với một thứ tự toàn cục giữa các biến atomic dùng memory_order_relaxed như thế nào?
Bạn xác định khi nào một atomic fence thực sự tạo được quan hệ đồng bộ, và vì sao đặt fence tùy ý không thay cho giao thức công bố rõ ràng?
Bạn so sánh atomic wait/notify trong C++20 với condition variable cho một biến trạng thái có ít giá trị chuyển đổi như thế nào?
Bạn đánh giá rủi ro ABA trong một cấu trúc lock-free dùng CAS trên con trỏ, ngay cả khi phép CAS thành công theo giá trị địa chỉ như thế nào?
Bạn phân biệt lock-free với wait-free theo bảo đảm tiến triển của các thread, và vì sao không nên suy ra độ trễ cá thể chỉ từ tên gọi như thế nào?
Bạn kiểm tra std::atomic<T>::is_lock_free và hiểu những giới hạn về tính di động giữa compiler, ABI và phần cứng như thế nào?
Bạn giải thích vì sao một spinlock dựa trên atomic_flag có thể tốn CPU khi lock giữ lâu hoặc thread chủ bị scheduler tạm dừng như thế nào?
Bạn thiết kế chính sách backoff trong vòng lặp CAS để giảm contention nhưng không khiến một thread chờ vô hạn vì thiếu fairness như thế nào?
Bạn đánh giá vì sao không thể free một node ngay sau khi xóa nó khỏi lock-free list nếu reader khác có thể vẫn giữ con trỏ cũ như thế nào?
Bạn phân tích cách hazard pointers hoặc epoch-based reclamation bảo vệ lifetime của node bị remove trong cấu trúc lock-free ra sao?
Bạn mô tả sự khác biệt giữa thread-safe reference counting và bảo vệ lifetime của object khi một thread lấy con trỏ từ cấu trúc chia sẻ như thế nào?
Bạn phân tích một chu kỳ std::shared_ptr khiến object không được giải phóng, và cách biểu diễn quan hệ không sở hữu bằng std::weak_ptr như thế nào?
Trong C++20, bạn cân nhắc std::atomic<std::shared_ptr<T>> cho việc thay thế snapshot dùng chung, và giới hạn hiệu năng của lựa chọn này ra sao?
Bạn sử dụng std::atomic_ref trên object sẵn có cần chú ý điều kiện alignment, lifetime và truy cập trộn với thao tác không atomic như thế nào?
Bạn giải thích vì sao volatile không phải công cụ thay thế mutex hoặc atomic để chống data race giữa các thread trong C++ như thế nào?
Bạn đánh giá nguy cơ false sharing khi hai biến atomic độc lập được cập nhật bởi hai core nhưng nằm trên cùng một cache line ra sao?
Bạn thiết kế cách bố trí dữ liệu và padding có kiểm chứng để giảm cache-line contention, và đo bằng chỉ số hiệu năng nào?
Bạn quyết định khi nào cần sharding counter theo thread hoặc core rồi gộp kết quả thay cho một atomic counter toàn cục như thế nào?
Bạn so sánh read-heavy snapshot bất biến, shared_mutex và copy-on-write theo độ trễ đọc, chi phí cập nhật và memory footprint ra sao?
Bạn phân tích ảnh hưởng NUMA tới truy cập bộ nhớ của thread trên nhiều socket, và khi nào cần cân nhắc locality thay vì chỉ tăng số worker?
Bạn dựa trên Amdahl's law để ước lượng lợi ích tối đa của việc tăng số thread nếu còn phần tuần tự hoặc một khóa nóng như thế nào?
Bạn đo throughput và tail latency của hàng đợi đa luồng ở mức tải tăng dần để phát hiện bão hòa và convoy effect như thế nào?
Bạn phân biệt mức sử dụng CPU cao vì công việc hữu ích với mức sử dụng cao do spin waiting hoặc tranh chấp cache như thế nào?
Bạn xây dựng test dùng ThreadSanitizer để phát hiện data race và diễn giải vì sao báo cáo sanitizer không thay thế kiểm tra race condition nghiệp vụ như thế nào?
Bạn thiết kế stress test với nhiều seed, thứ tự task và số worker khác nhau để tăng cơ hội tái hiện deadlock hoặc lost wakeup như thế nào?
Bạn dùng latch hoặc barrier trong bài test để đưa nhiều thread tới điểm cạnh tranh đồng thời mà không dựa vào Thread.sleep tùy ý như thế nào?
Bạn tổ chức test deterministically cho blocking queue khi producer close đúng lúc consumer wait hoặc đang pop, để kiểm tra không treo như thế nào?
Bạn ghi nhận stack trace của từng thread khi ứng dụng bị deadlock và tái dựng đồ thị thread đang chờ mutex nào như thế nào?
Bạn phân biệt race do thiếu synchronization với bug lifetime khi ThreadSanitizer hoặc AddressSanitizer báo lỗi trên cùng một dữ liệu chia sẻ ra sao?
Bạn tổ chức log gắn task ID hoặc correlation ID để truy vết giữa thread pool worker mà không làm biến log thành điểm nghẽn đồng bộ như thế nào?
Bạn lựa chọn mức độ lock tracing và sampling trong production để phát hiện deadlock hiếm gặp nhưng không làm thay đổi đáng kể thời điểm cạnh tranh như thế nào?
Bạn xây dựng tiêu chí code review cho thư viện C++ đa luồng, bao gồm ownership, invariant, lock order, cancellation và memory order như thế nào?
Bạn kiểm tra việc bắt exception và hủy task trong thread pool để future nhận lỗi nhưng worker tiếp tục xử lý task hợp lệ tiếp theo như thế nào?
Bạn thiết kế giao thức bàn giao buffer từ producer sang consumer bằng move hoặc immutable ownership để tránh consumer truy cập dữ liệu sau khi producer tái sử dụng như thế nào?
Bạn xác định trường hợp cần phối hợp std::stop_callback với cơ chế I/O đang chặn để yêu cầu hủy có hiệu quả mà không gọi callback dưới lock nguy hiểm như thế nào?
Khi một class chứa mutex và thread làm thành viên, bạn thiết kế thứ tự khai báo, destructor và shutdown để không hủy dữ liệu trước khi worker ngừng dùng như thế nào?
Bạn kiểm tra một API trả reference tới dữ liệu bên trong map sau khi thả lock, và thiết kế quyền sử dụng dữ liệu sao cho không bị invalidation như thế nào?
Bạn phân tích tình huống nhiều thread cùng ghi std::cout hoặc logger, và lựa chọn khóa, buffer theo thread hoặc hàng đợi log theo mục tiêu nào?
Bạn đề xuất cách đo lường trước và sau tối ưu một hot mutex để phân biệt tăng throughput thực với chỉ dịch chuyển contention sang tài nguyên khác như thế nào?
