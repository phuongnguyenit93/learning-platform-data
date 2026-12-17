Sau bước phân tích cú pháp, CPython thường tạo gì để thực thi mã Python?
A. Code object chứa bytecode cho máy ảo.
B. Module object chứa mã máy của CPU đích.
C. AST object được đi bộ ở mỗi lệnh chạy.
D. File binary độc lập với interpreter Python.
Đáp án đúng: A

Cần xem opcode của một hàm trong CPython, công cụ nào phù hợp?
A. dis.dis cho thấy bytecode của hàm.
B. ast.dump cho thấy opcode đã chạy gần đây.
C. inspect.signature cho thấy opcode nội bộ.
D. sys.getsizeof cho thấy chỉ thị VM.
Đáp án đúng: A

compile(source, filename, "exec") thông thường trả về gì?
A. Module object đã được import hoàn chỉnh.
B. Code object để chuyển cho exec thực thi.
C. AST object để thực thi trực tiếp bằng CPU.
D. Function object được nạp sẵn vào globals.
Đáp án đúng: B

File .pyc chủ yếu giúp CPython giảm công việc nào khi import?
A. Tạo lại các object global từ snapshot trước đó.
B. Liên kết thư viện native cho mọi function Python.
C. Đọc dữ liệu database mỗi lần khởi tạo module.
D. Biên dịch lại source thành bytecode khi cache hợp lệ.
Đáp án đúng: D

Vì sao .pyc tạo từ phiên bản CPython khác có thể không được dùng?
A. Phân quyền file .pyc luôn gắn với một máy vật lý.
B. Tên file source phải giống tên user hệ điều hành.
C. Bytecode và dấu nhận diện cache có thể không tương thích.
D. Mọi .pyc chỉ có tác dụng ở virtual environment.
Đáp án đúng: C

Một module đã được import, lệnh import lần nữa trong process thường lấy từ đâu?
A. Bản module mới dựng từ AST trên mỗi request.
B. Bản object khôi phục từ trạng thái trong .pyc.
C. Cache module trong sys.modules của interpreter.
D. Module khác có tên gần giống trong sys.path.
Đáp án đúng: C

Source module thay đổi trên đĩa sau import, vì sao import lại chưa chắc cập nhật?
A. sys.modules có thể còn giữ module đã load.
B. GC luôn quyết định lúc module được import lại.
C. Mọi module tự reload sau mỗi lần đọc source.
D. Import bắt buộc chạy compile cho lần gọi thứ hai.
Đáp án đúng: A

Sau importlib.reload(m), tên x lấy trước đó qua from m import x thay đổi thế nào?
A. Binding x cũ không tự được gán lại bởi reload.
B. Toàn bộ binding từ m được tự đổi sang object mới.
C. Reload luôn xóa mọi tham chiếu tới m trước đó.
D. Mọi import cũ trở thành None sau khi reload.
Đáp án đúng: A

Muốn đọc cấu trúc cú pháp Python nhưng không chạy lệnh, API nào thích hợp?
A. exec chạy source trong namespace bị khóa.
B. eval phân tích source rồi bỏ qua hàm gọi.
C. compile chạy toàn source trước khi trả AST.
D. ast.parse tạo cây cú pháp của source.
Đáp án đúng: D

Tham số hàm có giá trị mặc định là list, list được tạo thường ở đâu?
A. Tại thời điểm định nghĩa hàm và có thể dùng lại.
B. Trong mỗi lời gọi hàm trước khi vào thân hàm.
C. Khi người gọi truyền None cho tham số đó.
D. Khi bộ thu gom rác chọn hàm để theo dõi.
Đáp án đúng: A

func.__code__.co_varnames cung cấp thông tin nào?
A. Giá trị từng biến trên tất cả stack frame hiện có.
B. Tên các thread đang thực thi cùng một function.
C. Kích thước memory của tất cả biến global.
D. Tên biến local do compiler ghi trong code object.
Đáp án đúng: D

Tại sao không nên viết công cụ phụ thuộc cố định vào opcode của dis qua các Python version?
A. Opcode là chuẩn bắt buộc thống nhất mọi interpreter.
B. Opcode chỉ bị đổi khi đổi tên function trong source.
C. dis luôn trả instruction set của phần cứng CPU.
D. Bytecode là chi tiết triển khai có thể được thay đổi.
Đáp án đúng: D

Tại sao tối ưu theo số opcode mà không profile có thể sai hướng?
A. Mọi opcode có chi phí CPU giống nhau trong thực tế.
B. Chi phí còn phụ thuộc I/O, cấp phát và thư viện gọi.
C. Bytecode luôn chi phối hơn mọi công việc native.
D. Độ dài source luôn bằng thời gian chạy sau compile.
Đáp án đúng: B

Trong CPython, x = x + 1 với x là int thường có hệ quả nào?
A. Tên x được gán sang một giá trị int mới.
B. Giá trị int cũ bị sửa trực tiếp qua binding x.
C. Mọi tên cùng trỏ int cũ tự động cùng tăng.
D. Hệ thống tạo một số thực float thay vì int.
Đáp án đúng: A

RecursionError do hàm gọi quá sâu chủ yếu phản ánh giới hạn nào?
A. Giới hạn kích thước duy nhất của code object.
B. Giới hạn độ sâu đệ quy của interpreter.
C. Giới hạn số module được giữ trong sys.modules.
D. Giới hạn số thread có thể tạo trong process.
Đáp án đúng: B

Tăng recursion limit cực lớn có thể gặp hệ quả nào?
A. Mọi vòng đệ quy tự chuyển thành tail-call tối ưu.
B. GC bị vô hiệu hóa khi limit vượt ngưỡng mặc định.
C. Mỗi frame mới tự chuyển qua một process phụ.
D. Native stack và tài nguyên chạy có thể bị cạn.
Đáp án đúng: D

Dùng traceback để chẩn đoán exception nhằm biết điều gì?
A. Toàn bộ opcode đã chạy kể từ khi process mở.
B. Chuỗi frame và vị trí lỗi qua các lời gọi.
C. Mọi đối tượng heap đang giữ reference tới lỗi.
D. Tất cả thread có thể truy cập function hiện tại.
Đáp án đúng: B

Circular import có thể gây AttributeError khi import module A từ B vì sao?
A. sys.modules không lưu A trước khi mọi import xong.
B. Cyclic GC tự xóa mọi attribute trong module A.
C. Module A có thể chưa khởi tạo xong khi B đọc nó.
D. Mọi vòng import luôn bị parser từ chối biên dịch.
Đáp án đúng: C

Một closure cần free variable từ hàm bao, code object phản ánh ở đâu?
A. co_freevars mô tả tên biến tự do của code.
B. co_consts chứa giá trị hiện thời của mọi cell.
C. co_names giữ snapshot của tất cả object global.
D. co_stacksize lưu địa chỉ native của closure.
Đáp án đúng: A

Khi source có statement top-level ở module, import có thể làm gì?
A. Chỉ đọc định nghĩa nên không chạy bất kỳ statement nào.
B. Tự động bao mọi statement vào hàm main().
C. Chạy toàn bộ statement thêm lần nữa ở mỗi import.
D. Thực thi side effect top-level ở lần import thực sự.
Đáp án đúng: D

Muốn so sánh interpreter optimization giữa bản CPython cũ và mới, cần ưu tiên gì?
A. Đếm số file .pyc vì chúng đo tốc độ trực tiếp.
B. Giả định cùng source thì opcode và thời gian giống.
C. Benchmark workload trên cả hai môi trường thực tế.
D. Chỉ so số package đang tồn tại trong sys.modules.
Đáp án đúng: C

Hai tên a và b cùng trỏ tới list, b.append(3) ảnh hưởng a như thế nào?
A. a không đổi vì phép gán b đã deep-copy list.
B. a tự nhận bản sao list mới sau lần append.
C. a trở thành tuple khi list b đổi kích thước.
D. a nhìn thấy item mới do chung đối tượng list.
Đáp án đúng: D

Hai object tham chiếu mạnh lẫn nhau nhưng không còn root bên ngoài, vấn đề nào?
A. Reference counting đơn độc không phá được chu kỳ.
B. Hai object tự giải phóng vì mỗi cái chỉ có một ref.
C. GIL tự tháo mọi liên kết khi chuyển thread.
D. Object tự bị xóa nếu cả hai cùng kiểu dữ liệu.
Đáp án đúng: A

Cơ chế CPython nào có thể thu gom các vòng tham chiếu không còn truy cập được?
A. Bytecode compiler nhận biết object sau khi chạy.
B. sys.modules tự truy vết vòng trong mọi namespace.
C. Cyclic garbage collector theo dõi object thích hợp.
D. Scheduler xóa vòng khi không còn thread active.
Đáp án đúng: C

gc.collect không làm giảm cache global giữ nhiều object vì sao?
A. gc.collect chỉ làm việc với file source chưa import.
B. Các object vẫn còn strong reference từ cache.
C. Object trong cache luôn được chuyển thành weakref.
D. Collector tự ngừng khi phát hiện biến global.
Đáp án đúng: B

sys.getrefcount(obj) có thể lớn hơn số tham chiếu quan sát được do đâu?
A. Hàm tự đếm weak reference như strong reference.
B. Giá trị trả về được tính bằng số byte object.
C. Hàm luôn cộng thêm số thread đang chạy.
D. Lời gọi hàm có thể tăng reference tạm thời.
Đáp án đúng: D

weakref.ref(obj) cung cấp đặc tính nào cho object hỗ trợ weakref?
A. Tạo thêm một bản deep copy của target.
B. Tự hoãn GC target tới khi process kết thúc.
C. Không giữ target sống bằng strong reference.
D. Biến target thành object không thể thay đổi.
Đáp án đúng: C

Khi object đã được giải phóng, gọi weak reference của nó thường nhận gì?
A. Reference tới bản copy cuối cùng của target.
B. Exception KeyError luôn xuất hiện khi gọi.
C. Địa chỉ memory cũ của object đã bị xóa.
D. None báo target không còn được tham chiếu.
Đáp án đúng: D

WeakValueDictionary được dùng làm cache, ứng dụng cần chấp nhận điều gì?
A. Value sống mãi tới khi explicit clear cache.
B. Value tự được serialize khi interpreter thoát.
C. Value có thể mất khi không còn strong reference.
D. Value luôn được sao chép khi truy cập lại.
Đáp án đúng: C

Dùng __del__ làm cách duy nhất đóng socket có rủi ro nào?
A. Socket luôn được đóng đúng cuối block với __del__.
B. Thời điểm cleanup không nên phụ thuộc finalization.
C. Finalizer được bảo đảm gọi khi process bị kill.
D. __del__ chạy trước mọi return của hàm tạo socket.
Đáp án đúng: B

Một resource phải được đóng kể cả khi có exception, kỹ thuật nào phù hợp?
A. Dùng sys.getsizeof trước lúc đóng resource.
B. Dùng context manager với with để dọn sau block.
C. Dùng __repr__ để giải phóng file descriptor.
D. Dùng biến global giữ socket tới khi process thoát.
Đáp án đúng: B

CPython có cơ chế pymalloc thường nhắm đến kiểu cấp phát nào?
A. Các block bộ nhớ nhỏ theo chính sách allocator.
B. Duy nhất các vùng nhớ GPU trong extension C.
C. Mọi kết nối mạng mà interpreter đang mở.
D. Bộ nhớ chia sẻ giữa mọi Python process.
Đáp án đúng: A

Class có nhiều instance và danh sách thuộc tính khá cố định, __slots__ hữu ích gì?
A. Tự động biến class thành native compiled module.
B. Có thể giảm overhead lưu property cho từng instance.
C. Bảo đảm toàn bộ subclass đều không có __dict__.
D. Tự động thu gom mọi cycle liên quan tới class.
Đáp án đúng: B

Khi dùng __slots__ và kế thừa class, điều gì cần xem xét?
A. Mọi subclass đều bị khóa mọi attribute mới.
B. Khả năng có __dict__ tùy cách khai báo class con.
C. __slots__ tự chuyển trường nested thành immutable.
D. __slots__ xóa tất cả GC reference cho instance.
Đáp án đúng: B

copy.copy một object chứa list con thường tạo loại bản sao nào?
A. Bản sao nông có thể vẫn dùng chung list con.
B. Bản sao sâu luôn tạo các list con mới độc lập.
C. Bản sao rỗng chỉ giữ tên class của object.
D. Bản sao làm mọi list con thành tuple bất biến.
Đáp án đúng: A

copy.deepcopy với object giữ socket cần đánh giá điều gì?
A. Socket luôn được clone cùng kết nối TCP hoạt động.
B. deepcopy sẽ tự đóng socket gốc trước khi sao chép.
C. Khả năng copy tài nguyên native và hợp đồng identity.
D. deepcopy bỏ qua mọi object có chu kỳ tham chiếu.
Đáp án đúng: C

Một cache global khiến object không biến mất sau gc.collect, bước nào hữu ích?
A. Tăng gc.collect theo mỗi request để xóa cache.
B. Chỉ tắt GIL để các reference tự giải phóng.
C. Xóa thư mục __pycache__ trong khi process chạy.
D. Tìm strong owner đang giữ object và giảm retention.
Đáp án đúng: D

gc.get_referrers(obj) hỗ trợ điều tra đối tượng bị giữ bằng cách nào?
A. Cho biết kích thước RSS của tất cả process.
B. Liệt kê tất cả opcode đã chạy trong function.
C. Hiển thị các object đang tham chiếu đến obj.
D. Đo thời gian CPU trung bình của mọi method.
Đáp án đúng: C

Một extension C giữ PyObject* borrowed reference để dùng sau, rủi ro nào?
A. Borrowed reference tự tăng refcount cho tới khi callback.
B. Python tự sao chép target sang một vùng memory mới.
C. Target có thể bị hủy nếu không giữ strong reference.
D. Borrowed reference cấm bộ thu gom giải phóng target.
Đáp án đúng: C

Con trỏ native giữ địa chỉ buffer Python sau khi chủ sở hữu buffer chết, nguy cơ nào?
A. Con trỏ có thể không còn trỏ vào vùng dữ liệu hợp lệ.
B. GC luôn giữ buffer cho mọi con trỏ C bên ngoài.
C. Python tự cập nhật con trỏ C sau khi di chuyển buffer.
D. Buffer luôn được OS khóa tới khi process thoát.
Đáp án đúng: A

Một trong hai biến trỏ cùng object bị del, nhận định nào đúng?
A. Object luôn được giải phóng ngay khi del một biến.
B. Object có thể vẫn sống qua các reference còn lại.
C. del tự gọi gc.collect cho tất cả object liên quan.
D. Tên còn lại tự chuyển sang bản deep copy mới.
Đáp án đúng: B

GIL trong bản CPython thông thường tác động chính đến điều gì?
A. Hạn chế các thread thực thi bytecode cùng lúc.
B. Giới hạn số thread sống trong một interpreter.
C. Khóa mọi kết nối socket cho tới khi process dừng.
D. Bảo vệ toàn bộ bất biến nhiều bước của object.
Đáp án đúng: A

Vì sao ThreadPoolExecutor có thể giúp dịch vụ có nhiều request I/O?
A. Thread khác tiến triển trong lúc một thread chờ I/O.
B. ThreadPool tự chuyển mọi network call thành process.
C. Mỗi thread được một bộ interpreter không dùng GIL.
D. GIL tự tăng tổng số lõi CPU để phục vụ request.
Đáp án đúng: A

Tăng số thread cho vòng lặp Python chỉ làm tính toán CPU nhưng không nhanh lên; vì sao?
A. ThreadPool mặc định xóa kết quả cache của mọi phép tính.
B. Python tự chuyển các hàm nặng thành network I/O.
C. GIL có thể hạn chế song song code Python CPU-bound.
D. Các thread buộc dùng chung một core ở mọi môi trường.
Đáp án đúng: C

Khi muốn dùng nhiều core cho tính toán Python thuần, giải pháp nào đáng xem?
A. ThreadPoolExecutor chắc chắn vượt GIL ở mọi Python loop.
B. asyncio.create_task tự chạy bytecode trên nhiều core.
C. threading.Event cấp thêm core cho từng coroutine.
D. ProcessPoolExecutor chạy worker trên nhiều process.
Đáp án đúng: D

Một counter được nhiều thread cùng tăng bằng += 1, GIL đã đủ bảo vệ logic chưa?
A. Đủ, GIL bảo đảm cả chuỗi đọc, cộng, ghi là atomic.
B. Chưa, thao tác ghép vẫn cần bảo vệ shared state.
C. Đủ, mọi kiểu số Python tự có transaction đa bước.
D. Chưa, vì thread không được dùng chung biến Python.
Đáp án đúng: B

Hai thread cập nhật những trường có liên hệ của một object, cách giữ bất biến nào?
A. Dùng Lock cho toàn bộ vùng đọc, tính toán và ghi.
B. Chỉ dùng GIL vì mọi thao tác là một bytecode duy nhất.
C. Dùng Event đặt sau thao tác mà không cần kiểm tra.
D. Đợi gc.collect xong mới cập nhật các trường.
Đáp án đúng: A

Một thread muốn lấy lại lock mình đang giữ trong lời gọi lồng nhau, cần gì?
A. Lock thường luôn tự tăng cấp khóa khi gọi lại.
B. RLock hỗ trợ cùng thread acquire lặp có kiểm soát.
C. Semaphore chỉ cho chủ sở hữu tái nhập khóa hiện tại.
D. Event tự khóa object theo call stack của thread.
Đáp án đúng: B

Hai thread lấy khóa A và B theo thứ tự trái ngược nhau, rủi ro nào?
A. Deadlock do mỗi bên chờ khóa đang bị bên kia giữ.
B. Data leak do GIL tự sao chép cả hai lock sang file.
C. Lỗi import vì khóa không cho phép dùng hai tên.
D. Exception SyntaxError khi gọi acquire lần thứ hai.
Đáp án đúng: A

Muốn giới hạn năm cuộc gọi outbound đồng thời từ nhiều thread, dùng gì?
A. RLock(5) tự cho phép đúng năm luồng được vào.
B. Semaphore(5) giới hạn số luồng vào đoạn gọi.
C. Barrier(5) tự giới hạn tốc độ request mỗi giây.
D. Condition(5) tự cấp năm quyền truy cập socket.
Đáp án đúng: B

Một coroutine asyncio gọi time.sleep trong khi có task khác chờ chạy; tác dụng gì?
A. Tạm nhường event loop như await asyncio.sleep.
B. Chạy trên thread worker riêng mà không cần cấu hình.
C. Chặn event loop trong thời gian sleep đồng bộ.
D. Chuyển coroutine thành generator thực thi song song.
Đáp án đúng: C

Một coroutine muốn chờ không chặn các task khác, nên dùng gì?
A. time.sleep(...) để event loop tự nhận biết deadline.
B. threading.Lock.acquire để nhường mọi coroutine khác.
C. gc.collect để báo scheduler cho task khác chạy.
D. await asyncio.sleep(...) để nhường control cho loop.
Đáp án đúng: D

Async endpoint phải gọi SDK I/O đồng bộ và chậm; giải pháp nào có thể cân nhắc?
A. Chỉ thêm async vào tên hàm SDK chưa hỗ trợ await.
B. Gọi SDK trực tiếp vì mọi call tự chuyển thành await.
C. Dùng dis.dis để dời SDK sang một CPU core khác.
D. asyncio.to_thread cho đoạn blocking I/O thích hợp.
Đáp án đúng: D

Muốn xem thời gian tiêu tốn theo function call ở script Python, dùng gì?
A. cProfile thu thập thời gian và số lần gọi hàm.
B. dis.dis ghi thời gian mọi network call theo method.
C. ast.parse đo tổng CPU time ở từng stack frame.
D. sys.getsizeof tính wall time cho từng function.
Đáp án đúng: A

Trong pstats, cumtime dùng để đọc ý nghĩa nào?
A. Thời gian chỉ trong thân hàm loại toàn bộ lời gọi con.
B. Thời gian gồm hàm được đo và các lời gọi con.
C. Số byte đã được function cấp phát rồi giữ lại.
D. Số lượt coroutine đợi scheduler trên event loop.
Đáp án đúng: B

Một báo cáo cProfile có tottime, nó khác cumtime thế nào?
A. Tự cộng mọi thời gian chờ mạng của process khác.
B. Chỉ đo memory được tạo trong function hiện tại.
C. Tự lấy trung vị sau nhiều lần benchmark.
D. Không cộng thời gian tiêu tốn bên trong hàm con.
Đáp án đúng: D

Đo một hàm ngắn bằng đồng hồ một lần dễ nhiễu, công cụ nào giúp?
A. inspect.signature đo thời gian từng tham số đầu vào.
B. gc.get_referrers tự tìm hàm đang chậm trên CPU.
C. compile(source) tính độ trễ chạy bằng bytecode.
D. timeit lặp phép đo với setup và số lượt phù hợp.
Đáp án đúng: D

Muốn đo thời gian đã trôi qua của request gồm cả chờ I/O, dùng gì?
A. time.process_time để đo cả thời gian blocked I/O.
B. datetime.date.today như đồng hồ monotonic.
C. time.perf_counter khi lấy hiệu giữa hai mốc đo.
D. sys.getswitchinterval để đo latency request.
Đáp án đúng: C

Muốn so vị trí phân bổ Python memory trước và sau tải thử, dùng gì?
A. dis.get_instructions để đọc byte từng allocation.
B. ast.parse để tổng hợp size mọi object trong heap.
C. importlib.reload để xóa các allocation trước đó.
D. tracemalloc snapshots kèm compare_to theo traceback.
Đáp án đúng: D

tracemalloc chỉ được bật sau khi service đã tạo cache lớn; giới hạn nào?
A. Mọi snapshot luôn truy vết cả lịch sử trước startup.
B. Snapshot tự bắt tất cả buffer GPU và native malloc.
C. Phân bổ trước thời điểm bật có thể không có trace.
D. tracemalloc bắt buộc dọn cache trước khi ghi số liệu.
Đáp án đúng: C

sys.getsizeof trên list chứa object lớn phản ánh chi phí gì?
A. Toàn bộ các object được list tham chiếu đệ quy.
B. Mức RSS hiện tại của process và các child process.
C. Chi phí cấp phát của mọi thư viện native đang nạp.
D. Chủ yếu kích thước nông chứ không tự cộng object con.
Đáp án đúng: D

Profiler có gắn hook làm ứng dụng chậm đi, nhận định nào phù hợp?
A. Profile không bao giờ tạo thêm allocation hay call.
B. Thống kê profiler luôn trùng latency production.
C. Overhead đo có thể làm sai lệch timing runtime.
D. Profiler tự vô hiệu GIL cho mọi phần được đo.
Đáp án đúng: C

Muốn lấy mẫu CPU stack trên production với overhead thấp, loại nào?
A. Sampling profiler quan sát stack theo thời gian.
B. Bytecode disassembler ghi toàn bộ lịch sử request.
C. Công cụ import checker tự đo tất cả stack.
D. Python parser đếm AST node theo giây.
Đáp án đúng: A

Benchmark một tối ưu Python có sai biệt 3% sau một lượt chạy, làm gì?
A. Chọn lần nhanh nhất rồi coi đó là hiệu quả.
B. Chỉ dùng độ dài source để quyết định tốc độ.
C. Lặp lại nhiều lượt và xem nhiễu trước kết luận.
D. Giữ workload thay đổi liên tục để tránh cache.
Đáp án đúng: C

Một pipeline giữ nhiều list trung gian gây cấp phát lớn, bước nào?
A. Thay mọi generator bằng list copy ngay lúc tạo.
B. Chỉ tăng GC frequency để xóa list còn sống.
C. Dùng debugger thay profiler để tránh đo allocation.
D. Đo memory rồi cân nhắc iterator và materialization.
Đáp án đúng: D

Một extension C cần nhận và trả object Python, API nào liên quan?
A. POSIX thread API tự hiểu đối tượng Python bất kỳ.
B. Python/C API với PyObject và hợp đồng reference.
C. stdlib C tự chuyển mọi struct thành class Python.
D. Python disassembler tự tạo binding từ symbol C.
Đáp án đúng: B

C API trả một new reference cho caller, việc nào cần làm?
A. Caller có thể bỏ qua vì new reference không cần giải phóng.
B. Caller phải xóa target ngay trước khi đọc dữ liệu.
C. Caller quản lý ownership và giảm reference khi xong.
D. Caller chỉ cần gọi gc.collect sau mỗi request.
Đáp án đúng: C

Một extension muốn giữ borrowed reference qua lần callback sau, làm gì?
A. Giữ pointer vì borrowed reference tự làm owner.
B. Tăng strong reference thích hợp để bảo vệ vòng đời.
C. Giảm refcount ngay khi lưu con trỏ borrowed.
D. Đổi pointer thành integer rồi lưu vào danh sách.
Đáp án đúng: B

Một hàm C API trả PyObject* gặp lỗi, cách báo lỗi nào đúng?
A. Đặt exception rồi trả NULL theo hợp đồng API.
B. Ghi stderr rồi trả con trỏ stack cục bộ.
C. Trả Py_None mà bỏ qua trạng thái error đã set.
D. Trả số nguyên zero như một PyLong hợp lệ.
Đáp án đúng: A

Limited API và Stable ABI của CPython nhằm hỗ trợ mục tiêu gì?
A. Giảm phụ thuộc vào layout nội bộ theo phiên bản.
B. Buộc mọi extension chỉ chạy trên CPU x86-64.
C. Tự chuyển C code thành pure Python wheel.
D. Thay thế yêu cầu quản lý lifetime trong C API.
Đáp án đúng: A

Một native wheel build cho Linux được cài trực tiếp lên Windows, cần xét gì?
A. Mọi wheel đều chạy được trên mọi hệ điều hành.
B. Wheel phải phù hợp nền tảng và ABI thực tế.
C. Chỉ đổi tên file .so sang .pyd là đủ.
D. Python bytecode tự chuyển binary sang Windows.
Đáp án đúng: B

Native code nhận numpy.ndarray là slice với strides khác 1, nguy cơ gì?
A. Mọi slice NumPy luôn được copy thành mảng contiguous.
B. NumPy tự ép mọi dtype và stride thành float64.
C. Giả định contiguous có thể làm đọc sai vị trí phần tử.
D. C extension tự bảo vệ index sai dù dùng pointer.
Đáp án đúng: C

Một hàm C ghi dữ liệu qua pointer không kiểm tra capacity, nguy cơ gì?
A. Ghi vượt ranh giới buffer gây hỏng memory process.
B. Python VM tự kiểm tra mọi con trỏ C ngay lúc ghi.
C. GIL bảo đảm không có lỗi out-of-bounds trong C.
D. Compiler luôn tự tăng capacity vùng native buffer.
Đáp án đúng: A

Một native pointer trỏ tới biến stack local rồi Python giữ lại, lỗi nào?
A. Python tự giữ stack frame C sống đến lúc GC chạy.
B. Địa chỉ có thể hết hợp lệ sau khi C function return.
C. Con trỏ được tăng refcount như PyObject từ đầu.
D. Stack C tự chuyển sang heap mỗi khi gọi Python.
Đáp án đúng: B

Native extension lỗi use-after-free trong CI, loại kiểm tra nào?
A. Python black formatter phát hiện pointer bị giải phóng.
B. pip check chỉ ra chính xác vị trí C use-after-free.
C. AddressSanitizer hoặc công cụ kiểm tra memory native.
D. gc.collect tự tạo báo cáo stack C đầy đủ.
Đáp án đúng: C

Một C++ wrapper trả object được sở hữu bởi C++ nhưng Python giữ lâu hơn, vấn đề gì?
A. Python luôn tự kéo dài lifetime mọi con trỏ C++.
B. Wrapper mặc định deep-copy mọi object khi trả.
C. C++ destructor luôn chỉ chạy lúc interpreter tắt.
D. Lifetime của owner và reference cần được ràng buộc.
Đáp án đúng: D

Một extension viết C++ có exception vượt ranh giới binding, cần làm gì?
A. Để exception native thoát không cần bắt ở boundary.
B. Chuyển thành exception Python theo hợp đồng binding.
C. Đổi tất cả exception thành con trỏ stack rỗng.
D. Để GC tự chuyển std::exception thành RuntimeError.
Đáp án đúng: B
