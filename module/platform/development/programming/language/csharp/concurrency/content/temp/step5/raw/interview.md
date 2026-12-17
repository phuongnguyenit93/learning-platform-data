Một dịch vụ C# có nhiều tác vụ chờ I/O mạng, anh/chị sẽ phân biệt Task, Thread và hoạt động bất đồng bộ của hệ điều hành như thế nào khi quyết định mô hình xử lý?
Khi một phương thức được đánh dấu async nhưng chưa gặp điểm await chưa hoàn tất, anh/chị sẽ giải thích phần mã nào thực thi đồng bộ và thời điểm quyền điều khiển quay lại caller như thế nào?
Một API trả Task từ thao tác đọc tệp bất đồng bộ, anh/chị sẽ giải thích vì sao await không đồng nghĩa với tạo luồng mới và cách nhận biết hoạt động I/O không chặn luồng ra sao?
Khi một tác vụ tính toán CPU nặng làm giao diện desktop đứng trong vài giây, anh/chị sẽ đánh giá khi nào Task.Run hợp lý và khi nào cần tách công việc thành dịch vụ riêng như thế nào?
Một web endpoint dùng Task.Run để bọc lời gọi HTTP đồng bộ của thư viện cũ, anh/chị sẽ phân tích tác động tới ThreadPool và khả năng mở rộng dưới tải cao như thế nào?
Một thư viện cung cấp cả API đồng bộ và bất đồng bộ cho cùng một tác vụ, anh/chị sẽ thiết kế hợp đồng sao cho không dùng kết quả của Task để chặn luồng một cách vô tình như thế nào?
Một phương thức trả về Task nhưng implementation đôi khi hoàn tất ngay trong bộ nhớ đệm, anh/chị sẽ xác định hành vi exception và trạng thái hoàn tất mà caller cần xét như thế nào?
Trong một callback sự kiện của giao diện buộc trả void, anh/chị sẽ phân biệt async void với async Task và tổ chức xử lý exception trong callback ra sao?
Một event handler async bắt đầu lưu dữ liệu nhưng bị gọi lặp vì nút vẫn bật, anh/chị sẽ quản lý trạng thái xử lý và vòng đời sự kiện để tránh gửi nhiều lần như thế nào?
Khi một thư viện dùng Task.Factory.StartNew với delegate async và caller chỉ chờ Task bên ngoài, anh/chị sẽ phân tích nguy cơ tác vụ bên trong chưa hoàn tất và cách nhận biết kết quả lồng nhau như thế nào?
Một API tạo TaskCompletionSource để nhận kết quả callback từ thiết bị, anh/chị sẽ xác định thời điểm hoàn tất, fault và cancel nhằm giữ hợp đồng Task nhất quán như thế nào?
Khi continuation của TaskCompletionSource chạy đồng bộ trên luồng hoàn tất và gây deadlock không ổn định, anh/chị sẽ đánh giá tùy chọn RunContinuationsAsynchronously cùng cơ chế khóa đang giữ như thế nào?
Một tác vụ cần nhường quyền xử lý cho message loop mà không chờ thời gian thật, anh/chị sẽ so sánh ý nghĩa Task.Yield với Task.Delay và hệ quả trên lịch thực thi ra sao?
Khi ba request độc lập được chờ bằng Task.WhenAll và một request lỗi trong khi hai request còn lại thành công, anh/chị sẽ thiết kế cách thu kết quả và báo cáo các lỗi như thế nào?
Một chức năng gọi Task.WhenAny để nhận phản hồi nhanh nhất từ nhiều nguồn, anh/chị sẽ quản lý các tác vụ chưa thắng cuộc và tài nguyên của chúng để tránh công việc tiếp tục ngoài ý muốn như thế nào?
Một tác vụ dài được chờ với timeout qua WaitAsync, nhưng thao tác bên trong vẫn có thể đang chạy, anh/chị sẽ phân biệt hết hạn chờ của caller với việc hủy tác vụ gốc như thế nào?
Khi một chuỗi tác vụ có bước trả Task.Delay và bước truy vấn cơ sở dữ liệu, anh/chị sẽ xác định vị trí truyền CancellationToken để toàn bộ luồng có thể dừng ra sao?
Một phương thức async dùng throw trước điểm await và một phương thức khác fault sau await, anh/chị sẽ tổ chức kiểm thử để hiểu thời điểm exception quan sát được ở caller như thế nào?
Khi một connection và một stream cần được đóng bất đồng bộ sau khi gửi dữ liệu, anh/chị sẽ sử dụng IAsyncDisposable và await using theo ranh giới sở hữu tài nguyên như thế nào?
Một ứng dụng dùng ValueTask để giảm cấp phát cho đường đi thường hoàn tất đồng bộ, anh/chị sẽ giải thích giới hạn việc await nhiều lần hoặc chuyển ValueTask cho nhiều consumer như thế nào?
Khi cân nhắc thay tất cả Task<T> thành ValueTask<T> để tối ưu, anh/chị sẽ đánh giá chi phí phức tạp, tỷ lệ hoàn tất đồng bộ và bằng chứng benchmark cần có ra sao?
Một hàm trả dữ liệu cache đã sẵn sàng trong khi khi cache miss phải gọi API, anh/chị sẽ quyết định cách biểu diễn Task hoàn tất và lỗi trong cả hai nhánh như thế nào?
Khi code thư viện được gọi từ ứng dụng desktop có SynchronizationContext, anh/chị sẽ giải thích tác dụng của ConfigureAwait(false) và giới hạn của việc dùng nó để tránh deadlock ra sao?
Một hàm xử lý sự kiện WPF gọi Result trên Task cần tiếp tục chạy ở UI thread khiến cửa sổ treo, anh/chị sẽ phân tích chuỗi chờ và thay đổi ranh giới async toàn luồng như thế nào?
Một dịch vụ ASP.NET Core gặp lỗi do code đồng bộ chặn Task, anh/chị sẽ phân biệt vấn đề thiếu SynchronizationContext kiểu UI với ThreadPool starvation hoặc deadlock do lock như thế nào?
Một tác vụ có thể tiếp tục trên luồng khác sau await nhưng vẫn cần cập nhật control giao diện, anh/chị sẽ xác định ngữ cảnh cập nhật UI và điểm chuyển về dispatcher như thế nào?
Khi lưu correlation ID bằng AsyncLocal qua nhiều phương thức async, anh/chị sẽ giải thích ExecutionContext truyền ngữ cảnh và các trường hợp có thể mất hoặc rò giá trị như thế nào?
Một ứng dụng dùng ThreadLocal để lưu danh tính request nhưng sau await thông tin không nhất quán khi continuation đổi luồng, anh/chị sẽ chọn mô hình gắn ngữ cảnh theo luồng xử lý ra sao?
Một thư viện tự đưa tác vụ vào ThreadPool bằng cơ chế không chảy ExecutionContext, anh/chị sẽ kiểm tra ảnh hưởng tới tracing, danh tính và dữ liệu ngữ cảnh như thế nào?
Một endpoint khởi chạy tác vụ fire-and-forget sử dụng DbContext scoped rồi trả response, tác vụ lỗi sau khi scope request đã bị giải phóng, anh/chị sẽ đánh giá cách quản lý ownership và xử lý tác vụ nền ra sao?
Một bộ xử lý cần giữ tối đa bốn kết nối tới dịch vụ ngoài khi hàng trăm request đến cùng lúc, anh/chị sẽ thiết kế giới hạn đồng thời bằng SemaphoreSlim và bảo đảm release ra sao?
Một phương thức cần await trong vùng bảo vệ trạng thái dùng chung nhưng đang dùng từ khóa lock, anh/chị sẽ phân tích giới hạn của lock với await và cách chọn primitive đồng bộ phù hợp như thế nào?
Khi dùng Monitor.Enter và Monitor.Exit thủ công trong code có thể ném exception, anh/chị sẽ tổ chức vùng critical section để tránh khóa bị giữ mãi như thế nào?
Một chương trình có hai process cần bảo vệ cùng tài nguyên hệ điều hành, anh/chị sẽ so sánh Mutex liên tiến trình với lock cục bộ trong một process theo hiệu lực và chi phí như thế nào?
Một bộ đếm đa luồng dùng phép tăng thông thường và bị mất lượt cập nhật, anh/chị sẽ xác định khi nào Interlocked đủ dùng thay vì một vùng lock lớn như thế nào?
Khi một cờ trạng thái được ghi và đọc giữa các thread, anh/chị sẽ phân biệt Volatile, Interlocked và khóa về tính nhìn thấy bộ nhớ lẫn tính nguyên tử của thao tác như thế nào?
Một producer ghi nhiều trường dữ liệu rồi bật cờ ready, consumer có thể nhìn thấy cờ mà không thấy dữ liệu hợp lệ, anh/chị sẽ phân tích memory ordering và quan hệ happens-before như thế nào?
Một cache dùng đối tượng mutable chia sẻ toàn cục, nhiều consumer thay đổi trường của cùng đối tượng rồi thu kết quả khác nhau, anh/chị sẽ cân nhắc immutable snapshot và cập nhật nguyên tử ra sao?
Một ConcurrentDictionary được nhiều task dùng GetOrAdd cùng khóa, factory tốn chi phí bị gọi nhiều lần dù chỉ một giá trị được lưu, anh/chị sẽ giải thích giới hạn bảo đảm của factory và thiết kế tránh công việc trùng như thế nào?
Một dịch vụ dùng ConcurrentQueue để nhận công việc nhưng cần ngủ cho tới khi có phần tử mới, anh/chị sẽ đánh giá phần còn thiếu của queue về signaling và điều phối consumer như thế nào?
Một phương thức kiểm tra ContainsKey rồi mới cập nhật dictionary chia sẻ, hai thread đồng thời vẫn tạo trùng dữ liệu, anh/chị sẽ xác định tính nguyên tử của chuỗi thao tác và ranh giới khóa như thế nào?
Hai tác vụ cần cùng hai semaphore nhưng lấy theo thứ tự đối nghịch khiến ứng dụng treo khi tải cao, anh/chị sẽ xác định điều kiện circular wait và thiết kế thứ tự lấy tài nguyên như thế nào?
Một SemaphoreSlim được acquire rồi bước xử lý tiếp theo bị hủy hoặc phát lỗi, anh/chị sẽ đặt điểm giải phóng và kiểm tra không giải phóng vượt số lần đã acquire như thế nào?
Một hàng đợi có một số tác vụ chờ SemaphoreSlim quá lâu trong khi yêu cầu mới liên tục đến, anh/chị sẽ đánh giá fairness và nhu cầu ưu tiên tác vụ so với primitive cơ bản như thế nào?
Một bảng dữ liệu được đọc rất nhiều và chỉ đôi khi cập nhật, anh/chị sẽ phân tích đánh đổi của ReaderWriterLockSlim với lock thường khi đo contention và hiệu năng ra sao?
Một callback đồng bộ được gọi dưới lock lại phát sự kiện cho code không kiểm soát, dẫn tới reentrancy hoặc deadlock, anh/chị sẽ xác định điểm phát sự kiện và ranh giới giữ khóa như thế nào?
Một pipeline gồm tải dữ liệu, giải mã và lưu trữ nhận CancellationToken từ request, anh/chị sẽ truyền tín hiệu hủy qua các tầng và tránh nuốt OperationCanceledException ra sao?
Khi một thư viện có tham số CancellationToken tùy chọn nhưng bỏ qua trong lời gọi I/O bên dưới, anh/chị sẽ thiết kế kiểm thử để chứng minh khả năng hủy thực tế như thế nào?
Một ứng dụng cần dừng tất cả tác vụ khi user bấm Hủy hoặc khi hệ thống shutdown, anh/chị sẽ sử dụng CancellationTokenSource liên kết các nguồn hủy và quản lý vòng đời như thế nào?
Một tác vụ tải dữ liệu không được chạy quá ba giây dù caller không yêu cầu hủy, anh/chị sẽ thiết kế deadline và phân biệt CancelAfter với timeout của riêng lời gọi I/O như thế nào?
Khi một tác vụ đã hoàn tất nhưng CancellationToken bị kích hoạt ngay trước khi trả kết quả, anh/chị sẽ xác định chính sách ưu tiên kết quả và điều kiện báo cancellation như thế nào?
Một tác vụ CPU chạy vòng lặp lớn và nhận token nhưng chỉ kiểm tra trước khi bắt đầu, anh/chị sẽ chọn điểm kiểm tra trong vòng lặp để cân bằng độ trễ hủy và chi phí kiểm tra ra sao?
Một phương thức đang dọn tài nguyên trong finally sau khi người dùng hủy, anh/chị sẽ xác định việc nào cần tiếp tục, việc nào được hủy và cách bảo toàn lỗi gốc như thế nào?
Một CancellationTokenSource bị dispose trong khi task con còn đăng ký callback, anh/chị sẽ quản lý quyền sở hữu nguồn hủy và thời điểm giải phóng đăng ký như thế nào?
Khi cần kiểm thử tác vụ hủy theo timeout mà không muốn test phụ thuộc đồng hồ và Thread.Sleep, anh/chị sẽ thiết kế cách điều khiển thời gian và điểm đồng bộ có thể lặp lại ra sao?
Một dịch vụ trả nhiều bản ghi qua IAsyncEnumerable thay vì xây List đầy đủ, anh/chị sẽ phân tích lợi ích streaming và thời điểm mỗi bước truy vấn dữ liệu diễn ra như thế nào?
Khi consumer dùng await foreach trên nguồn dữ liệu có thể lỗi ở bản ghi thứ 500, anh/chị sẽ xác định trạng thái kết quả từng phần và cách báo lỗi sau khi đã trả nhiều phần tử ra sao?
Một async iterator giữ một kết nối database qua nhiều lần yield, anh/chị sẽ đánh giá vòng đời tài nguyên khi consumer dừng sớm và cần giải phóng iterator như thế nào?
Một nguồn IAsyncEnumerable đọc dữ liệu mạng nhưng consumer dùng WithCancellation mà thao tác đọc bên dưới không nhận token, anh/chị sẽ kiểm chứng hợp đồng hủy xuyên qua enumerator như thế nào?
Khi producer phát bản ghi nhanh hơn consumer xử lý, anh/chị sẽ giải thích vì sao streaming không tự bảo đảm bounded memory nếu có hàng đợi tích lũy ở giữa như thế nào?
Một ứng dụng xử lý tệp lớn dùng async iterator để đọc tuần tự, nhưng muốn song song hóa một số giai đoạn mà vẫn giữ thứ tự kết quả, anh/chị sẽ xác định ranh giới buffer và gắn số thứ tự ra sao?
Một pipeline phát dữ liệu theo nhiều đợt và có thể lỗi giữa chừng, anh/chị sẽ xây hợp đồng đảm bảo xử lý lại từng phần và trách nhiệm xác nhận của consumer như thế nào?
Một hệ thống nhận telemetry đột biến theo giờ, anh/chị sẽ chọn Channel có bounded capacity để điều tiết producer và xác định chính sách xử lý khi đầy như thế nào?
Khi dùng bounded Channel với FullMode.Wait, anh/chị sẽ giải thích backpressure tác động tới WriteAsync và khả năng hủy của producer như thế nào?
Một ứng dụng dùng unbounded Channel làm hàng đợi sự kiện không giới hạn, sau vài giờ lỗi ở consumer khiến RAM tăng liên tục, anh/chị sẽ thiết kế giám sát độ sâu hàng đợi và giới hạn lưu lượng ra sao?
Khi bounded Channel đặt chính sách DropOldest hoặc DropWrite cho dữ liệu cảm biến, anh/chị sẽ phân tích ý nghĩa mất dữ liệu và cách chứng minh lựa chọn phù hợp nghiệp vụ như thế nào?
Một Channel có nhiều producer đồng thời và một consumer, anh/chị sẽ mô tả cách cấu hình single-reader hoặc single-writer phản ánh đúng giả định thực tế để tránh lỗi thiết kế ra sao?
Một pipeline có ba consumer đọc cùng một Channel, nhóm kỳ vọng mỗi consumer đều nhận mọi bản tin nhưng thực tế bản tin được phân chia, anh/chị sẽ phân biệt work queue với publish-subscribe như thế nào?
Một producer ngừng hoạt động nhưng không hoàn tất ChannelWriter, consumer dùng ReadAllAsync chờ mãi dù không còn dữ liệu, anh/chị sẽ xác định hợp đồng Complete và lan truyền lỗi như thế nào?
Một consumer xử lý lỗi rồi thoát khỏi vòng đọc Channel trong khi producer tiếp tục ghi, anh/chị sẽ thiết kế dừng pipeline, thông báo lỗi và giải phóng tác vụ đang chờ ra sao?
Một pipeline nhận dữ liệu theo Channel rồi gọi API bên ngoài, anh/chị sẽ xác định số consumer và giới hạn kết nối để không biến backpressure thành hàng đợi bên trong API client như thế nào?
Một hệ thống có các công đoạn đọc, kiểm tra và lưu dữ liệu với tốc độ khác nhau, anh/chị sẽ sử dụng các Channel nối tầng và đo backlog để tìm nút thắt như thế nào?
Khi consumer cần đọc nhiều bản ghi một lần để ghi batch nhưng producer gửi lẻ tẻ, anh/chị sẽ lựa chọn kích cỡ batch và deadline chờ để cân bằng throughput với latency ra sao?
Một dịch vụ có Channel chỉ nằm trong process nhưng yêu cầu không mất tác vụ khi ứng dụng crash, anh/chị sẽ xác định giới hạn độ bền và thời điểm cần queue lưu trữ bền vững như thế nào?
Một yêu cầu HTTP tạo tác vụ ghi vào Channel rồi trả ngay mã thành công, anh/chị sẽ phân biệt xác nhận đã nhận, đã xử lý và đã lưu bền vững trong hợp đồng API như thế nào?
Một tác vụ gửi thanh toán được retry sau khi gặp timeout dù server có thể đã xử lý thành công, anh/chị sẽ xác định cơ chế idempotency và cách theo dõi trạng thái trong pipeline bất đồng bộ ra sao?
Một dịch vụ retry request lỗi bằng Task.Delay nhưng ứng dụng đang shutdown vẫn giữ những tác vụ chờ, anh/chị sẽ truyền tín hiệu hủy vào backoff và đóng quy trình như thế nào?
Khi nhiều lời gọi tới cùng API cùng gặp lỗi 429, anh/chị sẽ thiết kế giới hạn concurrency, thời gian chờ và retry jitter để tránh đồng loạt gây quá tải như thế nào?
Một endpoint cần chạy 1.000 request tới các hệ thống độc lập nhưng không thể mở đồng thời 1.000 kết nối, anh/chị sẽ xây bộ điều phối tác vụ có giới hạn như thế nào?
Khi sử dụng Parallel.ForEachAsync để xử lý danh sách đầu vào, anh/chị sẽ xác định mức song song, cancellation và các lỗi từng phần trong quá trình lặp như thế nào?
Một nhóm định dùng PLINQ để gọi dịch vụ HTTP bất đồng bộ cho từng hàng, anh/chị sẽ so sánh PLINQ dành cho phép tính song song với pipeline async I/O ra sao?
Một ứng dụng dùng Parallel.For cho thao tác I/O chặn luồng, anh/chị sẽ đánh giá ảnh hưởng tới ThreadPool và lựa chọn API async hoặc producer-consumer phù hợp như thế nào?
Một dịch vụ tính tổng các phần dữ liệu song song nhưng kết quả thay đổi đôi chút giữa các lần chạy do số thực, anh/chị sẽ đánh giá thứ tự tổng hợp và yêu cầu determinism ra sao?
Khi cần giữ kết quả đúng thứ tự đầu vào dù các tác vụ xử lý xong không theo thứ tự, anh/chị sẽ lựa chọn cách gắn vị trí và tổng hợp kết quả như thế nào?
Một ứng dụng dùng Task.WhenAll cho nhiều cập nhật độc lập nhưng một lỗi bất ngờ khiến hệ thống không biết mục nào đã ghi thành công, anh/chị sẽ xác định cách báo cáo kết quả từng phần như thế nào?
Một bộ xử lý nhận nhiều yêu cầu cùng cập nhật một đối tượng cache, anh/chị sẽ đánh giá race condition giữa đọc và ghi và cách giới hạn phạm vi trạng thái dùng chung ra sao?
Một giá trị cache đã hết hạn khiến 200 request cùng tải lại từ backend, anh/chị sẽ thiết kế cơ chế gộp yêu cầu đang chạy để tránh hiện tượng cache stampede như thế nào?
Một giao diện tìm kiếm phát tác vụ async sau mỗi lần gõ, anh/chị sẽ phối hợp debounce, hủy tác vụ cũ và kiểm tra phiên truy vấn để không hiển thị kết quả lỗi thời ra sao?
Một tác vụ nền phát sự kiện cập nhật vào UI thread trong lúc cửa sổ đã đóng, anh/chị sẽ xác định lifetime của subscription và điều kiện cập nhật an toàn như thế nào?
Khi ứng dụng gặp ThreadPool starvation dưới tải mà CPU không cao, anh/chị sẽ xác định các chỉ số thread count, queue length và thời gian chờ cần thu thập ra sao?
Một dịch vụ thỉnh thoảng treo nhưng không có exception trong log, anh/chị sẽ thu dump và phân tích wait chain, lock owner và các Task chờ nhau như thế nào?
Khi kết nối tới cơ sở dữ liệu chậm và hàng trăm request cùng pending, anh/chị sẽ dùng tracing và metrics để phân biệt chờ pool kết nối, chờ khóa và chờ I/O như thế nào?
Một hàm async ném exception sau khi caller bỏ quên Task không await, anh/chị sẽ xác định cách quan sát unobserved task faults và phòng tránh thất lạc lỗi ra sao?
Khi Task.WhenAll có nhiều tác vụ fault cùng lúc, anh/chị sẽ so sánh exception được ném khi await với tập lỗi lưu trong Task và cách ghi log đầy đủ như thế nào?
Một thư viện có thể gọi continuation trên TaskScheduler tùy biến, anh/chị sẽ xác định phạm vi scheduler và ảnh hưởng tới hiệu năng khi thiết kế mã dùng chung ra sao?
Một callback async trong vòng lặp vô tình dùng biến loop bị thay đổi trước lúc callback chạy, anh/chị sẽ kiểm tra capture và thời điểm tạo giá trị cho từng tác vụ như thế nào?
Một bộ kiểm thử dùng Thread.Sleep để hy vọng các worker đã xử lý xong và đôi khi thất bại trên CI, anh/chị sẽ tạo điểm đồng bộ chủ động và quan sát Task hoàn tất như thế nào?
Khi unit test gọi phương thức async nhưng không await kết quả, lỗi xảy ra sau khi test đã báo thành công, anh/chị sẽ tổ chức test trả Task và kiểm tra exception như thế nào?
Một bài kiểm thử cần tái hiện race condition hiếm giữa hai writer, anh/chị sẽ dùng barrier hoặc điểm đồng bộ do test điều khiển để cố định thứ tự sự kiện như thế nào?
Một hệ thống dùng Task.Run để che việc khóa shared state quá lâu, anh/chị sẽ lập phép đo contention và phân biệt việc chuyển việc sang luồng khác với việc giải quyết nguyên nhân ra sao?
Một dự án muốn thay BlockingCollection cũ bằng Channel để hỗ trợ async consumers, anh/chị sẽ đánh giá khác biệt API, completion, backpressure và cancellation như thế nào?
Một BackgroundService có nhiều vòng consumer đọc Channel và nhận lệnh dừng từ host, anh/chị sẽ thiết kế thứ tự ngừng producer, hoàn tất writer và drain công việc đang chờ ra sao?
Một dịch vụ shutdown nhận CancellationToken nhưng có thao tác cần checkpoint dữ liệu, anh/chị sẽ cân bằng deadline dừng, hủy tác vụ và bảo đảm không đánh dấu thành công sớm như thế nào?
Khi dữ liệu được cập nhật từ nhiều công đoạn async và chỉ một phần có thể rollback, anh/chị sẽ xác định ranh giới transaction và cách phục hồi lỗi không thể rollback ra sao?
Một ứng dụng sử dụng IProgress để thông báo tiến độ xử lý hàng loạt, anh/chị sẽ kiểm tra ngữ cảnh gọi callback và cách tránh gây quá nhiều lần cập nhật giao diện như thế nào?
Một thread pool tùy chỉnh ưu tiên tác vụ CPU nặng khiến các yêu cầu ngắn bị đói tài nguyên, anh/chị sẽ xây cơ chế xếp hàng và đo fairness, p95, p99 latency như thế nào?
Một benchmark cho thấy throughput tăng khi tăng độ song song nhưng độ trễ mỗi yêu cầu tăng mạnh, anh/chị sẽ chọn mức concurrency theo SLA và số liệu thực nghiệm như thế nào?
Một hệ thống phân tán có nhiều request song song và log chỉ ghi thread ID, anh/chị sẽ thiết kế correlation ID cùng Activity tracing xuyên qua await và message pipeline như thế nào?
Một thư viện async dùng cancellation nhưng tài nguyên socket vẫn còn mở sau khi caller bỏ request, anh/chị sẽ kiểm chứng disposal, timeout và số handle theo tải dài hạn như thế nào?
Một endpoint C# dùng async/await đầy đủ nhưng throughput không tăng khi tăng số request, anh/chị sẽ xác định giới hạn database, thread pool, channel backlog và external API bằng cách đo như thế nào?
Khi bàn giao một dịch vụ C# dùng Task, Channel và xử lý đa luồng cho vận hành, anh/chị sẽ yêu cầu bằng chứng nào về hủy tác vụ, deadlock, giới hạn tải, log lỗi và kịch bản dừng an toàn?
