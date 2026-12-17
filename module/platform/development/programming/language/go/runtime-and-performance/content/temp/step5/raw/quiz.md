Trong mô hình G-M-P, P có vai trò chính nào?
A. Năng lực thực thi mã Go do scheduler quản lý
B. Một luồng OS đang thực hiện lời gọi hệ thống
C. Bộ theo dõi kết nối I/O của runtime
D. Goroutine đã sẵn sàng trong run queue
Đáp án đúng: A

Trong mô hình G-M-P, thành phần M biểu diễn điều gì?
A. Một luồng hệ điều hành có thể chạy goroutine
B. Một context dùng để ghi nhận GC roots
C. Một goroutine trong trạng thái chờ thực thi
D. Một processor logic quản lý run queue
Đáp án đúng: A

Trong scheduler Go, ký hiệu G mô tả điều gì?
A. Một bộ quản lý network readiness events
B. Một luồng hệ điều hành hiện đang chạy
C. Goroutine cùng trạng thái và stack thực thi
D. Một P được cấp quyền thực hiện mã Go
Đáp án đúng: C

GOMAXPROCS chủ yếu điều chỉnh giới hạn nào?
A. Tổng số goroutine được phép tạo trong process
B. Trần cứng cho bộ nhớ heap được cấp phát
C. Tổng số OS threads tồn tại trong toàn bộ runtime
D. Số P có thể thực thi Go code đồng thời
Đáp án đúng: D

Khi goroutine chờ nhận trên channel trống, runtime xử lý thế nào?
A. Giữ CPU bận lặp tới khi sender có dữ liệu
B. Cho goroutine chờ đến khi có sự kiện phù hợp
C. Tự tạo thêm buffer cho channel chưa có giá trị
D. Buộc OS thread và P cùng đứng chờ
Đáp án đúng: B

Khi một goroutine vào syscall chặn dài, P có thể được sử dụng ra sao?
A. Đứng chờ cùng M tới khi syscall kết thúc
B. Bị hủy vĩnh viễn khỏi bộ lập lịch Go
C. Được chuyển thành một goroutine riêng
D. Nhường cho M khác để chạy thêm mã Go
Đáp án đúng: D

Vai trò của network poller trong runtime Go là gì?
A. Sắp xếp mọi callback mạng theo một P cố định
B. Đánh thức goroutine khi I/O sẵn sàng xử lý
C. Tạo OS thread riêng cho mỗi kết nối TCP
D. Giữ tất cả socket luôn ở chế độ blocking
Đáp án đúng: B

Gọi runtime.Gosched() tác động thế nào lên goroutine hiện tại?
A. Khóa goroutine vào thread OS hiện tại đến khi xong
B. Hủy goroutine và giải phóng tài nguyên của nó
C. Nhường lượt chạy để scheduler có thể chọn G khác
D. Tăng GOMAXPROCS thêm một giá trị không đổi
Đáp án đúng: C

Một CPU loop dài được runtime preempt để đạt mục tiêu gì?
A. Đảm bảo mọi phép cộng được tính trên GPU
B. Chia một vòng lặp thành nhiều hàm chạy đồng thời
C. Cho các goroutine khác có cơ hội được lập lịch
D. Tự động giảm số P để tiết kiệm tài nguyên
Đáp án đúng: C

Một goroutine nhận channel vô hạn mà không còn sender; vấn đề gì có thể xảy ra?
A. GC tự dừng goroutine khi nguồn đã ngừng gửi
B. Goroutine và các tham chiếu của nó bị giữ lâu
C. Channel được đóng tự động khi không còn sender
D. Scheduler đưa G sang runnable sau một lần timeout
Đáp án đúng: B

Khi context bị cancel, goroutine có trách nhiệm gì?
A. Chờ GC tự hủy stack sau lần thu gom kế tiếp
B. Quan sát tín hiệu hủy và thoát một cách hợp tác
C. Giữ nguyên xử lý vì cancel chỉ ảnh hưởng parent
D. Tự tăng số P để hoàn thành công việc nhanh hơn
Đáp án đúng: B

Buffered channel đã đầy và có send thông thường thì xảy ra gì?
A. Lệnh gửi chờ cho tới khi có chỗ trống
B. Phần tử cũ nhất bị ghi đè theo mặc định
C. Channel tăng thêm capacity khi có một sender mới
D. Gửi thành công nhưng dữ liệu mới bị bỏ qua
Đáp án đúng: A

Muốn hạn chế công việc chờ trong một pipeline, nên dùng cơ chế nào?
A. Tăng mãi kích thước buffer cho đến khi hết RAM
B. Một goroutine mới cho mỗi item mà không đặt giới hạn
C. Để GC tự bỏ các công việc chưa được thực hiện
D. Queue có giới hạn dung lượng và tạo backpressure
Đáp án đúng: D

Hai goroutine khóa mutex theo thứ tự đảo nhau có nguy cơ nào?
A. Hàng đợi run queue sẽ tự loại bỏ cả hai G
B. Data race được GC giải quyết bằng stop-the-world
C. Deadlock do vòng đợi tài nguyên giữa hai khóa
D. Tăng tốc do mutex đổi thành reader-writer lock
Đáp án đúng: C

sync.WaitGroup giải quyết vấn đề đồng bộ nào?
A. Buộc hủy toàn bộ task khi một lỗi xuất hiện
B. Chờ những công việc đã đăng ký báo hoàn tất
C. Tự truyền giá trị trả về từ mỗi goroutine con
D. Ngăn race trên bất kỳ biến global trong process
Đáp án đúng: B

Khi nhiều goroutine ghi map thông thường, lựa chọn nào an toàn?
A. Tăng GOMAXPROCS để tránh mọi xung đột ghi
B. Để GC tự đặt lock quanh mỗi lần map ghi
C. Đọc lại map nhiều lần để xác nhận đúng
D. Khóa phù hợp hoặc cấu trúc truy cập đồng thời
Đáp án đúng: D

Kết quả của escape analysis được dùng chủ yếu để quyết định gì?
A. Goroutine nào được ưu tiên lấy P trong scheduler
B. Giá trị nào phải được bố trí ở heap hay stack
C. Socket nào cần đóng trước khi trả response
D. Hàm nào được gọi khi một context bị cancel
Đáp án đúng: B

Muốn xem nhận định về escape của compiler, dùng tùy chọn nào?
A. go test -race để hiện các giá trị được box
B. go build -gcflags=-m để in thông báo phân tích
C. go tool trace -gc để hiển thị escape graph
D. go mod tidy -debug để in lịch sử cấp phát
Đáp án đúng: B

Trả con trỏ tới biến local trong Go có hợp lệ về lifetime không?
A. Không, Go cấm cú pháp lấy địa chỉ biến local
B. Không, mọi biến local luôn chết khi hàm return
C. Có, vì stack frame sẽ vĩnh viễn không đổi
D. Có, compiler bảo đảm bố trí phù hợp khi con trỏ escape
Đáp án đúng: D

Chuyển int sang interface{} có luôn phát sinh heap allocation?
A. Không, interface không chứa được kiểu số nguyên
B. Có, vì runtime phải tạo một goroutine mới
C. Không, còn phụ thuộc escape và quyết định tối ưu
D. Có, mọi giá trị interface đều phải nằm trên heap
Đáp án đúng: C

Stack goroutine thường có đặc tính nào trong Go?
A. Có thể lớn lên từ kích thước ban đầu nhỏ
B. Được chia sẻ đồng thời bởi mọi G cùng một P
C. Không lưu các local variables trong lời gọi hàm
D. Được cấp cố định theo kích thước thread của OS
Đáp án đúng: A

Khi append vượt capacity của slice, tác động có thể là gì?
A. Slice kết quả dùng một backing array mới
B. GC lập tức hủy toàn bộ slice trước đó
C. Capacity được giữ nguyên và append thất bại
D. Dữ liệu cũ bị xóa ngay dù còn tham chiếu
Đáp án đúng: A

Vì sao preallocate capacity có thể cải thiện append loop?
A. Thay thế GC bằng bộ đếm tham chiếu trên slice
B. Giảm số lần tăng backing array và sao chép dữ liệu
C. Tự động cấp một OS thread riêng cho vòng lặp
D. Bỏ qua toàn bộ phép kiểm tra biên khi truy cập phần tử
Đáp án đúng: B

sync.Pool có bảo đảm object Put sẽ còn cho lần Get sau không?
A. Không, vì Pool.Get luôn tạo object mới hoàn toàn
B. Có, trừ khi người dùng gọi Pool.Clear trực tiếp
C. Có, mọi giá trị Put đều sống đến khi process thoát
D. Không, runtime được phép loại bỏ phần tử của pool
Đáp án đúng: D

Với vùng []byte đã thuê từ pool, khi nào có thể trả lại?
A. Khi lượt read đầu tiên hoàn thành dù còn callback
B. Ngay khi nhìn thấy biến slice không còn được gán
C. Khi tất cả consumer đã dùng xong backing buffer
D. Ngay sau khi đã gửi pointer sang goroutine khác
Đáp án đúng: C

Bộ thu gom rác Go dùng hướng tiếp cận nào chủ yếu?
A. Di chuyển toàn bộ object về stack sau mỗi request
B. Truy dấu các object sống để thu hồi dữ liệu không còn
C. Hủy object ngay lúc con trỏ rời khỏi scope
D. Đếm số reference ngay sau mọi phép gán vào biến
Đáp án đúng: B

GC roots trong Go đóng vai trò gì đối với quá trình đánh dấu?
A. Danh sách socket đang chờ network poller
B. Danh sách mọi function có thể gọi panic
C. Bản đồ những file descriptor còn cần mở
D. Điểm bắt đầu để tìm graph đối tượng reachable
Đáp án đúng: D

Giảm GOGC thường đem lại trade-off nào?
A. GC thường xuyên hơn để giữ mục tiêu heap nhỏ hơn
B. GOMAXPROCS tự điều chỉnh tăng khi GOGC giảm
C. Số goroutine hợp lệ giảm theo cùng một tỷ lệ
D. GC ít hơn vì heap được phép tăng lớn hơn
Đáp án đúng: A

Tăng GOGC khi không bị memory limit chi phối thường dẫn đến gì?
A. Buộc mọi object mới phải dùng native malloc
B. Tự chuyển object sống thành stack allocations
C. Giảm số lần GC đổi lấy mục tiêu heap lớn hơn
D. Tăng số lần GC và giảm mức dùng heap tối đa
Đáp án đúng: C

GOMEMLIMIT có ý nghĩa kỹ thuật nào?
A. Mức tối đa số thread hệ điều hành được tạo
B. Trần số byte dành riêng cho stack của mỗi G
C. Giới hạn cứng toàn bộ RSS và kernel memory
D. Một giới hạn mềm đối với bộ nhớ Go quản lý
Đáp án đúng: D

Muốn xem tóm tắt hoạt động GC ở stderr, dùng thiết lập nào?
A. GODEBUG=inittrace=1 để in GC heap graph
B. GODEBUG=panicnil=1 để in mọi GC pause
C. GODEBUG=schedtrace=1 để in lịch sử malloc
D. GODEBUG=gctrace=1 khi thu thập dữ liệu
Đáp án đúng: D

Heap inuse_space khác alloc_space ở khía cạnh nào?
A. Số P đang chạy so với tổng số G đã tạo
B. Byte còn sống so với tổng byte đã được cấp phát
C. Bộ nhớ stack so với bộ nhớ socket kernel
D. CPU time hiện tại so với toàn bộ thời gian chờ I/O
Đáp án đúng: B

CPU profile của Go chủ yếu đo loại chi phí nào?
A. Thời gian mọi G chờ channel dù chưa bật block profile
B. Mẫu thời gian CPU gắn với các call stacks thực thi
C. Từng lần malloc cùng địa chỉ byte trong heap runtime
D. Tổng byte object đang còn reachable tại một thời điểm
Đáp án đúng: B

Khi endpoint chậm do network nhưng CPU profile ít mẫu, nên hiểu sao?
A. GC chắc chắn không chạy trong lúc request đang chờ
B. Compiler sẽ JIT lại toàn bộ Go code ở mỗi request
C. Độ trễ có thể nằm ở thời gian chờ I/O nhiều hơn
D. CPU chắc chắn đã bị dùng hết trên mọi core vật lý
Đáp án đúng: C

Muốn tìm đường code giữ nhiều byte heap còn sống, chọn profile nào?
A. Heap profile với tiêu chí inuse_space
B. CPU profile với tiêu chí total samples
C. Block profile với tiêu chí wait time
D. Mutex profile với tiêu chí lock delay
Đáp án đúng: A

Block profile giúp phân tích loại vấn đề nào?
A. Dung lượng heap chỉ riêng đối tượng còn sống
B. Các file source gây tăng thời gian go build
C. Thời gian G bị chặn ở các thao tác đồng bộ
D. Số lệnh máy được JIT biên dịch vào startup
Đáp án đúng: C

Để thu thập block profile, chương trình thường cần làm gì?
A. Đặt runtime.LockOSThread cho mọi goroutine đang chờ
B. Tăng runtime.GOMAXPROCS ngay trước mỗi blocking call
C. Dùng runtime.GC để kích hoạt bộ lấy mẫu network
D. Bật runtime.SetBlockProfileRate với mức sampling
Đáp án đúng: D

Mutex profile chủ yếu hữu ích khi kiểm tra điều gì?
A. Mức contention và thời gian chờ tranh chấp lock
B. Độ trễ của disk I/O trong tất cả request
C. Tổng byte do các object tạm thời cấp phát
D. Thứ tự gọi các init functions trước main
Đáp án đúng: A

Muốn bật lấy mẫu mutex contention, dùng API nào?
A. runtime.MemStats đặt thời gian timeout cho mutex
B. runtime.SetBlockProfileRate đặt dung lượng buffer
C. runtime.SetMutexProfileFraction đặt tỉ lệ lấy mẫu
D. runtime.LockOSThread đặt lịch sử mutex usage
Đáp án đúng: C

Goroutine profile thường giúp phát hiện hiện tượng nào?
A. Hàm nào dùng nhiều CPU nhưng không bao giờ bị block
B. Thời điểm compiler dùng inline trong vòng lặp
C. Loại object nào được cấp phát trên heap nhiều byte
D. Nhiều goroutine có stack chờ giống nhau và bị giữ lại
Đáp án đúng: D

Trong pprof, flat được hiểu khác cum ở điểm nào?
A. Flat đo tổng heap, cum đo tổng goroutine đang chạy
B. Flat đo p95, cum đo trung bình response latency
C. Flat đếm số mutex, cum đếm số P của scheduler
D. Flat quy chi phí trực tiếp, cum gồm cả hàm con
Đáp án đúng: D

Khi bật net/http/pprof ở production, yêu cầu quan trọng là gì?
A. Cho phép công khai vì profile không có dữ liệu ứng dụng
B. Ghi CPU profile liên tục không giới hạn thời gian
C. Giới hạn quyền truy cập tới những profile nhạy cảm
D. Tắt mọi biện pháp xác thực cho endpoint debugging
Đáp án đúng: C

Lệnh go test -bench=. -benchmem cung cấp thông tin nào?
A. Số lỗi compiler không liên quan đến dữ liệu benchmark
B. Thời gian benchmark cùng bytes và allocations mỗi op
C. Chỉ thời gian chờ mutex của một test case đang chạy
D. Chỉ kích thước binary được tạo từ bước go build
Đáp án đúng: B

Trong Go execution trace, nên tìm tín hiệu nào cho scheduler bottleneck?
A. Số instruction mã máy được tạo bởi linker
B. Trạng thái chạy, block và wake-up của goroutine
C. Danh sách toàn bộ object trên heap với địa chỉ byte
D. Kiểu dữ liệu của từng biến local trong mọi hàm
Đáp án đúng: B

User task và region trong runtime/trace mang lại lợi ích nào?
A. Liên kết dấu mốc runtime với một bước nghiệp vụ
B. Bắt tất cả task chạy tuần tự trên một OS thread
C. Tự động tăng GOMAXPROCS cho riêng từng task
D. Bảo đảm vùng code không bao giờ được GC tạm dừng
Đáp án đúng: A

Khi số goroutine tăng đều và p99 cũng tăng, nên điều tra thế nào?
A. Tự kết luận CPU thiếu core mà không cần profile
B. Chuyển mọi channel thành map để giảm số G
C. Thay tất cả mutex bằng busy spin trong hot path
D. Xem stack chờ và xác định nguồn goroutine không dừng
Đáp án đúng: D

Một service tạo vô hạn goroutine để chờ backend đang chậm sẽ gặp gì?
A. Mọi request tự động tăng thông lượng vô hạn
B. Network poller tăng tốc backend thay cho ứng dụng
C. Tài nguyên và các công việc đang chờ bị tích tụ
D. GC bỏ qua mọi stack của goroutine đang chờ
Đáp án đúng: C

b.ResetTimer trong benchmark giúp đạt mục đích gì?
A. Loại thời gian chuẩn bị khỏi đoạn code được tính giờ
B. Khởi chạy lại toàn bộ ứng dụng sau từng benchmark op
C. Tắt tất cả CPU sampling của Go trước khi đo
D. Đặt b.N luôn bằng một cho mọi vòng lặp benchmark
Đáp án đúng: A

Vì sao benchmark bỏ qua kết quả tính toán có thể sai lệch?
A. CPU profiler sẽ buộc runtime đổi cách chạy hàm
B. GC luôn chuyển toàn bộ kết quả vào vùng memory pool
C. Compiler có thể tối ưu bỏ phần việc cần đo
D. Scheduler tự tăng số goroutine cho mỗi lần gọi
Đáp án đúng: C

Để phân biệt cải thiện thật với nhiễu đo benchmark, nên làm gì?
A. Buộc GC chạy trước mỗi lệnh trong vòng lặp
B. Chỉ chạy một lần với GOMAXPROCS lớn nhất có thể
C. Chỉ chọn input đơn giản và luôn lặp lại y hệt
D. Đo nhiều lượt ở điều kiện tải và máy tương tự nhau
Đáp án đúng: D

Khi biết trước số phần tử kết quả của slice, tối ưu nào đáng kiểm tra?
A. Đặt capacity trước để giảm nhiều lần cấp phát lại
B. Thay slice bằng map dù bài toán đòi thứ tự ổn định
C. Đặt GOGC thấp để tăng tốc mọi append trong loop
D. Bật mutex profiling để tránh reallocation
Đáp án đúng: A

Trả buffer []byte về pool khi một task khác còn dùng gây ra gì?
A. Race hoặc dữ liệu bị ghi đè do cùng backing buffer
B. GC tự tạo bản copy cho task còn đang đọc dữ liệu
C. Compiler luôn bắt lỗi và từ chối build chương trình
D. Scheduler tạm dừng task tới khi buffer rảnh
Đáp án đúng: A

Khi nào sync.Map có thể hợp lý thay cho map với mutex?
A. Cần duy trì thứ tự các key khi range qua map
B. Nhiều lượt đọc hoặc các tập key ít bị cập nhật trùng
C. Cần transaction nguyên tử trên nhiều key cùng lúc
D. Cần comparator tùy chỉnh để tự sắp xếp giá trị
Đáp án đúng: B

Muốn giảm tracing overhead trên endpoint nóng, biện pháp nào hợp lý?
A. Lấy mẫu có kiểm soát và giữ tín hiệu quan trọng
B. Bật CPU profiling liên tục trên từng goroutine
C. Ghi thêm log đồng bộ cho mỗi lần xử lý message
D. Xóa toàn bộ metric latency khỏi môi trường production
Đáp án đúng: A

Sau tối ưu, CPU giảm nhưng error rate tăng; tiêu chí nào phải xét?
A. Chỉ nhìn allocations/op vì lỗi không liên quan hiệu năng
B. Đúng chức năng và số liệu vận hành trước quyết định phát hành
C. Chỉ nhìn throughput vì CPU là bottleneck ban đầu
D. Chỉ tăng GOMAXPROCS để error rate tự giảm
Đáp án đúng: B

Nếu allocations/op giảm nhưng p99 latency tăng, kết luận nào phù hợp?
A. Không đạt mục tiêu khi ưu tiên độ trễ đuôi của request
B. Không cần đo contention vì ít object đã được cấp phát
C. Đã đạt mọi yêu cầu vì GC chắc chắn chạy ít hơn
D. Chỉ phải tăng b.N để p99 lập tức được cải thiện
Đáp án đúng: A

Vì sao runtime.KeepAlive hữu ích ở ranh giới gọi native?
A. Buộc native memory tự giải phóng ngay sau lời gọi
B. Làm thay đổi GOMAXPROCS trong khoảng dùng pointer
C. Giữ object reachable tới vị trí được chỉ định trong hàm
D. Khóa mọi goroutine khác cho tới khi native trả về
Đáp án đúng: C

Thiết lập GODEBUG nào thường được dùng để xem scheduler theo chu kỳ?
A. gctrace dùng để hiển thị network polling từng G
B. inittrace dùng để xem hàng đợi runnable của P
C. panicnil dùng để hiển thị syscall bị blocking
D. schedtrace đặt khoảng thời gian lấy mẫu bằng mili giây
Đáp án đúng: D

Một Goroutine profile có thể giúp nhận ra tình huống nào sau đây?
A. Một CPU function dùng nhiều cache misses trên chip
B. Một string allocation bị compiler loại bỏ khi build
C. Nhiều stack bị giữ tại cùng thao tác nhận channel
D. Một interface method được inline khi CPU đang rảnh
Đáp án đúng: C

Khi muốn so sánh profile trước và sau thay đổi, yêu cầu nào là quan trọng?
A. Dùng tải và môi trường tương đương cho hai lần thu mẫu
B. Chỉ lưu lại các hàm có tên dài nhất trong profile
C. Tăng gấp đôi request ở phiên bản mới để rõ sự khác biệt
D. Dùng CPU profile cho bản cũ và heap profile cho bản mới
Đáp án đúng: A
