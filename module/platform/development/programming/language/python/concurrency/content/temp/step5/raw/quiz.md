Dịch vụ dùng thư viện HTTP đồng bộ gọi hàng trăm API I/O-bound; cách điều phối nào phù hợp mà không cần thay thư viện?
A. Dùng ProcessPoolExecutor cho từng kết nối ngắn
B. Dùng asyncio.create_task gọi hàm blocking trực tiếp
C. Dùng vòng lặp tuần tự trong một thread duy nhất
D. Dùng ThreadPoolExecutor với số worker giới hạn
Đáp án đúng: D

Trong CPython có GIL mặc định, phép tính thuần Python cần tận dụng nhiều lõi CPU; lựa chọn nào phù hợp nhất?
A. Chia việc bằng ThreadPoolExecutor nhiều luồng
B. Chia việc bằng ProcessPoolExecutor đa tiến trình
C. Chia việc bằng asyncio.gather trong một event loop
D. Chia việc bằng threading.Timer cho từng phép tính
Đáp án đúng: B

Client HTTP bất đồng bộ phải duy trì hàng nghìn kết nối chờ mạng; mô hình nào dùng await để điều phối?
A. Dùng multiprocessing.Pool cho từng socket
B. Dùng threading.Lock bao toàn bộ network call
C. Dùng asyncio với HTTP client có API async
D. Dùng ProcessPoolExecutor cho từng response
Đáp án đúng: C

Với bản CPython có GIL thông thường, hạn chế nào cần xét khi nhiều thread cùng tính toán Python thuần?
A. Chỉ một thread chạy bytecode Python cùng lúc
B. Mọi thread luôn được chia đều tất cả lõi CPU
C. Mọi lệnh I/O của các thread đều phải tuần tự
D. Mọi thread đều có heap và object độc lập
Đáp án đúng: A

Hai thread gọi thư viện native giải phóng GIL trong đoạn chạy dài; nhận định nào đúng?
A. Đoạn native vẫn bị GIL chạy tuần tự
B. Mỗi lời gọi native tự sinh một process riêng
C. Mỗi lời gọi native bắt buộc dùng event loop
D. Các đoạn native đó có thể chạy song song
Đáp án đúng: D

Hai thread cùng sửa dict cache, thao tác kiểm tra-rồi-thêm phải nguyên tử; điều gì cần bảo vệ?
A. Chỉ phép đọc đầu tiên bằng print để kiểm tra
B. Chỉ phép gán sau cùng bằng một hàm sleep
C. Chỉ số lượng key bằng một bản sao dict
D. Toàn bộ chuỗi thao tác bằng đồng bộ phù hợp
Đáp án đúng: D

Process con sửa biến global được tạo trước khi spawn nhưng process cha không thấy cập nhật; nguyên nhân gì?
A. Mọi biến global tự đồng bộ khi process exit
B. Hai process có không gian bộ nhớ tách biệt
C. Process con luôn ghi thẳng vào stack của cha
D. GIL tự chặn thay đổi biến giữa các process
Đáp án đúng: B

Gửi task vào ProcessPoolExecutor gặp lỗi với local function hoặc closure; ràng buộc nào thường liên quan?
A. Hàm và đối số cần hỗ trợ serialization
B. Hàm phải được đánh dấu coroutine
C. Hàm phải chạy trên cùng thread của event loop
D. Hàm phải nằm trong một đối tượng threading.Lock
Đáp án đúng: A

Trên hệ dùng start method spawn, tại sao mã tạo worker nên đặt dưới `if __name__ == '__main__'`?
A. Tránh tạo lại process khi import module
B. Để process con chia sẻ biến local của process cha
C. Để process cùng dùng một thread CPU
D. Để bỏ qua yêu cầu serialize dữ liệu đầu vào
Đáp án đúng: A

Job gồm hàng trăm nghìn phép tính rất nhỏ bị chậm khi chia qua process pool; nên điều tra gì trước?
A. Chi phí chờ GIL giữa các process độc lập
B. Chi phí chạy callback của event loop duy nhất
C. Chi phí khởi tạo, serialize và lập lịch
D. Chi phí khóa trong một thread pool
Đáp án đúng: C

Dịch vụ cần tối đa tám lời gọi I/O đồng bộ đồng thời trong thread pool; cấu hình nào áp giới hạn worker?
A. Đặt maxsize=8 trên asyncio.Queue không dùng
B. Đặt timeout=8 trên mỗi đối tượng Future
C. Đặt daemon=True cho tất cả worker thread
D. Đặt max_workers=8 trên ThreadPoolExecutor
Đáp án đúng: D

Worker trong ThreadPoolExecutor(max_workers=1) gửi thêm việc vào cùng pool rồi gọi future.result(); nguy cơ gì?
A. Task con chạy ngay trên worker đang chờ
B. Deadlock do worker duy nhất tự chờ task con
C. Pool tự nâng số worker dù max_workers cố định
D. Future tự hủy task cha và trả về ngay lập tức
Đáp án đúng: B

Cần xử lý kết quả Future ngay khi từng tác vụ hoàn tất, không theo thứ tự gửi; API nào thích hợp?
A. Dùng Executor.map theo thứ tự input
B. Gọi Future.result của từng task theo thứ tự gửi
C. Dùng concurrent.futures.as_completed(futures)
D. Gọi executor.shutdown trước khi đọc tất cả future
Đáp án đúng: C

Pipeline dùng Executor.map với tác vụ có thời gian khác nhau; thứ tự kết quả được trả thế nào?
A. Theo thứ tự mỗi worker hoàn thành sớm nhất
B. Theo thứ tự các phần tử đầu vào đã truyền
C. Theo thứ tự mã thread ID tăng dần khi chạy
D. Theo thứ tự các exception được phát sinh
Đáp án đúng: B

Hai thread cùng kiểm tra số dư rồi trừ tiền, đôi lúc chấp nhận giao dịch vượt hạn mức; cần bảo vệ gì?
A. Chỉ Lock thao tác đọc số dư đầu tiên
B. Chỉ Lock khi in thông báo giao dịch
C. Giữ Lock xuyên suốt kiểm tra và cập nhật
D. Chỉ gọi time.sleep giữa hai bước xử lý
Đáp án đúng: C

Một method giữ Lock rồi gọi method khác cũng cần lấy khóa đó; khóa nào cho cùng thread lấy lại?
A. Dùng threading.Lock để tự tái nhập một lần
B. Dùng threading.Event làm khóa lồng
C. Dùng threading.Barrier làm mutex tái nhập
D. Dùng threading.RLock cho khóa tái nhập
Đáp án đúng: D

Consumer chờ queue có việc bằng threading.Condition; tại sao phải kiểm tra predicate khi thức dậy?
A. Thông báo luôn tương đương dữ liệu đã được lấy
B. Điều kiện tự động đặt lại queue về trạng thái rỗng
C. Có thể thức dậy khi điều kiện vẫn chưa thỏa
D. Mỗi notify đều khởi tạo worker thread mới
Đáp án đúng: C

Một thread chờ tín hiệu khởi tạo xong, nhiều thread khác chỉ cần biết dữ liệu sẵn sàng; primitive nào phù hợp?
A. Dùng threading.Barrier để giữ số permit truy cập
B. Dùng threading.Event làm cờ sẵn sàng dùng chung
C. Dùng threading.RLock để chứa payload khởi tạo
D. Dùng queue.PriorityQueue để lưu cờ boolean
Đáp án đúng: B

Hệ thống chỉ cho tối đa năm tác vụ cùng truy cập dịch vụ ngoài; primitive nào quản lý số lượt vào đồng thời?
A. Dùng threading.Lock cho phép năm lượt truy cập
B. Dùng threading.Event cấp năm permit
C. Dùng threading.Barrier cấp năm lượt truy cập
D. Dùng threading.Semaphore(5) với năm permit
Đáp án đúng: D

Producer nhanh hơn consumer và queue tăng gây áp lực RAM; cách nào tạo backpressure bằng hàng đợi thread-safe?
A. Dùng queue.SimpleQueue để chặn khi đầy
B. Dùng list thông thường với maxsize tự có
C. Dùng queue.Queue(maxsize=n) có giới hạn
D. Dùng deque không giới hạn rồi tăng producer
Đáp án đúng: C

Consumer lấy job từ queue.Queue nhưng quên gọi task_done(); ảnh hưởng nào xảy ra với nơi chờ hoàn thành?
A. Queue.join tự suy ra job đã xong khi gọi get
B. Queue.put bị cấm ngay sau khi consumer gọi get
C. Queue.join có thể treo vì job chưa task_done
D. Queue.qsize luôn trả về âm sau lần lấy job
Đáp án đúng: C

Hai process trao đổi task và kết quả giữa vùng nhớ tách biệt; đối tượng nào hỗ trợ giao tiếp an toàn?
A. Dùng multiprocessing.Queue để trao đổi message
B. Dùng queue.Queue để tự chia sẻ giữa process
C. Dùng asyncio.Queue để tự chia sẻ giữa process
D. Dùng threading.Event để chuyển trực tiếp object
Đáp án đúng: A

Trong asyncio event loop, coroutine nhường điều khiển để task khác chạy chủ yếu tại đâu?
A. Tại await khi awaitable có thể tạm dừng
B. Tại mỗi lần thay đổi một biến cục bộ thường
C. Tại mỗi phép toán số nguyên trong vòng lặp
D. Tại mọi dòng code do interpreter đi qua
Đáp án đúng: A

Coroutine gọi time.sleep(3) khi đang phục vụ nhiều socket async; tác động nào có thể xảy ra?
A. time.sleep tự biến thành asyncio.sleep khi ở async
B. Event loop bị chặn trong thời gian sleep đồng bộ
C. Các awaitable khác được chạy trên process riêng
D. time.sleep tự kích hoạt TaskGroup cho mọi task
Đáp án đúng: B

Ứng dụng asyncio phải gọi hàm đọc file đồng bộ có thể chặn lâu; API nào chuyển blocking I/O sang thread?
A. Dùng asyncio.to_thread cho hàm đồng bộ
B. Dùng create_task cho hàm đồng bộ
C. Dùng asyncio.Lock để chạy hàm ở thread khác
D. Dùng asyncio.sleep bọc quanh lời gọi đồng bộ
Đáp án đúng: A

Có 200 coroutine tải dữ liệu nhưng upstream chỉ nhận mười request đồng thời; cách nào giới hạn tại điểm gọi API?
A. Dùng asyncio.Event với mười giá trị trạng thái
B. Dùng asyncio.Queue không giới hạn làm permit
C. Dùng asyncio.Future với mười lần await
D. Dùng asyncio.Semaphore(10) bao quanh lời gọi
Đáp án đúng: D

Nhiều coroutine trong cùng một event loop cập nhật cache qua chuỗi await; loại khóa nào phù hợp?
A. Dùng asyncio.Lock để bảo vệ critical section
B. Dùng threading.Lock giữ xuyên mọi await của cache
C. Dùng multiprocessing.Lock cho mọi coroutine
D. Dùng concurrent.futures.Future làm mutex
Đáp án đúng: A

Asyncio producer-consumer dùng asyncio.Queue, OS thread ngoài event loop gọi put_nowait trực tiếp; điều gì cần lưu ý?
A. asyncio.Queue luôn đồng bộ mọi OS thread
B. asyncio.Queue tự chuyển mọi lời gọi qua process
C. asyncio.Queue không được thiết kế thread-safe
D. asyncio.Queue tự tạo một loop mới cho thread
Đáp án đúng: C

Tạo coroutine bằng asyncio.create_task nhưng không quản lý task hoặc nơi nhận exception; rủi ro chính là gì?
A. create_task luôn chờ tác vụ xong trước khi trả
B. create_task tự buộc tác vụ chạy ở process mới
C. create_task tự bảo đảm retry khi task bị lỗi
D. Khó quản lý vòng đời và theo dõi lỗi task
Đáp án đúng: D

Trong asyncio.TaskGroup, một task ném lỗi thông thường không phải cancellation; nhóm xử lý các sibling chưa xong thế nào?
A. Hủy sibling và tập hợp lỗi khi thoát
B. Bỏ qua lỗi và giữ mọi sibling chạy vô hạn
C. Chỉ chờ task lỗi, không hủy sibling
D. Chuyển sibling sang thread pool để tiếp tục
Đáp án đúng: A

Với asyncio.gather mặc định có ba awaitable, một cái ném exception; nhận định nào đúng về task còn lại?
A. Exception làm mọi task khác luôn bị hủy ngay
B. Exception truyền ra, task khác không tự bị hủy
C. Exception tự chuyển task còn lại sang process pool
D. Exception bị gather bỏ qua nếu không đặt timeout
Đáp án đúng: B

Dùng asyncio.wait_for(task, timeout), khi hết hạn mà task chưa xong thường xảy ra điều gì?
A. wait_for chỉ ngừng chờ, không yêu cầu hủy task
B. wait_for tự chuyển task sang thread trước timeout
C. wait_for đánh dấu Future thành công khi quá hạn
D. wait_for yêu cầu hủy awaitable rồi báo timeout
Đáp án đúng: D

Coroutine gọi await asyncio.shield(inner_task) và chính coroutine ngoài bị cancel; điều gì có thể xảy ra?
A. Inner task luôn bị hủy trước khi outer nhận hủy
B. Inner task vẫn chạy khi outer bị cancel
C. Inner task luôn chạy xong trước khi outer thoát
D. Inner task tự chuyển thành process độc lập
Đáp án đúng: B

Worker asyncio nhận CancelledError khi đang giữ resource; cách nào bảo đảm nhả resource lúc thoát?
A. Dùng except Exception rồi bỏ qua mọi lỗi
B. Chỉ giữ biến resource trong một dict toàn cục
C. Dùng try/finally cho cleanup khi hủy
D. Chỉ đăng ký cleanup sau khi task hoàn thành
Đáp án đúng: C

Coroutine có vòng tính CPU dài không await, người dùng gọi task.cancel(); vì sao hủy có thể không kịp?
A. cancel luôn dừng CPU instruction tức thì
B. Task thiếu await để tiếp nhận yêu cầu hủy
C. cancel tự giết process đang chạy coroutine
D. TaskGroup tự thêm await sau mỗi phép toán
Đáp án đúng: B

Ứng dụng async cần deadline cho toàn khối gồm nhiều await thay vì từng lời gọi; cơ chế nào phù hợp?
A. Dùng threading.Timer để buộc coroutine trả về
B. Dùng queue.Queue timeout cho các await liên tiếp
C. Dùng asyncio.timeout cho cả khối await
D. Dùng ProcessPoolExecutor cho từng await
Đáp án đúng: C

Thread pool đang đóng và Future.cancel() được gọi với tác vụ đã chạy; hành vi nào chính xác?
A. cancel không dừng tác vụ đang thực thi
B. cancel lập tức giết thread đang chạy việc
C. cancel tự hoàn nguyên mọi side effect đã xảy ra
D. cancel buộc hàm trả kết quả mặc định None
Đáp án đúng: A

Dịch vụ có producer và consumer rồi shutdown; việc nào giúp tránh mất job hoặc worker bị treo?
A. Ngừng nhận, drain queue rồi đóng worker
B. Hủy ngay các thread dù còn job chưa hoàn thành
C. Đóng queue trước rồi bỏ mọi task_done còn thiếu
D. Chỉ chờ GC giải phóng các worker thread
Đáp án đúng: A

Khi đánh giá tối ưu đồng thời, thời gian trung bình giảm nhưng p99 và RAM tăng; tiêu chí nào phù hợp?
A. Chỉ chọn cấu hình có số lượng thread cao nhất
B. Chỉ đo thời gian task đầu tiên của một lần chạy
C. Chỉ so số dòng code của hai cách điều phối
D. Đo throughput, p99 và chi phí tài nguyên
Đáp án đúng: D

Semaphore giới hạn mười request đồng thời nhưng upstream vẫn trả 429 theo request/giây; kết luận nào đúng?
A. Semaphore(10) luôn bảo đảm tối đa 10 request/giây
B. Concurrency không đồng nghĩa rate limit
C. 429 chỉ có thể do tất cả request cùng timeout
D. Giới hạn request/giây tự thay cho retry budget
Đáp án đúng: B
