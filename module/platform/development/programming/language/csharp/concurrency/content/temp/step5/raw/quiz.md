Một phương thức async Task<int> được gọi khi mọi câu lệnh đầu đều không có await; phần mã trước await chưa hoàn thành đầu tiên chạy thế nào?
A. Được đặt vào một luồng mới riêng cho mỗi lời gọi
B. Bị trì hoãn đến khi caller lần đầu thực hiện await
C. Chạy trên luồng gọi đến await chưa hoàn thành đầu tiên
D. Được chuyển ngay sang ThreadPool trước lệnh đầu tiên
Đáp án đúng: C

Giao diện C# đang await một lời gọi HTTP bất đồng bộ; ý nghĩa chính của await với luồng UI là gì?
A. Tạo thêm UI thread để tải dữ liệu song song
B. Giữ UI thread ngủ cho đến khi HTTP hoàn thành
C. Không giữ UI thread trong lúc chờ HTTP hoàn thành
D. Chạy HTTP đồng bộ nhưng ưu tiên cao hơn UI
Đáp án đúng: C

Một dịch vụ cần thực hiện phép xử lý ảnh nặng CPU và một truy vấn HTTP; công việc nào thường phù hợp nhất với Task.Run?
A. Phép xử lý ảnh CPU-bound cần chuyển khỏi thread gọi
B. Thao tác Task.Delay chờ một khoảng thời gian định sẵn
C. Yêu cầu HTTP đã có phương thức async không chặn
D. Việc đọc stream qua ReadAsync được hỗ trợ sẵn
Đáp án đúng: A

Trong handler, Thread.Sleep(1000) khiến UI đứng hình, còn await Task.Delay(1000) thì không; điểm khác biệt nào giải thích?
A. Task.Delay thực hiện ngủ đồng bộ ở cùng UI thread
B. Task.Delay tạo chờ bất đồng bộ không giữ UI thread
C. Task.Delay biến các lệnh UI thành thao tác song song
D. Task.Delay tự đưa toàn bộ handler sang một thread mới
Đáp án đúng: B

Một callback sự kiện Click dùng async void rồi phát sinh lỗi sau await; thiết kế nào phù hợp cho logic nghiệp vụ bên trong?
A. Đổi service thành async void để lỗi lan qua lời gọi await
B. Bỏ await để lỗi được trả ngay từ phương thức sự kiện
C. Giữ event handler mỏng, await Task từ service
D. Dùng Task.Result cho service để gom ngoại lệ tại UI
Đáp án đúng: C

Một phương thức gọi SaveAsync() nhưng bỏ qua Task trả về và lập tức báo lưu thành công; rủi ro trọng yếu là gì?
A. Trình biên dịch tự biến lời gọi thành lệnh blocking
B. Task có thể chưa xong và lỗi chưa được quan sát
C. Mọi ngoại lệ được đổi thành giá trị false tại caller
D. Lời gọi async tự chạy hoàn tất trước khi Task được trả
Đáp án đúng: B

Một UI handler dùng Task.Result cho tác vụ mà continuation cần quay lại UI SynchronizationContext; hiện tượng nào có thể xảy ra?
A. Bế tắc vì UI bị chặn trong khi continuation chờ UI
B. Dữ liệu bị copy do context thay đổi tại dòng Result
C. Không còn exception vì Result bỏ mọi lỗi bất đồng bộ
D. Race vì Task.Result tự tạo nhiều UI thread cùng lúc
Đáp án đúng: A

Một thư viện gọi await operation.ConfigureAwait(false); sau await, tác giả muốn thao tác trực tiếp WPF TextBox; cần hiểu gì?
A. ConfigureAwait(false) buộc công việc chạy đồng bộ
B. Continuation luôn tiếp tục trên UI context như trước
C. Không bảo đảm continuation còn trên UI context gốc
D. ConfigureAwait(false) tự cấp quyền truy cập mọi control
Đáp án đúng: C

Task.WhenAll nhận ba Task, một task lỗi sớm và hai task còn đang chạy; thời điểm Task tổng hoàn thành là khi nào?
A. Khi task nhanh nhất gọi cancellation cho các task khác
B. Ngay lúc task đầu tiên lỗi dù hai task khác chưa xong
C. Sau khi toàn bộ các Task thành phần đã kết thúc
D. Ngay khi bất kỳ task nào trả kết quả không lỗi
Đáp án đúng: C

Task.WhenAny trả Task đã hoàn thành sớm nhất trong số nhiều request; các request còn lại chịu tác động mặc định nào?
A. Chúng được chuyển sang trạng thái Faulted tập thể
B. Chúng vẫn tiếp tục trừ khi có logic hủy riêng
C. Chúng tự bị dừng sau thời gian của request nhanh nhất
D. Chúng tự bị hủy khi WhenAny hoàn tất thành công
Đáp án đúng: B

Khi await Task.WhenAll của nhiều Task bị lỗi, cần xem đầy đủ các ngoại lệ từ các task thành phần tại đâu?
A. Đọc CancellationToken của tác vụ WhenAll để lấy lỗi
B. Chỉ xem một Exception.Message từ phép await là đủ
C. Dùng Task.Status để truy cập từng exception gốc
D. Xem thuộc tính Exception của Task trả về từ WhenAll
Đáp án đúng: D

Một phương thức bất đồng bộ phải trả số bản ghi đọc được cho caller và cho phép caller bắt lỗi; chữ ký nào phù hợp?
A. Trả Task<int> để caller await cả kết quả lẫn lỗi
B. Trả CancellationToken để truyền số bản ghi đã đọc
C. Trả int dù thân phương thức có await bất đồng bộ
D. Trả async void để caller nhận int ở callback
Đáp án đúng: A

Người dùng bấm Hủy khi chương trình đang xử lý một vòng lặp CPU; CancellationTokenSource.Cancel() làm gì?
A. Đưa Task ngay về trạng thái Canceled không cần mã xử lý
B. Phát yêu cầu hủy để mã đang chạy chủ động quan sát
C. Giải phóng toàn bộ bộ nhớ mà tác vụ đã cấp phát
D. Ngắt cưỡng bức luồng CPU giữa một phép toán bất kỳ
Đáp án đúng: B

Trong vòng lặp xử lý nhiều tệp, gọi token.ThrowIfCancellationRequested() mang tác dụng gì khi token đã bị hủy?
A. Trả false cho vòng lặp dừng mà không có exception
B. Ném TimeoutException để caller thử xử lý lại
C. Xóa cờ IsCancellationRequested sau khi đã kiểm tra
D. Ném OperationCanceledException khi đã có yêu cầu hủy
Đáp án đúng: D

Một request phải dừng nếu người dùng hủy hoặc timeout toàn cục, nhưng hai nguồn token độc lập; giải pháp nào phù hợp?
A. Ghép hai CancellationToken bằng phép cộng trực tiếp
B. Đăng ký CancelAfter hai lần trên token bất biến
C. Tạo linked CTS bằng CreateLinkedTokenSource
D. Dùng SemaphoreSlim làm đại diện cho hai token hủy
Đáp án đúng: C

Một tác vụ chỉ được phép chạy tối đa năm giây; cách lên lịch tín hiệu hủy cho CancellationTokenSource nào phù hợp?
A. Gọi Task.Delay sau tác vụ nhưng không truyền token
B. Gọi CancelAfter rồi truyền token vào tác vụ
C. Đặt TaskCreationOptions.LongRunning vào mọi Task
D. Gọi Thread.Sleep trong CTS để kết thúc mọi worker
Đáp án đúng: B

Một client dùng await task.WaitAsync(timeout) rồi gặp TimeoutException; tác vụ gốc chịu ảnh hưởng nào mặc định?
A. Tác vụ gốc bị chuyển sang trạng thái Canceled
B. Mọi dependency của tác vụ gốc tự bị Dispose
C. Chỉ việc chờ timeout; tác vụ gốc vẫn có thể chạy
D. Tác vụ gốc được hủy đồng bộ trước khi ném lỗi
Đáp án đúng: C

Một hàm gọi HttpClient.GetAsync nhưng không truyền cancellation token từ API caller; hậu quả thường gặp nào?
A. Request HTTP tự dừng ngay sau khi caller hủy token
B. GetAsync tự đọc token từ thread đang gọi hiện tại
C. HttpClient sẽ đổi cancellation thành lỗi validation
D. Lượt hủy của caller không được truyền tới I/O HTTP
Đáp án đúng: D

Một Task đang xử lý kết quả từ TaskCompletionSource và continuation chạy ngay trong lúc producer giữ khóa; nên xét tùy chọn nào?
A. TaskCreationOptions.LongRunning để tạo UI thread mới
B. TaskCreationOptions.AttachedToParent cho toàn bộ kết quả
C. TaskCreationOptions.DenyChildAttach cho mọi callback
D. Dùng RunContinuationsAsynchronously khi tạo TCS
Đáp án đúng: D

Một phương thức trả ValueTask<T> từ nguồn có thể được tái sử dụng hạn chế; người gọi nên tuân thủ quy tắc nào?
A. Gọi AsTask mỗi lần để luôn có Task mới độc lập
B. Chỉ await một lần theo hợp đồng hoặc dùng Task
C. Await lại nhiều lần bất kể nguồn cấp phát phía dưới
D. Lưu ValueTask để nhiều thread await chung tùy ý
Đáp án đúng: B

Một async iterator trả IAsyncEnumerable<int> để đọc bản ghi từ mạng; thời điểm đọc thường diễn ra khi nào?
A. Chỉ sau khi consumer đã đọc hết toàn bộ nguồn
B. Ngay lúc gọi method tạo iterator, trước khi duyệt
C. Khi consumer duyệt và yêu cầu phần tử kế tiếp
D. Khi runtime khởi tạo một Thread riêng cho stream
Đáp án đúng: C

Một consumer dùng await foreach để đọc IAsyncEnumerable từ socket; yếu tố nào khác foreach thông thường?
A. Bước lấy phần tử tiếp theo có thể await bất đồng bộ
B. Mọi phần tử đều được tải trước khi vòng lặp bắt đầu
C. Vòng lặp tự giữ khóa của producer trong suốt phiên
D. Vòng lặp luôn chạy song song nhiều lượt ở ThreadPool
Đáp án đúng: A

Một async iterator có tham số CancellationToken nhưng await foreach chưa truyền được token đúng cách; annotation nào hỗ trợ?
A. Đánh dấu token tham số với [EnumeratorCancellation]
B. Dùng [AsyncStateMachine] cho mọi giá trị được yield
C. Dùng [ThreadStatic] để token theo đúng luồng dữ liệu
D. Dùng [MethodImpl] để token được hủy khi dispose
Đáp án đúng: A

Một caller có IAsyncEnumerable<Event> và CancellationToken để ngừng đọc khi người dùng thoát; cách nào phù hợp?
A. Đọc toàn bộ bằng ToList trước rồi kiểm token cuối
B. Duyệt với foreach thường rồi gọi token.Dispose()
C. Dùng await foreach cùng WithCancellation(token)
D. Truyền token vào GetHashCode của enumerable
Đáp án đúng: C

Một nguồn dữ liệu triển khai IAsyncDisposable để đóng kết nối bất đồng bộ; cú pháp nào giúp cleanup đúng cách?
A. Dùng await using để gọi DisposeAsync lúc rời scope
B. Dùng Task.Run gọi destructor của nguồn khi ra scope
C. Dùng using thường để tự await mọi cleanup bất đồng bộ
D. Dùng lock trên nguồn để DisposeAsync chạy trong lock
Đáp án đúng: A

Một pipeline dùng bounded Channel để producer không tạo dữ liệu nhanh hơn consumer xử lý; FullMode nào hỗ trợ chờ chỗ trống?
A. FullMode.DropOldest để producer chờ consumer xử lý
B. Dùng FullMode.Wait để chờ khi bounded channel đầy
C. FullMode.DropNewest để producer chờ không mất dữ liệu
D. FullMode.DropWrite để producer chờ cho tới lần đọc
Đáp án đúng: B

Một producer gọi ChannelWriter.WriteAsync khi bounded channel đã đầy và FullMode.Wait; kết quả hợp lý nào xảy ra?
A. Lượt ghi await tới lúc còn chỗ hoặc channel đóng
B. Lượt ghi tự tạo bộ đệm vô hạn để không phải chờ
C. Lượt ghi tự gọi TryComplete trước khi ghi item mới
D. Lượt ghi luôn bỏ item cũ và trả completed ngay
Đáp án đúng: A

Một producer dùng TryWrite trên bounded Channel đang đầy và cấu hình FullMode.Wait; kết quả thường là gì?
A. TryWrite trả false thay vì chờ chỗ trống bất đồng bộ
B. TryWrite xóa item cuối cùng để luôn ghi thành công
C. TryWrite ném TimeoutException theo thời gian mặc định
D. TryWrite chặn luồng tới khi reader lấy item khỏi hàng
Đáp án đúng: A

Một consumer dùng ReadAllAsync trên ChannelReader; khi writer Complete sau khi đã ghi vài item, consumer sẽ làm gì?
A. Tiếp tục chờ vô hạn vì Complete chỉ tác động producer
B. Đọc hết dữ liệu còn lại rồi kết thúc khi hoàn tất
C. Tự tạo thêm phần tử mặc định để đạt kích thước queue
D. Dừng ngay lúc Complete, bỏ mọi item vẫn còn trong queue
Đáp án đúng: B

Một producer đã kết thúc nên không còn dữ liệu mới trong Channel; API nào báo hoàn thành phía writer?
A. Gọi ReadAllAsync trên ChannelReader của producer
B. Gọi Task.WhenAll trên từng item đang nằm trong queue
C. Gọi SemaphoreSlim.Release cho channel đang dùng
D. Gọi TryComplete hoặc Complete trên ChannelWriter
Đáp án đúng: D

Nhiều producer và consumer cần dùng chung Channel cùng lúc; lựa chọn mặc định nào đúng?
A. Bật SingleWriter dù thực tế có nhiều producer đồng thời
B. Channel hỗ trợ đồng thời; khai đúng SingleReader/Writer
C. Mỗi producer phải tạo Channel mới cho cùng một reader
D. Mọi Channel chỉ cho phép một producer và một consumer
Đáp án đúng: B

Trong ChannelOptions, SingleReader=true thể hiện điều gì với mã sử dụng channel?
A. Là yêu cầu writer bắt buộc ghi từng item theo thứ tự
B. Là cam kết chỉ một reader đọc đồng thời để tối ưu
C. Là chỉ thị tự nhân bản mọi item cho các reader khác
D. Là yêu cầu chỉ được gọi ReadAsync đúng một lần
Đáp án đúng: B

Một API cần xử lý nhiều yêu cầu mạng với giới hạn số công việc đồng thời; Parallel.ForEachAsync có cơ chế nào phù hợp?
A. Dùng Task.Delay ở cuối để tăng giới hạn worker chạy
B. Dùng CancellationToken.None để giới hạn số lượt đồng thời
C. Thiết lập MaxDegreeOfParallelism qua ParallelOptions
D. Gọi Parallel.ForEachAsync sẽ tự xử lý tuần tự mọi item
Đáp án đúng: C

Một service khởi chạy hàng nghìn Task I/O khiến API đối tác bị giới hạn request; cần giới hạn concurrency thế nào?
A. Dùng TaskCreationOptions.LongRunning cho mỗi request
B. Dùng Thread.Sleep cho mọi task để giữ tải hợp lệ
C. Dùng Interlocked.Increment thay cho mọi giới hạn slot
D. Dùng SemaphoreSlim.WaitAsync để cấp phép theo số slot
Đáp án đúng: D

Khi một tác vụ đã WaitAsync thành công trên SemaphoreSlim rồi ném exception trong xử lý, cần tổ chức code thế nào?
A. Dùng Dispose semaphore sau mỗi tác vụ thay cho Release
B. Release trước khi bước xử lý bắt đầu để tránh kẹt
C. Release trong finally để hoàn trả slot kể cả khi lỗi
D. Chỉ Release khi xử lý thành công không có exception
Đáp án đúng: C

Một phương thức cần await I/O trong vùng truy cập tài nguyên dùng chung, nhưng định viết await bên trong lock; hướng nào đúng?
A. Dùng SemaphoreSlim.WaitAsync thay vì await trong lock
B. Dùng Thread.Sleep bên trong lock cho tới khi I/O xong
C. Dùng Monitor.Enter rồi await và tự bỏ kiểm tra luồng
D. Dùng lock vì C# cho phép await ngay trong lock block
Đáp án đúng: A

Một biến đếm chung được nhiều Thread tăng đồng thời; API nào bảo đảm thao tác tăng nguyên tử trên int?
A. Dùng Thread.MemoryBarrier thay cho phép tăng nguyên tử
B. Dùng Task.Yield trước phép tăng để tránh xung đột
C. Dùng volatile rồi viết counter++ từ nhiều Thread
D. Dùng Interlocked.Increment với biến đếm được chia sẻ
Đáp án đúng: D

Một biến đếm được đánh dấu volatile nhưng nhiều luồng vẫn mất lượt tăng với count++; nguyên nhân gì?
A. volatile tự khóa bộ nhớ nhưng chỉ bảo vệ thao tác đọc
B. volatile làm mỗi luồng có bản copy nên phép tăng bị bỏ
C. volatile loại bỏ mọi rào cản bộ nhớ ở phép tăng
D. volatile không biến phép tăng count++ thành nguyên tử
Đáp án đúng: D

ConcurrentDictionary.GetOrAdd có valueFactory tạo tài nguyên có side effect, chạy dưới nhiều thread; cần lưu ý gì?
A. Factory bị bỏ qua khi có hơn một thread truy cập
B. Factory có thể chạy nhiều lần dù chỉ một value được lưu
C. Factory luôn thực hiện trong khóa độc quyền của từ điển
D. Factory được chạy đúng một lần toàn cục cho mỗi key
Đáp án đúng: B

Hai thread cùng kiểm tra if (!cache.ContainsKey(k)) rồi cập nhật một Dictionary chung, gây race; hướng nào đúng?
A. Bảo vệ thao tác kiểm tra-cập nhật như một đơn vị đồng bộ
B. Chỉ đánh dấu biến k là readonly để giữ kết quả đúng
C. Chỉ thêm await Task.Yield giữa kiểm tra và cập nhật
D. Chỉ đổi tất cả dictionary key sang kiểu immutable
Đáp án đúng: A

Hai thread lần lượt lấy lock A rồi B và lock B rồi A, khiến ứng dụng đôi lúc đứng; biện pháp phòng ngừa nào phù hợp?
A. Giữ thứ tự lấy khóa thống nhất ở mọi đường thực thi
B. Đặt cả hai lock thành static để hệ thống tự sắp thứ tự
C. Tăng ThreadPool.MinThreads để phá vòng chờ giữa khóa
D. Chèn Task.Delay giữa hai lệnh lock để tránh bế tắc
Đáp án đúng: A

Một API server gọi .Wait() cho hàng nghìn Task I/O rồi thấy ThreadPool cạn và phản hồi chậm; nguyên nhân nào phù hợp?
A. Task.Delay tự ngăn ThreadPool tạo thread khi đang tải
B. Await bất đồng bộ làm mỗi request cần thêm thread mới
C. Channel có buffer tự giới hạn mọi worker thread
D. Chặn ThreadPool thread khi chờ I/O có thể gây starvation
Đáp án đúng: D

Một ứng dụng dùng AsyncLocal<string> làm correlation ID rồi gọi các phương thức async có await; thuộc tính nào giải thích giá trị được truyền theo luồng logic?
A. AsyncLocal chỉ có hiệu lực trong SynchronizationContext UI
B. AsyncLocal gắn vĩnh viễn vào một Thread OS bất kỳ
C. AsyncLocal được mang theo ExecutionContext qua các bước await
D. AsyncLocal lưu chung một trường static cho mọi request
Đáp án đúng: C

Một thư viện phải phân biệt ExecutionContext và SynchronizationContext trong các callback async; phát biểu nào đúng?
A. ExecutionContext chỉ ghi exception, SynchronizationContext chỉ hủy Task
B. SynchronizationContext mang AsyncLocal, ExecutionContext chỉ mở UI
C. Hai context cùng đảm nhiệm tạo một Thread mới cho mỗi await
D. ExecutionContext mang ngữ cảnh logic; SynchronizationContext định lịch
Đáp án đúng: D

Một hệ thống đôi lúc treo khi tăng tải, cần chẩn đoán deadlock hoặc thread starvation; bằng chứng nào nên thu thập trước?
A. Chỉ log nội dung từng HTTP body và số lần parse JSON
B. Chỉ xóa cache để ThreadPool trở về số thread mặc định
C. Chỉ tăng timeout để lỗi tự biến mất trước khi xem stack
D. Thu stack, Task đang chờ và chỉ số của ThreadPool
Đáp án đúng: D

Một Task.Run nhận cancellation token nhưng delegate đã bắt đầu vòng tính toán; nếu token bị hủy giữa chừng, điều gì đúng?
A. Delegate đang chạy phải tự quan sát token để dừng
B. Task.Run tự phá luồng đang tính toán tại vị trí hiện hành
C. Delegate bị hủy ngay mà không cần quan sát cancellation
D. Task.Run tự chuyển delegate sang Task.Delay để chờ hủy
Đáp án đúng: A

Một async Task ném OperationCanceledException gắn đúng token đã được yêu cầu hủy; trạng thái nào thường được Task ghi nhận?
A. Task chuyển lỗi hủy thành AggregateException thành công
B. Task kết thúc với trạng thái RanToCompletion và kết quả null
C. Task tự tạo Task mới rồi đánh dấu tác vụ cũ Faulted
D. Task hoàn tất ở trạng thái Canceled, không phải Faulted
Đáp án đúng: D

Hai async Task được thiết kế sao cho tác vụ A await B, còn B lại await A, không dùng bất kỳ lock nào; vấn đề nào xảy ra?
A. Không thể deadlock khi code không sử dụng Monitor hoặc lock
B. Vòng chờ A-B có thể deadlock dù không dùng khóa
C. Task scheduler tự phá vòng chờ bằng cách hủy một Task
D. Await sẽ tự chạy đồng bộ Task kia để phá vòng chờ
Đáp án đúng: B
