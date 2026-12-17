Câu 1: Một hàm tạo `String` cục bộ rồi đưa vào `std::thread::spawn`; cách nào đáp ứng yêu cầu sở hữu của closure?
A. Chuyển `String` vào closure bằng `move` khi tạo thread.
B. Mượn `&String` từ stack và để thread dùng sau khi hàm trả.
C. Chuyển `String` thành `&str` mượn rồi tạo thread mới.
D. Giữ `&mut String` bên ngoài và chia sẻ cho thread chạy.
Đáp án đúng: A

Câu 2: Thread con có thể panic khi xử lý dữ liệu; caller cần biết kết quả sau khi chờ thread kết thúc. Cách nào đúng?
A. Gọi `join()` rồi xem panic luôn được đổi thành `None`.
B. Bỏ `JoinHandle` để panic tự chuyển thành lỗi của caller.
C. Gọi `is_finished()` để lấy kết quả tính toán của thread.
D. Gọi `join()` và kiểm tra `Result` để nhận diện panic.
Đáp án đúng: D

Câu 3: Một thread cần đọc lát cắt dữ liệu thuộc stack của hàm gọi và hoàn thành trước khi hàm trả về. Cách nào phù hợp?
A. Dùng `thread::scope` để các thread mượn dữ liệu trong scope.
B. Dùng `thread::spawn` và kéo dài tham chiếu bằng `clone`.
C. Dùng `thread::park` để tham chiếu trên stack thành `'static`.
D. Dùng `thread::yield_now` để bỏ kiểm tra lifetime của borrow.
Đáp án đúng: A

Câu 4: Khi xây API cho kiểu `T` di chuyển giữa thread và chia sẻ qua `&T`, ý nghĩa chính xác của `Send` và `Sync` là gì?
A. `Send` cho phép chia sẻ `&T`, `Sync` cho phép chuyển `T`.
B. `Send` cho phép chuyển `T`, `Sync` cho phép chia sẻ `&T` an toàn.
C. `Send` yêu cầu khóa mutex, `Sync` yêu cầu kiểu có `Clone`.
D. `Send` bảo vệ khỏi deadlock, `Sync` bảo vệ khỏi panic.
Đáp án đúng: B

Câu 5: Một ứng dụng muốn cùng sở hữu dữ liệu bất biến giữa nhiều thread nhưng đang dùng `Rc<T>`. Thay đổi nào đúng?
A. Dùng `Rc<T>` với nhiều bản `clone` và không thêm đồng bộ.
B. Dùng `Box<Rc<T>>` để bộ đếm của `Rc` trở thành atomic.
C. Dùng `Arc<T>` khi `T` đáp ứng các yêu cầu thread-safety.
D. Dùng `RefCell<Rc<T>>` để tham chiếu có thể gửi qua thread.
Đáp án đúng: C

Câu 6: Một cấu trúc dùng `RefCell<T>` cần sửa giá trị từ nhiều thread. Giải pháp nào phản ánh đúng giới hạn của `RefCell`?
A. Bọc `RefCell<T>` trong `Arc` là đủ để bảo đảm `Sync`.
B. Đổi sang `Mutex<T>` hoặc cơ chế đồng bộ tương đương.
C. Đặt `RefCell<T>` trong `Box` để tránh kiểm tra borrow.
D. Gọi `borrow_mut()` từ mỗi thread để tự tạo khóa chia sẻ.
Đáp án đúng: B

Câu 7: Nhiều thread cần tăng cùng một bộ đếm phức tạp nằm trong `Arc<Mutex<State>>`. Cách cập nhật nào bảo toàn trạng thái?
A. Clone `Arc` rồi ghi thẳng vào dữ liệu không qua `lock()`.
B. Đọc state thành bản sao và mỗi thread tự ghi bản sao lại.
C. Lấy guard bằng `lock()`, sửa dữ liệu rồi thả guard.
D. Gọi `Arc::get_mut` từ mọi thread khi đang chia sẻ `Arc`.
Đáp án đúng: C

Câu 8: Một thread panic khi đang giữ `std::sync::Mutex`; thread khác nhận lỗi poison lúc lấy khóa. Cách xử lý nào phù hợp?
A. Xem `PoisonError` và rà bất biến trước khi dùng dữ liệu.
B. Cho rằng mutex đã an toàn vì panic tự sửa dữ liệu dở.
C. Thay mọi `lock()` bằng `try_lock()` để xóa poison.
D. Bỏ guard bị poison thì toàn bộ dữ liệu tự được reset.
Đáp án đúng: A

Câu 9: Hai thread lần lượt giữ khóa A và B theo thứ tự ngược nhau; ứng dụng thỉnh thoảng đứng yên. Biện pháp chủ yếu là gì?
A. Thêm `Arc` quanh cả hai mutex để đổi thứ tự khóa.
B. Tăng số lượng thread để một thread giải phóng khóa.
C. Thống nhất thứ tự lấy A rồi B ở mọi luồng thực thi.
D. Dùng `sleep` sau khi giữ A để giảm khả năng chờ B.
Đáp án đúng: C

Câu 10: Một bảng cấu hình được đọc rất nhiều và hiếm khi cập nhật. Lợi ích đúng của `std::sync::RwLock` là gì?
A. Cho writer cập nhật và reader đọc cùng lúc không đồng bộ.
B. Đảm bảo writer không bao giờ phải chờ các reader đang đọc.
C. Cho nhiều reader giữ khóa đọc đồng thời khi không có writer.
D. Cho nhiều writer sửa bảng cùng lúc mà không phát sinh race.
Đáp án đúng: C

Câu 11: Một hệ thống tạo nhiều producer và một consumer với `std::sync::mpsc::channel`. Mô hình nhận nào là hợp lệ?
A. Nhiều bản clone `Receiver` nhận từ một `Sender` chung.
B. Mỗi producer buộc sở hữu riêng cả `Sender` và `Receiver`.
C. Chỉ một `Sender` được phép tồn tại trong vòng đời channel.
D. Nhiều bản clone `Sender` gửi về một `Receiver` duy nhất.
Đáp án đúng: D

Câu 12: Consumer đang đợi `recv()` từ channel chuẩn và mọi `Sender` đã bị thả sau khi hàng đợi trống. Điều gì xảy ra?
A. `recv()` tiếp tục chờ vô hạn dù mọi sender đã bị thả.
B. `recv()` tự sinh giá trị mặc định của kiểu message.
C. `recv()` panic khi không còn sender trong bộ nhớ.
D. `recv()` trả `Err` vì channel đã bị ngắt kết nối.
Đáp án đúng: D

Câu 13: Một pipeline thread cần chặn producer khi consumer xử lý không kịp. Lựa chọn channel nào phù hợp?
A. Dùng `sync_channel` có dung lượng hữu hạn để tạo backpressure.
B. Dùng `channel()` không giới hạn và tăng buffer không kiểm soát.
C. Dùng `sync_channel` với receiver bị bỏ để chặn mọi producer.
D. Dùng `channel()` rồi gọi `try_recv()` từ phía producer gửi.
Đáp án đúng: A

Câu 14: Một consumer dùng `recv()` và phải định kỳ kiểm tra yêu cầu dừng ngay cả khi chưa có message. API nào thích hợp?
A. Dùng `recv()` rồi đo thời gian sau khi hàm trả về.
B. Dùng `recv_timeout()` và xử lý timeout lẫn disconnect.
C. Dùng `iter()` trên receiver và coi mỗi vòng có timeout.
D. Dùng `clone()` receiver để luồng khác hủy thao tác nhận.
Đáp án đúng: B

Câu 15: Một thread ghi dữ liệu phụ rồi bật cờ atomic báo đã sẵn sàng; thread đọc cờ mới dùng dữ liệu đó. Cặp ordering nào phù hợp?
A. Store `Relaxed` ở writer và load `Relaxed` ở reader.
B. Store `Acquire` ở writer và load `Release` ở reader.
C. Store `Relaxed` ở writer và load `Acquire` ở reader.
D. Store `Release` ở writer và load `Acquire` ở reader.
Đáp án đúng: D

Câu 16: Một bộ đếm chỉ ghi số sự kiện từ nhiều thread và không dùng bộ đếm để đồng bộ dữ liệu khác. Ordering nào thường đủ?
A. Dùng `Ordering::Release` để mọi phép cộng luôn tuần tự.
B. Dùng `fetch_add` với `Ordering::Relaxed` cho bộ đếm.
C. Dùng `Ordering::Acquire` để mỗi phép cộng khóa bộ nhớ.
D. Dùng `Ordering::SeqCst` vì mọi atomic counter đều yêu cầu.
Đáp án đúng: B

Câu 17: Một thread chờ điều kiện với `Condvar`; trong lúc chờ có thể bị đánh thức dù điều kiện chưa đúng. Cách nào chính xác?
A. Tiếp tục xử lý ngay vì `wait()` chỉ trả khi có tín hiệu đúng.
B. Đặt predicate một lần trước `wait()` rồi bỏ qua kết quả.
C. Gọi `notify_all()` trước mọi lần chờ để bỏ vòng kiểm tra.
D. Kiểm tra lại predicate trong vòng lặp sau mỗi lần thức.
Đáp án đúng: D

Câu 18: Bốn worker phải hoàn thành bước chuẩn bị trước khi đồng loạt sang bước tiếp theo. Công cụ nào phù hợp nhất?
A. Tạo `Mutex::new(4)` và cho mỗi worker gọi `lock()`.
B. Tạo `Barrier::new(4)` và cho mỗi worker gọi `wait()`.
C. Tạo `RwLock::new(4)` và cho mỗi worker gọi `read()`.
D. Tạo `Condvar::new()` rồi mỗi worker chỉ gọi `notify_one()`.
Đáp án đúng: B

Câu 19: Một task Tokio đang thực hiện phép tính CPU kéo dài và làm chậm I/O của các task khác. Cách xử lý phù hợp nhất?
A. Chuyển phần tính toán blocking sang `spawn_blocking`.
B. Chuyển phần tính toán thành `async fn` không chứa await.
C. Tăng thêm lệnh `println!` trong vòng lặp để nhường CPU.
D. Dùng `tokio::join!` quanh phép tính đồng bộ đang chặn.
Đáp án đúng: A

Câu 20: Một hàm `async fn` đã được gọi nhưng thân hàm chưa chạy. Giải thích nào phù hợp với mô hình Future của Rust?
A. Lời gọi tự tạo thread OS để thân hàm chạy ngay lập tức.
B. Lời gọi tự gọi `poll` đến khi hoàn tất dù không ai await.
C. Lời gọi tạo Future; Future cần được poll, thường qua `await`.
D. Lời gọi chuyển thân hàm thành callback khi drop Future chưa được poll.
Đáp án đúng: C

Câu 21: Một Future trả `Poll::Pending` vì đang đợi I/O. Nó cần làm gì để executor biết thời điểm thử poll lại?
A. Trả `Pending` rồi tự yêu cầu executor poll liên tục tức thì.
B. Gọi `std::thread::sleep` trong `poll` cho đến khi I/O đã sẵn sàng.
C. Lưu hoặc đăng ký `Waker` để được đánh thức khi có tiến triển.
D. Chuyển sang `Ready` kèm giá trị mặc định nếu chưa có I/O.
Đáp án đúng: C

Câu 22: Một Future tự tham chiếu không được di chuyển sau khi bắt đầu poll. Vai trò chính của `Pin` ở đây là gì?
A. Ngăn mọi thay đổi field bên trong kể cả qua API an toàn.
B. Giữ vị trí ổn định của giá trị `!Unpin` khi được pin đúng.
C. Tự động cấp phát Future sang heap và chia sẻ giữa thread.
D. Cho phép mọi reference sống lâu hơn giá trị Future sở hữu.
Đáp án đúng: B

Câu 23: Trong generic async API, trait `Unpin` có ý nghĩa nào đối với giá trị đã pin?
A. Kiểu `Unpin` không thể được di chuyển sau khi tạo `Pin`.
B. Kiểu `Unpin` luôn có thể chia sẻ giữa nhiều thread cùng lúc.
C. Kiểu `Unpin` tự hủy Future nếu không còn được executor poll.
D. Kiểu `Unpin` có thể được di chuyển mà không phá bảo đảm pin.
Đáp án đúng: D

Câu 24: Một future dùng trong `tokio::spawn` trên runtime đa luồng giữ `Rc<T>` qua điểm `await`. Vì sao mã thường không biên dịch?
A. Future không thỏa `Clone` nên runtime không thể nhân bản.
B. Future không thỏa `Send` để có thể chuyển giữa các worker.
C. Future không thỏa `Sync` vì mọi task đều phải chia sẻ `&T`.
D. Future không thỏa `Copy` để được lưu trong hàng đợi executor.
Đáp án đúng: B

Câu 25: Một tác vụ Tokio cần dùng `Rc<RefCell<T>>` qua `await` và chạy trên một executor local. Cách tổ chức nào phù hợp?
A. Chạy bằng `tokio::spawn` thường trên runtime đa luồng.
B. Chạy bằng `spawn_blocking` vì nó chấp nhận mọi kiểu `Rc`.
C. Chạy bằng `spawn_local` trong `LocalSet` được điều khiển.
D. Chạy bằng `std::thread::spawn` với closure mượn `Rc`.
Đáp án đúng: C

Câu 26: Một chương trình Tokio dùng runtime `current_thread` rồi tạo nhiều task bất đồng bộ. Nhận định nào đúng?
A. Các task có thể đan xen trên một worker runtime khi nhường.
B. Mỗi task được tự động gắn vào một OS thread độc lập.
C. Các task chạy song song CPU trên tất cả lõi mặc định.
D. Runtime tự đổi các phép tính chặn thành bất đồng bộ.
Đáp án đúng: A

Câu 27: Một task Tokio cần chờ hai giây mà không chặn worker của runtime. Cách nào đúng?
A. Gọi `tokio::time::sleep(duration).await` bên trong task.
B. Gọi `std::thread::sleep(duration)` trên worker thực thi.
C. Dùng vòng lặp rỗng đến khi `Instant` đạt thời điểm đích.
D. Gọi `std::sync::Condvar::wait` trực tiếp trong async task.
Đáp án đúng: A

Câu 28: Một ứng dụng Tokio phải đọc nhiều tệp nhưng đang dùng API file đồng bộ ngay trong async task. Định hướng nào phù hợp?
A. Đọc bằng `std::fs` trong vòng loop vì async tự tránh chặn.
B. Bọc `std::fs` trong `tokio::join!` để nó không chặn worker.
C. Dùng `tokio::fs` hoặc offload phần blocking tùy tình huống.
D. Đưa `std::fs` vào `select!` rồi mỗi lần đọc thành nonblocking.
Đáp án đúng: C

Câu 29: Hai lời gọi async độc lập cần hoàn thành cả hai trước khi ghép kết quả, dù chúng đều có thể chờ I/O. Macro nào phù hợp?
A. Dùng `tokio::join!` để chờ và nhận kết quả của cả hai.
B. Dùng `tokio::select!` để luôn đợi đầy đủ cả hai.
C. Dùng `tokio::spawn` rồi bỏ cả hai `JoinHandle`.
D. Dùng `std::thread::join` trực tiếp trên hai Future.
Đáp án đúng: A

Câu 30: Một `tokio::select!` nhận dữ liệu từ hai nguồn, nhánh thứ nhất thắng. Nhánh Future còn lại thường sẽ ra sao?
A. Future thua bị drop, nên thao tác cần an toàn khi bị hủy.
B. Future thua vẫn luôn chạy nền đến khi trả `Ready`.
C. Future thua tự được chuyển thành thread để tiếp tục chờ.
D. Future thua luôn được poll thêm một lần trước khi kết thúc.
Đáp án đúng: A

Câu 31: Producer Tokio gửi vào `tokio::sync::mpsc` bounded channel khi bộ đệm đầy. Cách nào tạo giới hạn tải tự nhiên?
A. Đổi sang unbounded channel để producer không phải chờ.
B. Clone receiver cho mọi producer rồi ghi trực tiếp vào queue.
C. Gọi `try_send` trong vòng bận cho tới khi gửi được.
D. Chờ `send().await` để producer đợi khi thiếu chỗ trống.
Đáp án đúng: D

Câu 32: Một tác vụ chờ `tokio::sync::oneshot::Receiver` nhưng sender bị drop trước khi gửi. Kết quả chờ là gì?
A. Receiver tiếp tục chờ đến khi runtime tự tạo sender mới.
B. Receiver trả lỗi vì kênh đóng trước khi có giá trị gửi.
C. Receiver nhận `Default::default()` của message type.
D. Receiver panic ngay khi sender rời khỏi phạm vi.
Đáp án đúng: B

Câu 33: Một dịch vụ cho phép tối đa tám yêu cầu đồng thời tới API ngoài. Cấu trúc nào phù hợp để giữ mức giới hạn đó?
A. Dùng `Arc` chứa số tám rồi tăng số request không cần kiểm.
B. Dùng `Semaphore` với tám permit và giữ permit khi gọi API.
C. Dùng `Barrier` có tám thành viên trước khi gọi mỗi request.
D. Dùng `Notify` gửi tám tín hiệu rồi không theo dõi permit.
Đáp án đúng: B

Câu 34: Một `tokio::time::timeout` hết hạn trong lúc Future đang ghi dữ liệu từ xa. Kết luận nào mô tả đúng hệ quả?
A. Timeout chờ xong rồi rollback mọi thay đổi đã ghi từ xa.
B. Timeout tự đợi tác vụ nền hoàn thành và trả kết quả cuối.
C. Timeout gửi yêu cầu hủy tới server và xác nhận rollback.
D. Future bị drop khi timeout, nhưng side effect từ xa có thể còn.
Đáp án đúng: D

Câu 35: Một task giữ `tokio::sync::MutexGuard` trong khi chờ API mạng lâu. Thay đổi nào giảm nguy cơ tắc nghẽn?
A. Giới hạn scope guard, nhả khóa trước đoạn `await` mạng.
B. Giữ guard qua mọi `await` để tăng mức độ đồng thời.
C. Bọc mutex bằng thêm một `Arc` để loại thời gian chờ.
D. Chuyển sang `std::sync::Mutex` rồi chờ mạng trong guard.
Đáp án đúng: A

Câu 36: Một dịch vụ có nhiều task con phải dừng gọn khi nhận Ctrl+C. Phương án nào phù hợp để truyền yêu cầu dừng?
A. Gọi `std::process::exit` ngay trong từng task lúc nhận tín hiệu.
B. Chỉ drop `Arc` của trạng thái dùng chung để dừng mọi task.
C. Đổi tất cả task thành `spawn_blocking` để tự kết thúc nhanh.
D. Chia sẻ `CancellationToken`, rồi để task cleanup khi hủy.
Đáp án đúng: D

Câu 37: Một server dùng `JoinSet` để quản lý nhiều task đã spawn và cần thu nhận kết quả khi chúng kết thúc. Cách làm nào đúng?
A. Chỉ clone `JoinSet` để nhận kết quả từ các task con.
B. Gọi `JoinSet::len()` để lấy cả lỗi và giá trị từng task.
C. Gọi `join_next().await` để lấy từng kết quả task đã xong.
D. Bỏ `JoinSet` khi muốn nhận đầy đủ kết quả của mọi task.
Đáp án đúng: C

Câu 38: Một task Tokio tính toán theo vòng lặp dài nhưng có thể chia việc thành từng đợt nhỏ. Cách nào nhường scheduler cơ hội chạy task khác?
A. Gọi `std::hint::spin_loop()` liên tục trong mỗi đợt.
B. Gọi `tokio::task::yield_now().await` tại các điểm thích hợp.
C. Giữ `MutexGuard` qua toàn bộ vòng lặp tính toán.
D. Gọi `block_on` lồng trong cùng runtime ở mỗi đợt để tạo tác vụ phụ.
Đáp án đúng: B

Câu 39: Một dịch vụ `tokio::spawn` task xử lý đơn, rồi bỏ `JoinHandle`; khi task lỗi kết quả không được báo. Cách nào cải thiện?
A. Giữ một bản clone của Future sau khi đã được spawn.
B. Chuyển task sang detached thread để tự ném lỗi vào caller.
C. Giữ và await `JoinHandle` hoặc thu kết quả bằng `JoinSet`.
D. Chỉ gọi `is_finished()` và bỏ qua kết quả khi đã xong.
Đáp án đúng: C

Câu 40: Hệ thống hàng đợi async tăng độ trễ dù CPU rảnh, nghi producer tạo quá nhiều việc. Cách chẩn đoán nào có ích nhất?
A. Chỉ đo số thread OS để suy ra ngay nguyên nhân hàng đợi.
B. Chỉ tăng giới hạn tác vụ cho tới khi độ trễ tự biến mất.
C. Chỉ bật tối ưu compiler để loại bước đo backpressure.
D. Đo độ dài hàng đợi, thời gian chờ permit và span của task.
Đáp án đúng: D
