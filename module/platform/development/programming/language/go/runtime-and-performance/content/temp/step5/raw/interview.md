Bạn giải thích mô hình G, M, P của Go scheduler như thế nào và mỗi thành phần ảnh hưởng ra sao đến số goroutine có thể chạy đồng thời?
Khi hàng nghìn goroutine cùng sẵn sàng chạy nhưng GOMAXPROCS được đặt thấp, bạn phân tích hàng đợi thực thi và độ trễ lập lịch như thế nào?
Bạn sẽ giải thích sự khác nhau giữa concurrency và parallelism trong Go bằng tình huống nhiều request có phần tính toán CPU và chờ I/O ra sao?
Khi một goroutine chạy vòng lặp tính toán kéo dài mà hầu như không gọi hàm, runtime Go hiện đại tạo cơ hội preemption và bảo đảm tính công bằng ra sao?
Bạn mô tả sự phối hợp giữa local run queue, global run queue và cơ chế work stealing khi phân phối goroutine giữa các P như thế nào?
Khi CPU tổng thể còn dư nhưng một nhóm goroutine xử lý lâu vẫn bị chậm, bạn sẽ xem xét những chỉ dấu nào về scheduler, lock contention và workload imbalance?
Một goroutine gọi thao tác blocking syscall trong thời gian dài sẽ tác động thế nào đến M, P và khả năng chạy các goroutine khác trong cùng tiến trình?
Khi chương trình dùng cgo để gọi thư viện native có thao tác chặn lâu, bạn sẽ phân tích overhead, số OS thread và hành vi scheduler ra sao?
Bạn sẽ phân biệt tác động của runtime netpoller với việc dùng một OS thread cho mỗi kết nối khi thiết kế máy chủ Go có hàng chục nghìn socket như thế nào?
Khi một server có rất nhiều goroutine đang chờ đọc kết nối mạng nhưng mức sử dụng CPU thấp, bạn đánh giá việc này là bình thường hay bất thường dựa trên dữ liệu gì?
Bạn giải thích mối quan hệ giữa GOMAXPROCS, số CPU được cấp trong container và mức song song thực tế của một ứng dụng Go như thế nào?
Khi đổi GOMAXPROCS từ một giá trị nhỏ lên rất lớn làm throughput giảm, bạn sẽ lập giả thuyết và đo những yếu tố tranh chấp nào trước?
Một tác vụ yêu cầu chạy trên một OS thread cố định dùng runtime.LockOSThread thì bạn sẽ đánh giá các hệ quả về tài nguyên và khả năng lập lịch như thế nào?
Bạn phân tích nguyên nhân và cách đo độ trễ từ lúc một goroutine trở nên runnable đến lúc thực sự được chạy bằng công cụ runtime trace ra sao?
Khi một pipeline tạo goroutine cho từng sự kiện nhưng số sự kiện đến nhanh hơn tốc độ xử lý, bạn sẽ nhận diện và giải quyết goroutine backlog như thế nào?
Bạn sẽ thiết kế worker pool cho tác vụ CPU-bound và tác vụ I/O-bound khác nhau ra sao để không nhầm số goroutine với khả năng xử lý thực tế?
Trong một service dùng channel để giao việc, bạn xác định dấu hiệu goroutine bị block ở send, receive hoặc select bằng những kỹ thuật quan sát nào?
Khi một goroutine bị treo vì đợi channel không còn người gửi, bạn sẽ truy ra quan hệ sở hữu channel và đường đóng kênh như thế nào?
Bạn giải thích vai trò của context cancellation trong vòng đời goroutine phục vụ request và cách kiểm tra goroutine có thoát sau khi client ngắt kết nối ra sao?
Một consumer xử lý chậm khiến producer gửi vào buffered channel ngày càng chờ lâu thì bạn sẽ thiết kế backpressure và đo hiệu quả của nó như thế nào?
Bạn phân biệt lỗi deadlock, starvation và livelock trong hệ thống goroutine bằng những biểu hiện và cách thử nghiệm cụ thể nào?
Khi một select có nhiều case luôn sẵn sàng nhưng một luồng công việc ít được phục vụ, bạn sẽ đánh giá giả định về fairness của select ra sao?
Bạn giải thích sự khác nhau giữa Mutex và RWMutex dưới tải đọc nhiều nhưng có các lượt ghi thường xuyên, và sẽ benchmark lựa chọn nào như thế nào?
Khi profile cho thấy mutex contention cao nhưng CPU vẫn chưa bão hòa, bạn sẽ truy xác định critical section nào gây nghẽn và lập kế hoạch rút ngắn ra sao?
Bạn mô tả mối liên hệ giữa race condition ở dữ liệu ứng dụng và cơ chế lập lịch, đồng thời giải thích vì sao chỉ thay đổi GOMAXPROCS không phải cách sửa lỗi như thế nào?
Khi dùng atomic để cập nhật bộ đếm có tần suất rất cao, bạn sẽ đánh giá ảnh hưởng của cache-line contention và chi phí đồng bộ giữa các core ra sao?
Bạn sẽ phân biệt goroutine leak với số lượng goroutine tăng hợp lệ theo lượng kết nối và cách đặt ngưỡng giám sát tương ứng như thế nào?
Khi một ứng dụng liên tục tạo goroutine ngắn hạn thay vì tái sử dụng worker, bạn sẽ đo chi phí tạo, hủy, stack và scheduler để quyết định có nên đổi kiến trúc ra sao?
Bạn sẽ sử dụng goroutine dump và stack trace như thế nào để xác định nhóm goroutine bị mắc kẹt ở cùng một điểm chờ tài nguyên?
Khi một hàng đợi công việc được xử lý đúng throughput trung bình nhưng tail latency xấu, bạn sẽ phân tích quan hệ giữa thời gian chờ hàng đợi và scheduler ra sao?
Bạn giải thích ý nghĩa của event goroutine runnable, running, blocked và syscall trong trace, và dùng chuỗi trạng thái này để tìm bottleneck thế nào?
Một thư viện bên thứ ba khởi tạo background goroutine khi import hoặc gọi API thì bạn sẽ kiểm tra vòng đời, shutdown và tác động đến hiệu năng của nó như thế nào?
Khi server có nhiều goroutine đợi timer hoặc ticker, bạn xác định có rò rỉ timer, polling quá mức hay chỉ là chờ hợp lệ bằng cách nào?
Bạn sẽ tổ chức thử tải để phân biệt bottleneck nằm ở code Go, kernel networking, database hay giới hạn container CPU khi độ trễ tăng theo lượng người dùng như thế nào?
Khi triển khai thay đổi bộ lập lịch hoặc tăng số worker trong ứng dụng, bạn sẽ chọn những metric và phép thử nào để chứng minh cải thiện thay vì chỉ nhìn CPU trung bình?
Bạn giải thích cách compiler Go quyết định một giá trị được cấp phát trên stack hay escape lên heap, và sẽ xác minh quyết định đó bằng công cụ nào?
Khi thay một hàm trả struct bằng trả con trỏ tới struct, bạn sẽ đánh giá escape analysis và chi phí cấp phát của hai cách thiết kế ra sao?
Một hàm sử dụng interface{} để nhận dữ liệu tổng quát rồi gây nhiều allocation hơn dự tính thì bạn sẽ xác định nguyên nhân boxing hoặc escape như thế nào?
Bạn phân tích điều kiện một closure capture biến ngoài có thể làm biến đó escape lên heap và ảnh hưởng của vòng đời closure ra sao?
Khi một chương trình tạo hàng triệu object nhỏ trong mỗi giây, bạn sẽ tách chi phí allocation, khởi tạo dữ liệu và thu gom rác bằng metric nào?
Bạn mô tả sự phát triển của goroutine stack và vì sao stack của goroutine thường có đặc tính khác stack cố định của OS thread như thế nào?
Khi goroutine có call stack sâu do đệ quy, bạn sẽ đánh giá chi phí mở rộng stack, sao chép dữ liệu và giới hạn bộ nhớ ra sao?
Một hàm tạo nhiều buffer tạm thời với make([]byte, n) trong vòng lặp xử lý request thì bạn sẽ tìm cơ hội tái sử dụng dựa trên heap profile như thế nào?
Bạn giải thích phân biệt độ dài và capacity của slice, cùng cơ chế tăng backing array khi append vượt capacity, qua một ví dụ hệ thống log ra sao?
Khi một slice con chỉ giữ vài byte của một buffer rất lớn, bạn sẽ xác định vì sao backing array vẫn được giữ sống và cách đo lượng bộ nhớ retention như thế nào?
Bạn phân tích vì sao append lên hai slice dùng chung backing array có thể khiến dữ liệu thay đổi ngoài ý muốn khi thao tác đồng thời hoặc xen kẽ ra sao?
Một API nhận []byte rồi lưu lại để xử lý bất đồng bộ thì bạn sẽ quy định ownership và thời điểm được phép tái sử dụng buffer của caller như thế nào?
Khi chuyển đổi liên tục giữa string và []byte trong quá trình parse thông điệp, bạn sẽ đo số lần copy và allocation trước khi chọn cách tối ưu ra sao?
Bạn mô tả sự khác biệt giữa shallow copy của struct chứa slice/map với việc sao chép dữ liệu thực, và rủi ro chia sẻ bộ nhớ tiềm ẩn như thế nào?
Một map tăng nhanh và đã xóa hầu hết entry nhưng mức bộ nhớ không giảm như mong đợi thì bạn sẽ kiểm tra cấu trúc lưu trữ và chính sách tái tạo map ra sao?
Bạn sẽ chọn cách preallocate slice hoặc map dựa trên ước lượng kích thước nào để tránh allocation dư nhưng không gây lãng phí RAM quá lớn?
Khi sử dụng sync.Pool để tái dùng object tạm thời, bạn sẽ giải thích vì sao không thể dựa vào pool làm cache bền vững qua các vòng GC như thế nào?
Một worker trả buffer chứa dữ liệu nhạy cảm về sync.Pool rồi worker khác lấy ra thì bạn sẽ đánh giá chính sách reset, quyền truy cập và dữ liệu tồn lưu ra sao?
Khi một object trong pool giữ tham chiếu tới buffer lớn hơn nhu cầu hiện tại, bạn sẽ phân tích hệ quả lên heap in-use và chiến lược giới hạn capacity như thế nào?
Bạn giải thích sự khác nhau giữa allocation rate cao và heap live size cao, đồng thời cho biết hai loại tải này tác động tới GC khác nhau ra sao?
Khi workload parse JSON gây nhiều allocation, bạn sẽ dùng kết quả benchmark và alloc profile để nhận ra những kiểu dữ liệu trung gian nào có thể loại bỏ?
Một encoder dùng fmt.Sprintf trong hot path tạo lượng rác lớn thì bạn sẽ so sánh với strconv hoặc buffer tái sử dụng dựa trên chỉ số nào?
Bạn sẽ thiết kế benchmark để phân biệt chi phí của bytes.Buffer, strings.Builder và nối chuỗi liên tục trên các kích thước dữ liệu đầu vào khác nhau như thế nào?
Một dự án muốn thay []struct bằng []*struct để tránh copy object lớn thì bạn sẽ đánh giá locality, số allocation và áp lực GC của từng cách ra sao?
Khi profile cho thấy map[string]interface{} chứa nhiều object trung gian, bạn sẽ đánh giá lợi ích và giới hạn của việc chuyển sang struct có kiểu xác định như thế nào?
Bạn giải thích cơ chế bộ cấp phát Go quản lý đối tượng nhỏ và đối tượng lớn, và điều đó giúp diễn giải những mẫu allocation trên heap profile ra sao?
Khi một struct có field xếp thứ tự không hợp lý gây padding đáng kể, bạn sẽ kiểm tra layout, alignment và hiệu quả tiết kiệm RAM bằng cách nào?
Bạn phân biệt object còn reachable do cache có chủ ý với memory leak về mặt vòng đời trong chương trình dùng GC bằng những phép đo nào?
Khi tạo closure giữ con trỏ tới request object rồi lưu vào hàng đợi lâu dài, bạn sẽ phân tích retention graph và thời điểm giải phóng request như thế nào?
Bạn sẽ xem xét chi phí lưu pointer trong một graph object lớn đối với công việc đánh dấu của GC và cách thay đổi mô hình dữ liệu để giảm pointer density ra sao?
Một dịch vụ dùng cgo để cấp phát bộ nhớ phía C, nhưng heap profile Go không phản ánh RSS tăng thì bạn sẽ điều tra bộ nhớ ngoài Go heap như thế nào?
Bạn giải thích vì sao giảm số allocation trên mỗi operation chưa chắc làm độ trễ giảm, và bạn sẽ yêu cầu bằng chứng benchmark nào để xác nhận lợi ích?
Khi muốn dùng unsafe hoặc chuyển đổi zero-copy trong một hot path, bạn sẽ cân bằng giữa throughput, tính đúng đắn của lifetime và rủi ro tương thích ra sao?
Bạn sẽ kiểm tra sự khác nhau giữa bytes allocated tổng cộng và bytes còn sống trong runtime/metrics như thế nào để tránh đánh giá sai tình trạng rò rỉ?
Một lần đổi cấu trúc dữ liệu giúp giảm heap size nhưng tăng CPU do cache miss thì bạn sẽ đo tác động tổng thể lên throughput, latency và GC như thế nào?
Bạn mô tả các giai đoạn chính của garbage collector đồng thời trong Go và giải thích khi nào runtime cần những đoạn stop-the-world như thế nào?
Khi một dịch vụ có heap live lớn dù allocation rate không cao, bạn sẽ đánh giá chi phí quét và đánh dấu của GC trên CPU và latency ra sao?
Bạn sẽ giải thích mục đích của write barrier trong collector chạy đồng thời và vì sao nó quan trọng khi ứng dụng vẫn tiếp tục sửa object graph như thế nào?
Một chương trình tăng GOGC để giảm tần suất thu gom rác rồi RSS tăng mạnh thì bạn sẽ phân tích sự đánh đổi giữa CPU, heap growth và memory limit ra sao?
Khi giảm GOGC để tiết kiệm bộ nhớ làm throughput giảm, bạn sẽ xác định tỷ trọng thời gian CPU dành cho GC và hiệu ứng lên P99 latency như thế nào?
Bạn phân biệt tác động của GOGC với GOMEMLIMIT trong runtime Go và sẽ lựa chọn cấu hình nào khi container có giới hạn RAM cứng ra sao?
Khi GOMEMLIMIT được đặt thấp hơn mức heap sống tối thiểu cần thiết, bạn sẽ giải thích nguy cơ GC thrashing và các giới hạn của điều chỉnh runtime như thế nào?
Một service chạy trong Kubernetes có giới hạn memory nhưng profiler thấy Go heap nhỏ hơn nhiều so với RSS thì bạn sẽ điều tra các thành phần bộ nhớ nào ngoài heap?
Bạn giải thích tại sao chỉ nhìn số lần GC tăng không đủ để kết luận hiệu năng xấu và cần kết hợp allocation rate, pause time và CPU utilization ra sao?
Khi dashboard cho thấy GC pause rất ngắn nhưng request latency vẫn tăng theo hoạt động GC, bạn sẽ xem xét GC assist và tranh chấp CPU như thế nào?
Bạn mô tả goroutine bị buộc làm thêm công việc đánh dấu trong GC assist và cách nhận ra tác động này trong runtime trace ra sao?
Một workload có nhiều pointer-heavy structs làm tốc độ quét GC tăng, bạn sẽ đánh giá điều chỉnh dữ liệu hoặc chia nhỏ vòng đời object dựa trên tín hiệu nào?
Bạn giải thích ý nghĩa của heap goal và live heap khi quan sát GC pacing, và từ đó đánh giá vì sao heap target thay đổi theo tải như thế nào?
Khi tỷ lệ object sống qua nhiều vòng GC tăng nhanh, bạn sẽ phân tích nguyên nhân retention và phương pháp xác định đối tượng giữ chúng như thế nào?
Bạn sẽ thiết kế phép thử thay đổi GOGC sao cho kết luận về CPU và peak memory không bị nhiễu bởi tập dữ liệu, tải mạng hoặc warm-up ra sao?
Một hệ thống dùng sync.Pool để giảm allocation nhưng sau mỗi lần GC số object tái sử dụng thay đổi, bạn sẽ giải thích hành vi này với người thiết kế pool như thế nào?
Khi dùng finalizer để giải phóng resource bên ngoài heap, bạn sẽ phân tích vì sao thời điểm gọi không xác định và không thể thay thế cơ chế Close tường minh ra sao?
Bạn so sánh finalizer và cơ chế cleanup tường minh trong quản lý kết nối mạng, file descriptor hoặc bộ nhớ C để tránh rò rỉ tài nguyên như thế nào?
Một ứng dụng giữ map cache tăng không giới hạn dù GC chạy đều, bạn sẽ chứng minh các entry vẫn reachable và đề xuất metric retention nào để theo dõi ra sao?
Bạn sẽ phân tích vì sao object không còn được sử dụng về mặt nghiệp vụ vẫn được GC coi là sống khi còn tham chiếu từ singleton hoặc goroutine background như thế nào?
Khi một slice nhỏ giữ backing array hàng trăm MB làm live heap không giảm, bạn sẽ dùng heap profile và heap object graph để tìm con đường giữ tham chiếu ra sao?
Một chương trình có heap in-use giảm sau GC nhưng RSS trả về OS chậm, bạn sẽ giải thích heap idle, released memory và cách allocator trả trang nhớ như thế nào?
Bạn phân biệt memory fragmentation với memory leak trong chương trình Go dựa trên số liệu heap live, heap idle, heap released và RSS ra sao?
Khi runtime scavenger hoạt động mạnh trên một node bị áp lực bộ nhớ, bạn sẽ đánh giá sự thay đổi RSS và overhead CPU cùng tác động tới độ trễ như thế nào?
Bạn sẽ kiểm tra một lần tăng đột biến allocation là do workload burst hợp lệ hay hồi quy hiệu năng sau release bằng cách so profile trước và sau như thế nào?
Một worker xử lý batch rất lớn rồi giữ lại vài reference tới từng batch, bạn sẽ chứng minh chi phí live heap bị kéo dài sang nhiều vòng GC ra sao?
Khi lưu nhiều closure trong timer hoặc callback registry, bạn sẽ điều tra object được capture và ảnh hưởng của nó tới thời gian sống của cả graph dữ liệu như thế nào?
Bạn giải thích quan hệ giữa pointer density, stack scanning và thời gian GC, và khi nào tối ưu layout object đem lại lợi ích đáng kể ra sao?
Một chương trình tạo các object rất ngắn hạn rồi dùng pointer đến chúng ở nhiều tầng, bạn sẽ đánh giá chi phí allocation và tracing so với truyền giá trị như thế nào?
Bạn sẽ dùng runtime.ReadMemStats hoặc runtime/metrics thế nào để ghi nhận GC behavior, đồng thời tránh nhầm lẫn metric cumulative với metric tức thời ra sao?
Khi hệ thống bị OOM kill dù pause time GC ổn định, bạn sẽ đặt giả thuyết về peak transient allocation, non-Go memory và giới hạn container ra sao?
Bạn giải thích mức độ cần thiết của việc để GC chạy tự nhiên khi benchmark, thay vì gọi runtime.GC ở từng vòng thử rồi suy diễn kết quả ra production như thế nào?
Một dịch vụ có biến động CPU lớn sau khi đổi phiên bản Go, bạn sẽ tách ảnh hưởng thay đổi runtime GC khỏi thay đổi lưu lượng và cấu trúc dữ liệu bằng cách nào?
Bạn sẽ xác định dấu hiệu một hệ thống đang bị giới hạn bởi memory bandwidth hoặc cache locality chứ không phải thời gian pause GC như thế nào?
Khi phải quyết định tối ưu allocation trong code hay điều chỉnh GOGC và GOMEMLIMIT, bạn sẽ xây dựng tiêu chí so sánh dài hạn về latency, CPU và peak memory ra sao?
Bạn sẽ xây dựng quy trình thu CPU profile bằng pprof trên một Go service đang có tải thực tế mà vẫn kiểm soát tác động quan sát lên hệ thống như thế nào?
Khi CPU profile chỉ ra một hàm chiếm tỷ lệ sample lớn, bạn sẽ phân biệt thời gian exclusive và cumulative trước khi kết luận bottleneck ra sao?
Bạn giải thích sự khác nhau giữa dạng xem top, top -cum, list và flame graph trong pprof, và sẽ chọn cách xem theo mục đích phân tích thế nào?
Một profile CPU cho thấy nhiều thời gian trong runtime functions, bạn sẽ truy ngược call stack về logic ứng dụng và kiểm tra giả thuyết gây tải bằng cách nào?
Khi một service có CPU usage thấp nhưng P99 latency tăng mạnh, vì sao CPU profile có thể không đủ và bạn sẽ bổ sung loại profile nào?
Bạn sẽ phân biệt heap profile theo inuse_space, inuse_objects, alloc_space và alloc_objects khi tìm nguyên nhân dùng nhiều RAM với tạo rác ngắn hạn ra sao?
Một heap profile chỉ ra đường tạo object nhiều nhất nhưng bộ nhớ sống vẫn ổn định, bạn sẽ giải thích khả năng đây là allocation churn chứ không phải leak như thế nào?
Bạn mô tả cách Go heap profiling dùng sampling và những giới hạn khi diễn giải chênh lệch nhỏ giữa hai bản tối ưu ra sao?
Khi muốn so sánh heap profile trước và sau một tác vụ batch, bạn sẽ kiểm soát thời điểm lấy mẫu, GC và mức tải để tránh kết luận sai như thế nào?
Bạn sẽ dùng pprof diff hoặc so sánh profile giữa hai phiên bản dịch vụ thế nào để xác định hàm nào gây hồi quy allocation?
Một hệ thống có nhiều goroutine bị chặn trên cùng mutex, bạn sẽ bật và thu mutex profile như thế nào để tìm nguồn contention?
Bạn giải thích dữ liệu mutex profile khác block profile ở điểm nào và mỗi loại giúp trả lời câu hỏi chờ đợi gì trong pipeline đồng thời ra sao?
Khi dùng runtime.SetBlockProfileRate để quan sát channel blocking, bạn sẽ đánh giá overhead profiling và tỷ lệ lấy mẫu như thế nào?
Một ứng dụng có hàng chờ dài nhưng mutex profile gần như trống, bạn sẽ xem xét channel, syscall hoặc network wait trong block profile và trace ra sao?
Bạn sẽ dùng goroutine profile để tìm dấu hiệu goroutine leak theo thời gian và phân biệt stack lặp hợp lệ với nhóm bị mắc kẹt như thế nào?
Khi một chương trình có số OS thread tăng bất thường, bạn sẽ liên hệ threadcreate profile, cgo calls và blocking syscall để điều tra thế nào?
Một ứng dụng cung cấp net/http/pprof trên cổng production mà không có kiểm soát truy cập, bạn sẽ đánh giá nguy cơ dữ liệu nhạy cảm và chi phí profiling ra sao?
Bạn sẽ mô tả các bước thu profile trong một môi trường không thể mở cổng debug công khai nhưng vẫn cần điều tra CPU spike an toàn như thế nào?
Khi một phiên profiling đang được bật quá lâu ở production và làm tăng overhead, bạn sẽ thiết kế chính sách giới hạn thời lượng và quyền thu profile ra sao?
Bạn phân biệt runtime trace và pprof trong việc trả lời câu hỏi CPU được tiêu ở đâu so với goroutine chờ và chuyển trạng thái lúc nào như thế nào?
Một trace có các đợt trễ gần nhau ở network unblock và goroutine scheduling, bạn sẽ kiểm tra chuỗi event để xác định độ trễ thực sự nằm ở đâu ra sao?
Bạn sẽ diễn giải vùng màu và lane của goroutine, P và thread trong giao diện trace để tìm khoảng thời gian worker không thể tiến triển như thế nào?
Khi muốn chẩn đoán service chậm trong một khoảng ngắn, bạn sẽ chọn độ dài cửa sổ trace nào để cân bằng chi tiết event với kích thước tệp và overhead ra sao?
Một hệ thống bật trace cho hàng trăm nghìn goroutine và tạo tệp rất lớn, bạn sẽ giới hạn kịch bản tái hiện và vùng thời gian để giữ khả năng phân tích thế nào?
Bạn giải thích việc gắn task, region và log event trong runtime/trace cho một request nhiều giai đoạn giúp truy bottleneck xuyên các goroutine ra sao?
Một request gồm parse, database và serialize có thời gian chờ xen kẽ, bạn sẽ dùng trace region để so sánh bước CPU-bound với chờ I/O như thế nào?
Khi pprof cho thấy chi phí cao ở syscall nhưng runtime trace hiển thị nhiều thời gian network wait, bạn sẽ kết hợp hai nguồn bằng cách nào để tránh nhầm triệu chứng?
Bạn sẽ dùng go tool trace để xác định scheduler latency khi có hàng nghìn goroutine runnable và giải thích kết quả cho nhóm vận hành ra sao?
Một bản benchmark chạy nhanh ở máy developer nhưng chậm ở CI, bạn sẽ lấy CPU/heap profile và trace trên hai môi trường theo phương pháp nào?
Bạn sẽ kiểm tra kết quả profile có bị lệch bởi warm-up, JIT không liên quan, cache nóng hay tần suất sampling như thế nào trong Go compiled binary?
Khi một hàm được compiler inline, bạn sẽ diễn giải call graph của pprof và tránh gán toàn bộ chi phí cho nhầm tầng abstraction ra sao?
Bạn sẽ kết hợp pprof với disassembly hoặc assembly output ở mức cần thiết thế nào để điều tra một hot loop chưa tìm ra nguyên nhân CPU cao?
Một nhóm thấy profile thể hiện GC assist là nơi tốn CPU lớn, bạn sẽ truy ra các allocation sites nào đang đẩy gánh nặng sang request goroutine?
Khi thu thập profile từ nhiều replica có traffic khác nhau, bạn sẽ tổng hợp, phân tầng và so sánh dữ liệu thế nào để tránh coi một pod nóng là đại diện toàn hệ thống?
Bạn sẽ xác nhận việc thay đổi code thực sự giảm chi phí ở hot path bằng cách so baseline pprof, allocation profile và chỉ số latency sau release như thế nào?
Bạn sẽ thiết kế benchmark bằng go test -bench và -benchmem ra sao để đo ns/op, B/op và allocs/op cho một hàm xử lý dữ liệu?
Khi benchmark một hàm quá nhanh và compiler có thể loại bỏ kết quả không dùng, bạn sẽ tổ chức setup và kiểm tra output thế nào để phép đo có ý nghĩa?
Bạn giải thích vì sao benchmark cần tách thời gian chuẩn bị dữ liệu khỏi đoạn code đang được đo và sẽ dùng b.ResetTimer hoặc b.StopTimer trong trường hợp nào?
Một phép tối ưu chỉ cải thiện vài phần trăm trên laptop cá nhân, bạn sẽ dùng nhiều lượt benchmark và benchstat để đánh giá độ tin cậy thống kê như thế nào?
Khi chạy benchmark cạnh tranh CPU với tác vụ nền và máy bị thay đổi tần số xung, bạn sẽ chuẩn hóa môi trường đo và loại nguồn nhiễu bằng cách nào?
Bạn sẽ xây dựng test dữ liệu với kích thước khác nhau để phát hiện điểm chuyển giữa thuật toán tối ưu cho input nhỏ và thuật toán phù hợp input lớn ra sao?
Một hàm đã giảm allocs/op nhưng latency end-to-end không thay đổi, bạn sẽ kiểm tra liệu database, network hay lock contention đang chi phối tổng thời gian như thế nào?
Bạn sẽ phân biệt throughput, average latency, P95 và P99 trong thử tải dịch vụ Go, và vì sao tối ưu một chỉ số có thể làm chỉ số khác xấu đi ra sao?
Một API xử lý rất nhanh dưới tải nhẹ nhưng khi đến gần giới hạn công suất thì queueing latency tăng đột ngột, bạn sẽ mô tả và đo hiện tượng bão hòa này như thế nào?
Khi tăng concurrent clients nhưng throughput gần như không đổi còn lỗi timeout tăng, bạn sẽ xây dựng giả thuyết về hàng đợi, giới hạn tài nguyên và backpressure ra sao?
Một benchmark cho thấy performance tăng nhờ cache nhưng dữ liệu production có phân bố khóa khác, bạn sẽ kiểm tra tác động của hit ratio và cache eviction như thế nào?
Bạn sẽ thiết lập SLO cho service Go dựa trên error rate, request latency và throughput, đồng thời lựa chọn burn-rate alert tránh báo động nhiễu ra sao?
Khi triển khai metric runtime từ runtime/metrics, bạn sẽ chọn những nhóm chỉ số nào cho scheduler, GC, allocation và số goroutine để giám sát thực tế?
Bạn giải thích nguy cơ high-cardinality metrics khi gắn userId hoặc requestId vào nhãn Prometheus, và sẽ thiết kế dimensions an toàn như thế nào?
Một dashboard báo process memory ổn định nhưng container memory tăng, bạn sẽ đối chiếu RSS, heap, page cache, memory mapped files và bộ nhớ cgo như thế nào?
Bạn sẽ xây dựng correlation giữa trace phân tán của một HTTP request và runtime-level pprof/trace để tránh chẩn đoán nhầm bottleneck giữa các dịch vụ ra sao?
Khi service có nhiều replica, bạn sẽ xác định pod nào bị CPU throttling và diễn giải tác động tới độ trễ ứng dụng Go như thế nào?
Một hệ thống thay đổi giới hạn CPU của pod nhưng không đổi load, bạn sẽ đo sự thay đổi scheduler throughput và latency để kiểm chứng giả thuyết nào?
Bạn sẽ đánh giá tác động của container CPU quota với GOMAXPROCS trong một bản Go cụ thể mà không giả định hành vi runtime luôn giống nhau qua các phiên bản như thế nào?
Khi quan sát nhiều connection ở trạng thái chờ khiến file descriptor gần giới hạn, bạn sẽ phân biệt goroutine overhead với giới hạn kernel và connection management ra sao?
Bạn sẽ thiết lập log cấu trúc, request ID và distributed tracing thế nào để hỗ trợ điều tra đường đi của một request có nhiều goroutine cùng xử lý?
Một hệ thống dùng sampling trace phân tán tỷ lệ thấp, bạn sẽ tổ chức lấy mẫu bổ sung cho request chậm để phân tích P99 mà không thu thập quá nhiều dữ liệu như thế nào?
Bạn sẽ phân tích hiệu ứng của quá nhiều synchronous logging trong hot path lên allocation, lock contention và độ trễ bằng một phép thử có đối chứng ra sao?
Khi thay JSON encoder hoặc thuật toán parse làm giảm CPU, bạn sẽ kiểm chứng tính đúng đắn của output và so sánh hiệu năng trong workload đại diện như thế nào?
Bạn sẽ sử dụng pprof và benchmark thế nào để quyết định liệu tối ưu một hàm chỉ chiếm tỷ lệ CPU nhỏ có đáng chi phí bảo trì hay không?
Một nhóm định dùng profile-guided optimization trong Go, bạn sẽ thu profile đại diện từ workload nào và xác minh chất lượng profile trước khi đưa vào build ra sao?
Bạn sẽ đánh giá PGO có lợi cho workload production hay chỉ một benchmark hẹp bằng cách đối chiếu CPU profile, latency và kích thước binary ra sao?
Khi cập nhật phiên bản Go compiler và runtime để cải thiện hiệu năng, bạn sẽ tổ chức benchmark hồi quy theo toolchain và kiến trúc CPU như thế nào?
Một optimization dùng unsafe để giảm copy đạt kết quả tốt trong microbenchmark, bạn sẽ xây dựng test race, fuzz và kiểm tra các ràng buộc lifetime trước khi chấp nhận ra sao?
Bạn sẽ tạo canary release và phân chia traffic thế nào để so sánh bản Go mới với bản cũ mà không bị nhiễu bởi sự khác biệt người dùng và dữ liệu?
Khi canary chỉ chiếm 5% traffic, bạn sẽ thiết kế metric và so sánh tỷ lệ lỗi, P99 latency để phát hiện regression không bị traffic bản cũ che khuất như thế nào?
Bạn sẽ đưa điều kiện rollback nào vào kế hoạch triển khai tối ưu hiệu năng nếu heap, goroutine count hoặc latency vượt ngưỡng trong thời gian đầu?
Khi hiệu năng tăng trên benchmark nhưng giảm sau deploy, bạn sẽ phân biệt thay đổi load mix, cold start, GC tuning và cache warm-up bằng phương pháp nào?
Bạn sẽ xây dựng quy trình chứng minh một thay đổi tối ưu vừa giữ được correctness vừa cải thiện chi phí CPU/RAM và latency trên nhiều kích thước workload ra sao?
Một đội đã tối ưu nhiều lần nhưng khó duy trì kết quả giữa các release, bạn sẽ thiết kế performance regression gate, baseline và báo cáo định kỳ từ CI tới production như thế nào?
