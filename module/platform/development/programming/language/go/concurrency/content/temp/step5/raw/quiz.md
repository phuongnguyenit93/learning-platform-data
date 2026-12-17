Lệnh go handle() được gọi trong main nhưng main trả về ngay; điều gì có thể xảy ra?
A. Go tự đợi handle hoàn tất trước lúc thoát.
B. Handle luôn bắt đầu trước return của main.
C. Scheduler tự giữ main sống tới lúc handle xong.
D. Process kết thúc khi handle chưa chạy xong.
Đáp án đúng: D

Ở biểu thức go process(load()), hàm load() được đánh giá ở đâu?
A. load() chỉ chạy sau khi goroutine mới khởi động.
B. load() chạy sau khi process hoàn tất kết quả.
C. load() luôn chạy trên luồng hệ điều hành mới.
D. load() chạy trong goroutine gọi biểu thức go.
Đáp án đúng: D

Ba goroutine độc lập cùng ghi log; điều gì được bảo đảm về thứ tự?
A. Không bảo đảm thứ tự hoàn tất giữa chúng.
B. Chạy theo thứ tự tạo bởi các lệnh go.
C. Goroutine có ID nhỏ luôn ghi log trước.
D. Thứ tự luôn giống thứ tự trong source code.
Đáp án đúng: A

Một goroutine ghi counter còn goroutine khác đọc mà không đồng bộ; vấn đề nào?
A. Deadlock vì cả hai cùng dùng biến số.
B. Giá trị tự đồng bộ tức thì giữa CPU.
C. Compiler tự chèn Mutex cho biến số.
D. Data race trên các truy cập xung đột.
Đáp án đúng: D

Một goroutine chờ đọc channel không còn ai gửi, chương trình còn chạy; rủi ro gì?
A. Runtime tự close channel khi thiếu sender.
B. Runtime tự gửi zero value sau timeout.
C. Goroutine tự bị hủy khi không dùng CPU.
D. Goroutine có thể kẹt mãi ở thao tác nhận.
Đáp án đúng: D

recover được gọi trực tiếp bên ngoài deferred function khi đang chạy bình thường; giá trị gì?
A. Luôn trả panic mới nhất của toàn process.
B. Tự hủy các goroutine con đang còn sống.
C. Thường trả nil ở tình huống không phù hợp.
D. Luôn trả error từ lời gọi function trước.
Đáp án đúng: C

Muốn ID riêng cho từng goroutine khi tạo tác vụ, cách nào rõ ràng?
A. Dùng một biến global chứa ID mới nhất.
B. Truyền ID dưới dạng đối số hàm chạy go.
C. Cho mọi goroutine giữ con trỏ biến chung.
D. Đổi tất cả ID thành biến được chia sẻ.
Đáp án đúng: B

Main cần biết mọi tác vụ song song đã hoàn tất trước khi thoát; dùng gì?
A. runtime.Gosched tự đợi mọi tác vụ xong.
B. sync.WaitGroup theo dõi số tác vụ hoàn tất.
C. context.Background tự đợi các goroutine.
D. GOMAXPROCS tự đợi trước khi main thoát.
Đáp án đúng: B

Hai goroutine xen kẽ công việc trên máy một lõi; nhận định nào đúng?
A. Parallelism chính là xen kẽ trên một lõi.
B. Concurrency chỉ có trên máy đa bộ xử lý.
C. Goroutine không thể xen kẽ trên một lõi.
D. Concurrency không bắt buộc có parallelism.
Đáp án đúng: D

Channel make(chan int, 2) rỗng, cùng goroutine gửi hai lần; điều gì đúng?
A. Hai lệnh gửi có thể xong trước khi nhận.
B. Lệnh gửi đầu luôn phải đợi receiver.
C. Lệnh gửi thứ hai tự đóng channel.
D. Gửi trên channel buffered vẫn luôn chờ nhận.
Đáp án đúng: A

Channel capacity 1 đang chứa một item, sender gửi thêm; điều gì thường xảy ra?
A. Giá trị cũ tự bị ghi đè bằng giá trị mới.
B. Sender bị chặn khi buffer đầy chưa ai nhận.
C. Gửi trên buffered channel không bao giờ chặn.
D. Lệnh gửi trả error thay vì chờ receiver.
Đáp án đúng: B

Một biến chan int có giá trị nil, thao tác gửi trên đó sẽ thế nào?
A. Lệnh gửi luôn panic ngay như channel đã close.
B. Lệnh gửi tự tạo buffer capacity bằng một.
C. Lệnh gửi tự rơi vào nhánh default ngoài select.
D. Lệnh gửi bị chặn nếu channel vẫn nil.
Đáp án đúng: D

Một goroutine chỉ nhận từ nil channel ngoài select; hành vi gì?
A. Lệnh nhận trả zero và cờ ok là false.
B. Lệnh nhận bị chặn vô hạn nếu vẫn nil.
C. Lệnh nhận gây panic ngay lập tức.
D. Lệnh nhận tự make channel để hoạt động.
Đáp án đúng: B

Nhận v, ok := <-ch từ channel int đã đóng và buffer rỗng; kết quả nào?
A. v bằng 0 và ok bằng true.
B. v giữ giá trị cũ và ok bằng true.
C. v nhận nil và ok bằng false.
D. v bằng 0 và ok bằng false.
Đáp án đúng: D

Gửi vào channel đã close sẽ có kết quả nào?
A. Lệnh gửi trả false cho bên gửi.
B. Lệnh gửi đợi tới khi channel mở lại.
C. Lệnh gửi gây panic khi thực thi.
D. Lệnh gửi tự tạo channel mới thay thế.
Đáp án đúng: C

Một channel đã close lại bị gọi close lần nữa; kết quả gì?
A. Lệnh close lần sau gây panic.
B. Close lần sau luôn im lặng thành công.
C. Channel tự mở lại để đóng lần nữa.
D. Chỉ channel không buffer mới gây lỗi.
Đáp án đúng: A

Gọi close với giá trị channel nil có hành vi nào?
A. Chặn tới khi có một receiver xuất hiện.
B. Gây panic thay vì đóng channel hợp lệ.
C. Trả bool false cho caller xử lý.
D. Tự khởi tạo channel rồi đóng luôn.
Đáp án đúng: B

Tham số hàm có kiểu <-chan int; thao tác nào bị cấm?
A. Không được gửi qua channel chỉ nhận.
B. Không được nhận từ channel chỉ nhận.
C. Không được range trên channel chỉ nhận.
D. Không được đọc giá trị sau khi close.
Đáp án đúng: A

Tham số hàm có kiểu chan<- Job; điều gì bị compiler từ chối?
A. Thao tác gửi trên channel chỉ gửi.
B. Thao tác nhận trên channel chỉ gửi.
C. Đọc capacity của channel chỉ gửi.
D. Đưa giá trị Job vào channel chỉ gửi.
Đáp án đúng: B

Worker close jobs trong khi producer khác còn có thể send; nguy cơ gì?
A. Producer tự nhận bool false từ phép send.
B. Các producer tự chuyển sang nil channel.
C. Producer gửi sau close có thể bị panic.
D. Runtime tự mở lại jobs khi có sender khác.
Đáp án đúng: C

Một goroutine thực thi select {} không có case nào; điều gì xảy ra?
A. Goroutine tự return như default rỗng.
B. Goroutine bị chặn mãi tại select rỗng.
C. Goroutine chạy vòng lặp nhường CPU.
D. Goroutine tự phát tín hiệu hủy cho caller.
Đáp án đúng: B

Một worker lặp select có default và không nghỉ khi chưa có việc; vấn đề nào?
A. Worker tự ngủ chờ tín hiệu từ scheduler.
B. Busy loop có thể tiêu tốn nhiều CPU.
C. Default tự thêm time.Sleep khi rỗng.
D. Runtime tự chặn worker đến khi queue có job.
Đáp án đúng: B

Muốn thử gửi job vào queue và từ chối ngay nếu buffer đầy; cấu trúc nào?
A. select có send case và default case.
B. for range queue để thử thêm job mới.
C. close(queue) khi thấy queue đang đầy.
D. Dùng len(queue) làm khóa đồng bộ tuyệt đối.
Đáp án đúng: A

Một channel int có thể gửi 0 hợp lệ, receiver cần biết kênh đã đóng; làm sao?
A. So giá trị nhận với 0 để xác định close.
B. Dùng phép nhận hai giá trị với cờ ok.
C. Đọc len bằng 0 để xác định close.
D. Kiểm tra cap bằng 0 để xác định close.
Đáp án đúng: B

20 goroutine cùng thực hiện counter++ trên biến int chung; rủi ro nào?
A. Có thể mất cập nhật do tăng không atomic.
B. Mọi phép tăng được scheduler serialize.
C. Mỗi goroutine tự tăng trên bản sao riêng.
D. Go runtime tự tạo GIL cho biến chia sẻ.
Đáp án đúng: A

Các trường amount và reserved phải cập nhật cùng một bất biến; công cụ nào phù hợp?
A. atomic.AddInt64 bảo vệ cả nhóm dữ liệu.
B. runtime.Gosched thay thế lock cho nhóm.
C. sync.WaitGroup thay thế lock cho nhóm.
D. sync.Mutex bảo vệ toàn bộ nhóm dữ liệu.
Đáp án đúng: D

WaitGroup.Add(1) rồi worker gọi Done hai lần; điều gì có thể xảy ra?
A. Done dư được bỏ qua mà không cảnh báo.
B. Counter xuống âm làm WaitGroup panic.
C. WaitGroup tự cộng thêm một để bù.
D. Done dư chỉ ảnh hưởng hiệu suất nhẹ.
Đáp án đúng: B

Muốn hủy worker khi xuất hiện lỗi nhưng đang chỉ dùng WaitGroup; điểm thiếu?
A. WaitGroup tự đóng tất cả channel đang dùng.
B. WaitGroup tự truyền error tới mọi worker.
C. WaitGroup chỉ chờ kết thúc, không gửi hủy.
D. WaitGroup luôn có timeout cho mỗi worker.
Đáp án đúng: C

Cần đếm số lần gọi hàm từ nhiều goroutine, chỉ một biến độc lập; giải pháp nào?
A. atomic.AddInt64 cho bộ đếm dùng chung.
B. sync.WaitGroup.Add cho counter thống kê.
C. context.WithCancel để tăng số lần gọi.
D. runtime.Gosched trước mỗi counter++.
Đáp án đúng: A

Một cờ bool được đọc ghi từ nhiều goroutine; công cụ nào phù hợp?
A. bool thường không bao giờ cần đồng bộ.
B. context.WithValue thay cho thao tác Store.
C. atomic.Bool với Store và Load cho cờ.
D. WaitGroup.Wait trả giá trị bool mới.
Đáp án đúng: C

Một bước khởi tạo config chỉ được thực hiện một lần với nhiều caller; dùng gì?
A. sync.Once.Do cho lần khởi tạo đầu.
B. sync.WaitGroup.Wait cho lần khởi tạo đầu.
C. runtime.Gosched cho lần khởi tạo đầu.
D. context.WithCancel cho lần khởi tạo đầu.
Đáp án đúng: A

Một sender và receiver trao đổi trên channel; quan hệ memory nào liên quan?
A. Channel chỉ chuyển giá trị nhưng không đồng bộ memory.
B. Receiver luôn chạy trước mọi thao tác của sender.
C. Send tự lock tất cả biến global của process.
D. Channel send/receive tạo đồng bộ bộ nhớ giữa hai bên.
Đáp án đúng: D

Hai goroutine lấy Lock A rồi B và ngược lại, cả hai giữ một lock; vấn đề nào?
A. Có data race vì Mutex không hỗ trợ hai lock.
B. Go runtime tự đổi thứ tự Lock để tránh kẹt.
C. Có thể deadlock do chờ khóa theo vòng.
D. Mọi thao tác Lock đều tự timeout sau 1s.
Đáp án đúng: C

Muốn context gốc cho chương trình không có deadline hoặc cancel; dùng gì?
A. context.WithCancel(nil) làm điểm xuất phát.
B. context.WithTimeout(nil, 0) làm điểm xuất phát.
C. context.Background() làm điểm xuất phát.
D. context.WithDeadline(nil, t) làm điểm xuất phát.
Đáp án đúng: C

Tác vụ dùng WithTimeout đã xong trước hạn, nên làm gì với cancel trả về?
A. Gọi cancel để giải phóng tài nguyên đi kèm.
B. Đợi deadline rồi mới gọi cancel cho hợp lệ.
C. Giữ timer hoạt động để hệ thống tự dọn.
D. Gọi context.Background để reset timer cũ.
Đáp án đúng: A

context.Background().Done() có đặc điểm nào?
A. Có thể là nil vì context không tự hủy.
B. Luôn là channel đã close ngay khi tạo.
C. Tự đóng khi main goroutine kết thúc.
D. Tự đóng sau thời gian mặc định một giây.
Đáp án đúng: A

Context được truyền vào hàm Go chủ yếu để chứa loại thông tin gì?
A. Tất cả tham số nghiệp vụ tùy chọn của hàm.
B. Bất kỳ state global tồn tại suốt ứng dụng.
C. Hủy, deadline và dữ liệu theo request.
D. Mọi kết quả được trả về từ hàm.
Đáp án đúng: C

Một service singleton giữ context có deadline của request trước cho request mới; nguy cơ nào?
A. Context trong struct tự gia hạn theo request.
B. Deadline tự bị bỏ khi request mới đến.
C. Context luôn thành Background khi được giữ.
D. Hủy và deadline cũ ảnh hưởng tác vụ mới.
Đáp án đúng: D

Một HTTP server nhận request và gọi database; muốn khách ngắt kết nối thì truy vấn được hủy khi hỗ trợ; dùng gì?
A. Truyền r.Context() đến lời gọi database.
B. Chuyển sang context.Background() cho mọi call.
C. Chỉ dùng WaitGroup để tự hủy truy vấn.
D. Dùng time.Sleep trước khi gọi database.
Đáp án đúng: A

Child muốn deadline muộn hơn deadline của parent; deadline hiệu lực ra sao?
A. Luôn bằng deadline muộn hơn của child.
B. Tự bỏ deadline parent ngay khi tạo child.
C. Không vượt quá deadline đã có của parent.
D. Luôn trả time.Time{} thay vì deadline.
Đáp án đúng: C

Context thường được đặt ở vị trí nào của tham số hàm Go?
A. Tham số đầu tiên của hàm xử lý công việc.
B. Tham số cuối sau tất cả biến output.
C. Một biến global được thay ở từng request.
D. Chỉ làm thuộc tính của struct trả về.
Đáp án đúng: A

Một buffered channel chứa sẵn tám token làm semaphore; worker cần quyền trước khi chạy; làm gì?
A. Đóng channel trước khi khởi tạo worker.
B. Tạo tám channel nil để chia quyền vào.
C. Nhận token trước và trả lại khi hoàn tất.
D. Kiểm tra len bằng một lần trước rồi chạy.
Đáp án đúng: C

Một channel jobs có buffer hữu hạn và producer bị chặn khi đầy; ý nghĩa gì?
A. Backpressure làm chậm nguồn tạo công việc.
B. Channel đã deadlock trong mọi trường hợp.
C. Buffer tự ghi đè các job đang chờ cũ.
D. Producer tự tạo goroutine để bỏ chặn.
Đáp án đúng: A

N worker gửi result về channel, consumer dùng range; bên nào nên close results?
A. Coordinator khi tất cả worker ngừng gửi.
B. Worker đầu tiên gửi xong đóng results.
C. Consumer đóng ngay khi channel tạm rỗng.
D. Producer đóng trước lúc các worker khởi động.
Đáp án đúng: A

Một ticker dùng làm sạch cache định kỳ, khi worker ngừng cần làm gì?
A. Gọi Reset(0) để tự đóng ticker channel.
B. Gọi close(ticker.C) để dừng phát tick.
C. Gọi WaitGroup.Add để giải phóng ticker.
D. Gọi Stop trên ticker khi không còn dùng.
Đáp án đúng: D

Pipeline fan-out có worker gửi result nhưng consumer ngừng đọc trước; nguy cơ nào?
A. Result channel tự bỏ các giá trị chưa đọc.
B. Worker có thể kẹt khi gửi vào channel result.
C. Worker tự thoát khi consumer dừng vòng lặp.
D. Runtime tự đóng result khi không còn ai đọc.
Đáp án đúng: B

Một batch gặp lỗi đầu tiên và muốn hủy các task còn lại; cách nào?
A. WaitGroup tự cancel các task khi một cái lỗi.
B. Mọi worker có thể tự close jobs khi bị lỗi.
C. Chỉ return error là worker khác tự dừng.
D. Chia sẻ context cancel và chờ worker hoàn tất.
Đáp án đúng: D

GOMAXPROCS thấp nhưng queue chờ job tiếp tục tăng; hạn mức nào còn thiếu?
A. Giới hạn số nhánh select trong mỗi worker.
B. Giới hạn số import được nạp vào chương trình.
C. Giới hạn số job chờ và tốc độ producer.
D. Giới hạn số chữ trong tên goroutine.
Đáp án đúng: C

Downstream chỉ chịu 20 cuộc gọi đồng thời nhưng HTTP nhận 1000 request; cơ chế nào?
A. Chỉ giảm GOMAXPROCS để tự khóa downstream.
B. Tạo thêm goroutine retry vô hạn khi thất bại.
C. Semaphore riêng quanh lời gọi downstream.
D. Tắt mọi timeout để giảm overhead của call.
Đáp án đúng: C

Muốn phát hiện data race trong khi chạy test Go; lệnh nào?
A. go test -bench để kiểm tra mọi race.
B. go test -race để kiểm tra khi thực thi test.
C. go vet chứng minh không có race lúc chạy.
D. go fmt tự phát hiện truy cập không đồng bộ.
Đáp án đúng: B

go test -race không tìm thấy lỗi dù có race ở nhánh ít chạy; vì sao?
A. Detector chứng minh toàn bộ mã không có race.
B. Detector tự khám phá mọi đường chạy chưa thử.
C. Detector chỉ bắt race ở đường code đã thực thi.
D. Detector chỉ hoạt động với buffered channel.
Đáp án đúng: C

Test chờ goroutine lỗi và treo vô hạn; bổ sung điều gì?
A. context.Background để không có thời hạn.
B. select rỗng trước khi chạy kiểm tra.
C. Deadline hoặc timeout cho thao tác chờ test.
D. for vô hạn chờ cho tới khi tất cả xong.
Đáp án đúng: C

Sử dụng runtime.NumGoroutine để khẳng định tuyệt đối không leak; giới hạn nào?
A. Số đo có thể gồm goroutine của runtime và test.
B. Số đo chỉ đếm goroutine do app tạo.
C. Số đo tự đánh dấu chính xác mọi goroutine leak.
D. Số đo không bao giờ biến động khi chạy.
Đáp án đúng: A

Chương trình treo vì nhiều goroutine chờ trên Mutex hoặc channel; dữ liệu gì hữu ích?
A. Kích thước file binary sau khi biên dịch.
B. Danh sách tên package import theo thứ tự.
C. Thời gian format source code trước build.
D. Goroutine profile và stack trace lúc treo.
Đáp án đúng: D

Một struct chứa sync.Mutex bị copy sau khi đã dùng; công cụ nào có thể cảnh báo?
A. go fmt tự sửa phép copy mutex nguy hiểm.
B. go build luôn bật race detector theo mặc định.
C. go mod tidy tự loại bỏ mutex đã copy.
D. go vet với kiểm tra copylocks cho phép cảnh báo.
Đáp án đúng: D

Benchmark bật race detector rồi so trực tiếp với benchmark bình thường; lưu ý gì?
A. Hai chế độ có cùng overhead ở mọi nền tảng.
B. Instrumentation của -race làm đổi chi phí thực thi.
C. Race detector loại bỏ tất cả chi phí Lock.
D. Benchmark không thể chạy khi có goroutine.
Đáp án đúng: B

Test select kỳ vọng nhánh dữ liệu luôn thắng nhánh cancel khi cả hai ready; lỗi gì?
A. Select luôn chọn nhánh khai báo đầu.
B. Dựa vào thứ tự không được select cam kết.
C. Go tự ưu tiên channel chưa close.
D. Select luôn chạy hai nhánh đồng thời.
Đáp án đúng: B
