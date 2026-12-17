Khi file có byte không hợp lệ UTF-8, fs::read_to_string xử lý ra sao?
A. Trả lỗi nếu nội dung không hợp lệ UTF-8
B. Thay byte lỗi bằng ký tự Unicode thay thế
C. Trả Vec<u8> chứa byte thay vì chuỗi
D. Bỏ qua byte lỗi rồi trả phần chuỗi còn lại
Đáp án đúng: A

Muốn đọc nguyên các byte của file nhị phân, nên dùng API nào?
A. fs::read trả về Vec<u8> của file
B. File::create trả toàn bộ byte của file
C. fs::read_to_string trả về byte gốc
D. fs::write trả dữ liệu file đã ghi
Đáp án đúng: A

Với File::create trên đường dẫn đã tồn tại, file cũ thay đổi thế nào?
A. Nội dung cũ được giữ và chỉ nối cuối
B. File được mở chỉ đọc để bảo vệ dữ liệu
C. Lệnh mở thất bại bằng AlreadyExists
D. File cũ bị truncate khi mở để ghi
Đáp án đúng: D

Để ghi nối cuối file mà không ghi từ đầu, cách mở nào thích hợp?
A. OpenOptions bật append rồi mở file
B. OpenOptions bật truncate rồi mở file
C. OpenOptions chỉ bật read rồi mở file
D. File::open rồi gọi write_all trên file
Đáp án đúng: A

Nếu Write::write chỉ ghi một phần buffer, API nào thường dùng để ghi đủ?
A. seek tự khôi phục phần dữ liệu chưa ghi
B. write mặc định tự ghi hết mọi byte đầu vào
C. flush tự ghi lại các byte bị bỏ sót
D. write_all lặp đến khi ghi đủ hoặc lỗi
Đáp án đúng: D

Với BufRead::read_line, ký tự newline của dòng đọc thường được xử lý ra sao?
A. Loại bỏ newline trước khi trả String
B. Chỉ trả newline nếu dòng là dòng cuối
C. Giữ lại newline trong String đích
D. Chuyển newline thành dấu cách tự động
Đáp án đúng: C

Với tên file không phải UTF-8 hợp lệ, vì sao nên dùng Path hoặc OsString?
A. Chuẩn hóa mọi đường dẫn thành ký tự ASCII
B. Tránh ép đường dẫn sang String UTF-8
C. Chuyển đường dẫn thành chuỗi C tự động
D. Chỉ lưu được đường dẫn không chứa dấu cách
Đáp án đúng: B

Để đọc tham số CLI có thể chứa đường dẫn không UTF-8, API nào phù hợp?
A. std::env::args luôn giữ byte gốc
B. std::env::args_os cung cấp OsString
C. std::env::vars đọc đối số CLI
D. std::env::current_dir đọc argument
Đáp án đúng: B

Khi biến môi trường không biểu diễn được bằng Unicode, nên dùng API nào?
A. std::env::var tự trả các byte gốc
B. std::env::args_os đọc biến môi trường
C. std::env::vars chỉ trả đường dẫn biến
D. std::env::var_os lấy giá trị OsString
Đáp án đúng: D

Muốn chạy lệnh con và giữ stdout, stderr sau khi xong, nên gọi gì?
A. Command::new để nhận cả hai luồng
B. Command::output để nhận Output struct
C. Command::status để nhận stdout bytes
D. Command::env_clear để lấy output
Đáp án đúng: B

Khi dùng Command::arg(input) không chạy qua shell, input được xử lý ra sao?
A. Một lệnh shell khác nếu có dấu chấm phẩy
B. Nhiều đối số được tách ở dấu cách
C. Chuỗi được shell tự mở rộng mọi biến
D. Một đối số, không tự chạy cú pháp shell
Đáp án đúng: D

Để loại bỏ stderr của tiến trình con, cấu hình nào phù hợp?
A. Command::stdin(Stdio::inherit())
B. Command::stdout(Stdio::piped())
C. Command::stderr(Stdio::null())
D. Command::env_clear() để bỏ stderr
Đáp án đúng: C

Khi tiến trình con ghi vào hai pipe bị đầy nhưng cha chỉ gọi wait, nguy cơ gì xuất hiện?
A. Bộ nhớ pipe tự tăng cho đến khi xong
B. Cha sẽ tự đọc toàn bộ stdout và stderr
C. Trạng thái exit sẽ luôn là thành công
D. Hai tiến trình có thể chờ nhau vô hạn
Đáp án đúng: D

Khi gọi std::process::exit(code), điều gì xảy ra với destructor của biến local?
A. Drop của các biến trên stack không được chạy
B. Mọi destructor local chạy trước khi process thoát
C. Chỉ destructor thuộc kiểu Copy chạy đủ
D. Drop chạy lại khi lệnh gọi exit kết thúc
Đáp án đúng: A

Muốn derive khả năng chuyển struct Rust sang JSON và ngược lại, cần các trait nào?
A. serde::Serialize và serde::Deserialize
B. std::hash::Hash và std::cmp::Eq
C. std::fmt::Debug và std::fmt::Display
D. std::marker::Copy và std::clone::Clone
Đáp án đúng: A

Với serde_json::from_str::<T>(text), kiểu trả về thông thường là gì?
A. Option<T> không lưu chi tiết lỗi
B. Vec<T> dù đầu vào là object
C. String chứa phần JSON đã parse
D. Result<T, serde_json::Error>
Đáp án đúng: D

Khi JSON thiếu field có #[serde(default)], điều gì thường xảy ra?
A. Parser luôn ném lỗi thiếu trường dữ liệu
B. Field nhận giá trị default được cấu hình
C. Field bắt buộc đổi thành kiểu Option<T>
D. Toàn bộ object bị bỏ qua không báo lỗi
Đáp án đúng: B

Field Rust user_id cần đọc key userId trong JSON; attribute nào phù hợp?
A. #[serde(alias_all = "userId")]
B. #[serde(rename = "userId")]
C. #[serde(tag = "userId")]
D. #[serde(default = "userId")]
Đáp án đúng: B

Khi muốn các field snake_case xuất dưới tên camelCase, thuộc tính nào phù hợp?
A. #[serde(rename_all = "camelCase")]
B. #[serde(untagged = "camelCase")]
C. #[serde(tag = "camelCase")]
D. #[serde(rename_all = "snake_case")]
Đáp án đúng: A

Với Option<u32> trong struct Deserialize, nếu JSON thiếu field thì sao?
A. Parser luôn báo lỗi thiếu key bắt buộc
B. Field tự thay kiểu sang String ở runtime
C. Field luôn nhận Some(0) như mặc định
D. Field thường nhận None khi vắng key
Đáp án đúng: D

Một API JSON có schema biến động, kiểu nào phù hợp cho bước khám phá dữ liệu?
A. serde_json::Map biểu diễn mọi JSON scalar
B. serde_json::Error chứa bản ghi JSON
C. serde_json::Number biểu diễn cả JSON tree
D. serde_json::Value biểu diễn cây JSON
Đáp án đúng: D

Với let b = a khi a có kiểu String, điều gì xảy ra nếu dùng lại a?
A. a được clone sang buffer mới tự động
B. a và b cùng chia sẻ một &str immutable
C. Lỗi compile vì ownership đã chuyển sang b
D. a còn hợp lệ vì String triển khai Copy
Đáp án đúng: C

Khi function chỉ cần đọc nội dung string của caller, tham số nào linh hoạt?
A. &mut String dù không thay đổi gì
B. Box<String> để luôn tránh cấp phát
C. String để chuyển ownership của caller
D. &str để mượn chuỗi mà không lấy ownership
Đáp án đúng: D

Để sở hữu giá trị T được cấp phát trên heap, kiểu nào phù hợp?
A. Cell<T> luôn cấp phát vào heap
B. *const T tự giải phóng đối tượng T
C. Box<T> giữ quyền sở hữu giá trị T
D. &T giữ quyền sở hữu giá trị T
Đáp án đúng: C

Rc<T> nên dùng trong tình huống nào?
A. Chia sẻ mutable access không cần kiểm tra
B. Chia sẻ đồng thời qua nhiều core CPU
C. Chia sẻ ownership giữa nhiều thread
D. Chia sẻ ownership trong một thread
Đáp án đúng: D

Khi RefCell<T> đang có borrow_mut mà code tiếp tục borrow, điều gì có thể xảy ra?
A. Panic do kiểm tra quy tắc borrow ở runtime
B. borrow tự chờ đến khi mutable guard được drop
C. Trả None vì borrow chưa thể mượn được
D. Compiler từ chối mọi đoạn code dùng RefCell
Đáp án đúng: A

Ngay sau Vec::with_capacity(100), length và capacity thường như thế nào?
A. Len bằng 100, capacity luôn bằng 100
B. Len bằng 0, capacity bằng 0 đến khi push
C. Len bằng 100, capacity ít nhất bằng 100
D. Len bằng 0, capacity ít nhất bằng 100
Đáp án đúng: D

Khi đôi khi cần giữ &str và đôi khi cần sở hữu chuỗi, kiểu nào tiện dụng?
A. Rc<str> tự chuyển reference thành borrow
B. Pin<&str> tự copy dữ liệu khi sửa
C. Cow<'a, str> hỗ trợ borrowed và owned
D. Box<str> tự chọn mượn hay sở hữu
Đáp án đúng: C

Khi đặt code trong unsafe block, Rust có tự bảo đảm pointer luôn hợp lệ không?
A. Có; mọi raw pointer đều được kiểm tra lúc chạy
B. Không; unsafe block không cho dereference pointer
C. Có; mọi vùng nhớ đều được Rust tự khóa
D. Không; caller vẫn phải giữ các invariant an toàn
Đáp án đúng: D

Khai báo unsafe fn cho biết điều gì về hợp đồng gọi hàm?
A. Caller phải giữ các tiền điều kiện an toàn
B. Hàm chỉ được chạy ở thread chính
C. Caller phải luôn cấp phát mọi tham số trên heap
D. Hàm không còn được compiler kiểm tra kiểu
Đáp án đúng: A

Với slice::from_raw_parts(ptr, len), yêu cầu nào bắt buộc?
A. Len có thể lớn hơn vùng nhớ đã cấp phát
B. Con trỏ có thể dangling nếu len đủ nhỏ
C. Con trỏ null được phép với mọi len dương
D. Vùng nhớ phải hợp lệ và được căn chỉnh
Đáp án đúng: D

Khi cần layout struct tương thích với C, nên dùng attribute nào?
A. #[repr(Rust)] để đồng nhất mọi ABI
B. #[repr(C)] theo quy ước bố trí của C
C. #[cfg(target_os = "c")] để chọn C ABI
D. #[derive(Copy)] để tạo layout C
Đáp án đúng: B

Với CString::new có byte NUL ở giữa input, kết quả nào đúng?
A. Tự cắt tại NUL đầu tiên rồi trả Ok
B. Err vì input chứa byte NUL nội bộ
C. Tự bỏ byte NUL rồi trả một CString hợp lệ
D. Luôn trả Ok và giữ toàn bộ bytes sau NUL
Đáp án đúng: B

Với CStr::from_ptr(ptr), điều kiện quan trọng nào cần thỏa?
A. ptr chỉ cần có length ghi trong biến Rust
B. ptr có thể null nếu không cần đọc text
C. ptr trỏ đến C string hợp lệ kết thúc NUL
D. ptr có thể trỏ vào Rust String bất kỳ
Đáp án đúng: C

Với Box::into_raw chuyển quyền sở hữu qua FFI, cách reclaim nào an toàn?
A. Gọi Box::from_raw mỗi khi phía C đọc pointer
B. Gọi Box::from_raw trước khi C hoàn thành sử dụng
C. Gọi Box::from_raw một lần đúng hợp đồng ownership
D. Gọi C free trực tiếp trên pointer được cấp bởi Box
Đáp án đúng: C

Khi FFI dùng ABI không hỗ trợ unwind, panic Rust nên được xử lý thế nào?
A. Coi mọi panic là một kết quả hợp lệ
B. Không để panic unwind vượt qua ranh giới FFI
C. Để C bắt panic như một mã errno thường
D. Để panic tự chuyển thành giá trị null pointer
Đáp án đúng: B

std::thread::scope có thể giải quyết nhu cầu nào?
A. Thread mượn dữ liệu sống lâu hơn caller không giới hạn
B. Mọi reference biến thành Arc được tạo tự động
C. Mọi thread tự động được gắn vào một OS core
D. Thread mượn dữ liệu và hoàn tất trước khi scope kết thúc
Đáp án đúng: D

Khi nhiều thread cần cùng thay đổi một giá trị T, cấu trúc nào phù hợp?
A. Rc<RefCell<T>> dùng cho nhiều thread
B. Vec<&mut T> cấp nhiều alias đồng thời
C. Arc<Mutex<T>> chia sẻ và khóa truy cập
D. Box<Cell<T>> tự đồng bộ hóa dữ liệu
Đáp án đúng: C

MutexGuard của std::sync::Mutex thông thường nhả khóa lúc nào?
A. Khi có lời gọi deref đến giá trị bên trong
B. Khi dữ liệu T được clone sang vị trí khác
C. Khi guard bị drop, gồm cả lúc rời scope
D. Khi thread khác có Arc tới chính mutex
Đáp án đúng: C

Trait Send mô tả tính chất nào của kiểu T?
A. Có thể chuyển ownership của T qua ranh giới thread
B. Cho phép chia sẻ &T tự do giữa mọi thread
C. T luôn có reference count dạng atomic
D. T có thể bị sửa mà không cần bất kỳ synchronization
Đáp án đúng: A

Trait Sync hỗ trợ khẳng định nào?
A. T tự sở hữu mutex cho mọi mutable operation
B. Chuyển ownership của T qua thread là an toàn
C. Chia sẻ &T qua thread là an toàn theo hợp đồng
D. T có thể được clone thành bản sao không khóa
Đáp án đúng: C

Một RwLock<T> đem lại lợi thế nào khi nhiều reader và ít writer?
A. Nhiều reader được giữ read lock đồng thời
B. Không thread nào có thể gặp lock poisoning
C. Nhiều writer có thể cùng sửa T đồng thời
D. Không cần release read lock trong mọi trường hợp
Đáp án đúng: A

std::sync::mpsc::channel có đặc tính nào?
A. Nhiều sender, một receiver cho một channel
B. Nhiều receiver clone được mặc định từ một Receiver
C. Mọi dữ liệu được chia sẻ như tham chiếu chung
D. Channel luôn có capacity cố định bằng một
Đáp án đúng: A

Với cargo build --release, thay đổi chính nào so với profile dev?
A. Mọi phép cấp phát heap bị loại bỏ hoàn toàn
B. Sử dụng cấu hình tối ưu hóa dành cho release
C. Bỏ toàn bộ kiểm tra kiểu dữ liệu lúc compile
D. Binary luôn nhỏ hơn mọi build của profile dev
Đáp án đúng: B

Trước khi tối ưu code Rust vì throughput thấp, bước nào hợp lý?
A. Chuyển mọi &T thành clone của T
B. Đo baseline và xác định bottleneck trước
C. Tăng số threads bất kể workload
D. Bật unsafe trên tất cả hot paths
Đáp án đúng: B

Khi clone String trong hot loop, chi phí nào có thể gia tăng?
A. Số lần borrow checker chạy lúc runtime
B. Số crate được Cargo resolve khi chạy
C. Cấp phát và sao chép bytes của chuỗi
D. Số function bị compile lại sau mỗi clone
Đáp án đúng: C

Nếu biết trước số phần tử sẽ push vào Vec, tối ưu nào đáng đo?
A. Vec::new và clone toàn bộ Vec mỗi lượt
B. Vec::new rồi shrink_to_fit sau từng push
C. Vec::with_capacity rồi clear mỗi lượt
D. Vec::with_capacity để giảm lần realloc
Đáp án đúng: D

Trong benchmark, std::hint::black_box chủ yếu để làm gì?
A. Hạn chế optimizer bỏ công việc muốn đo
B. Buộc mọi lời gọi function được inlining
C. Tự đo chính xác allocations per operation
D. Tự ghim thread chạy benchmark lên một CPU
Đáp án đúng: A

Khi bật LTO trong release profile, trình biên dịch có thêm cơ hội gì?
A. Tự bỏ mọi syscall của ứng dụng Rust
B. Tối ưu xuyên crate ở giai đoạn liên kết
C. Tự đổi mọi Mutex thành atomic operation
D. Bảo đảm build nhanh hơn khi project lớn
Đáp án đúng: B

Khi đo chênh lệch hai phiên bản, vì sao nên chạy benchmark nhiều lần?
A. Tách nhiễu hệ thống khỏi cải thiện có thật
B. Giúp mọi kết quả luôn có thời gian bằng nhau
C. Buộc cả hai phiên bản tạo cùng binary
D. Bỏ qua nhu cầu kiểm soát cấu hình máy
Đáp án đúng: A

Trong crate đặt #![no_std], tác động chính nào được áp dụng?
A. Tắt borrow checker khi compile crate
B. Tự cấp các syscall cần cho filesystem
C. Không dùng std mặc định; dựa vào core
D. Tự thay mọi Vec bằng static array
Đáp án đúng: C

Với no_std, Option và Result cơ bản nằm trong crate nào?
A. std luôn tồn tại trên mọi bare-metal
B. core chứa các kiểu và trait nền tảng
C. alloc bắt buộc cấp phát các kiểu này
D. libc cung cấp các enum chuẩn của Rust
Đáp án đúng: B

Muốn dùng Vec trong crate no_std, điều kiện nào thường cần có?
A. Có alloc cùng global allocator phù hợp
B. Dùng #[derive(Clone)] trên mọi Vec
C. Bật std::fs để tạo buffer heap
D. Chỉ thêm crate core là có thể tạo Vec
Đáp án đúng: A

Với no_std binary tự sở hữu runtime, panic_handler xử lý nhiệm vụ gì?
A. Tự tạo heap allocator cho mọi Box
B. Tự thay entrypoint bằng hàm main
C. Khởi tạo toàn bộ thiết bị của board
D. Xác định hành vi khi chương trình panic
Đáp án đúng: D

Vì sao std::fs thường không khả dụng trên target bare-metal no_std?
A. std::fs cần một GPU hỗ trợ DMA
B. Target có thể không có filesystem hoặc OS
C. std::fs luôn cần HTTP runtime
D. std::fs chỉ hỗ trợ file tên UTF-8
Đáp án đúng: B

Nếu firmware không có heap allocator mà cần buffer cố định, chọn gì?
A. Array hoặc collection có dung lượng tĩnh
B. String::new để nhận fixed buffer
C. Box::new để tự cấp static memory
D. Vec::with_capacity để dùng stack
Đáp án đúng: A

Muốn chỉ compile một đoạn code khi target_arch là arm, nên dùng gì?
A. #[cfg(target_os = "arm")]
B. #[cfg(target_arch = "arm")]
C. #[cfg(target_env = "arm")]
D. #[cfg(feature = "arm")]
Đáp án đúng: B

Trong Cargo, flag nào yêu cầu build cho một target triple cụ thể?
A. cargo build --platform <triple>
B. cargo build --target <triple>
C. cargo build --arch <triple>
D. cargo build --host <triple>
Đáp án đúng: B

Sau rustup target add, yêu cầu nào còn có thể thiếu khi cross compile?
A. Compiler phải bỏ kiểm tra ownership
B. Cargo.lock phải được viết lại theo target
C. Linker và thư viện hệ thống cho target
D. Toàn bộ source phải được chuyển sang C
Đáp án đúng: C

Trong build.rs, biến TARGET khác HOST có ý nghĩa nào?
A. TARGET là đích, HOST là nơi chạy build
B. TARGET là edition, HOST là linker path
C. TARGET là CPU core, HOST là thread ID
D. TARGET là profile, HOST là crate name
Đáp án đúng: A

Khi viết code điều kiện chỉ cho Linux, cfg nào phù hợp?
A. #[cfg(target_env = "linux")]
B. #[cfg(feature = "linux")]
C. #[cfg(target_os = "linux")]
D. #[cfg(target_arch = "linux")]
Đáp án đúng: C

Trong Cargo, #[cfg(feature = "foo")] phụ thuộc điều gì?
A. Feature foo được bật tại lúc compile
B. CPU tự phát hiện instruction tên foo
C. Linker tự nạp thư viện có tên foo
D. Hệ điều hành đang chạy hỗ trợ foo
Đáp án đúng: A

Tại sao usize không nên được ghi ra định dạng nhị phân với giả định 64 bit?
A. usize tự đổi kích thước ở runtime
B. usize được Serde tự chuyển thành u64
C. usize luôn rộng 64 bit bất kể target
D. Độ rộng usize phụ thuộc target pointer width
Đáp án đúng: D

Khi struct dùng #[repr(C)] để FFI, điều nào vẫn cần kiểm tra trên target?
A. Mọi pointer trong struct đều có lifetime
B. Mọi enum Rust mặc định đều có ABI C
C. Alignment, padding và ABI theo target
D. Các field String tự có C string layout
Đáp án đúng: C

Với Result<T, E>, toán tử ? giúp xử lý lỗi như thế nào?
A. Chuyển mọi Err thành panic không kiểm soát
B. Propagate lỗi sớm từ function tương thích
C. Biến mọi Err thành giá trị None mặc định
D. Tự retry thao tác gặp lỗi ngay lập tức
Đáp án đúng: B

Nếu read_exact cần đọc 16 bytes nhưng file chỉ còn 8 bytes, kết quả thường là gì?
A. Trả Ok và để 8 bytes còn lại là 0
B. Trả lỗi UnexpectedEof khi thiếu byte
C. Trả None thay cho lỗi I/O thường
D. Tự chờ file lớn lên cho đủ số byte
Đáp án đúng: B

Khi String::from_utf8 được cấp Vec chứa byte UTF-8 lỗi, điều gì xảy ra?
A. Tự thay byte sai rồi luôn trả Ok
B. Trả str mượn từ buffer đã cấp
C. Trả Err chứa thông tin lỗi giải mã
D. Bỏ byte sai và trả String hợp lệ
Đáp án đúng: C

Để test hàm xử lý file mà không ảnh hưởng dữ liệu người dùng, nên làm gì?
A. Chạy test nhiều lần để phục hồi file
B. Dùng chung đường dẫn thật của ứng dụng
C. Tạo file tạm và dọn sạch sau test
D. Ghi đè config user trước mỗi lần test
Đáp án đúng: C

Khi muốn kiểm tra logic không phụ thuộc network thật, cách thử nào phù hợp?
A. Dùng transport giả lập hoặc fixture response
B. Gọi live API không giới hạn số lần
C. Thay toàn bộ assertions bằng logging
D. Chỉ test thời gian startup của chương trình
Đáp án đúng: A

Trong Rust, lệnh cargo test thường thực hiện việc nào?
A. Chỉ phân tích dependency vulnerabilities
B. Chỉ kiểm tra style theo rustfmt
C. Chỉ build release binary không chạy test
D. Build và chạy các tests được khai báo
Đáp án đúng: D

Để chạy cảnh báo lint phổ biến cho mã Rust, công cụ nào thích hợp?
A. cargo doc để sửa tất cả misuse unsafe
B. cargo fmt để tự phát hiện mọi lỗi lifetime
C. cargo clippy để chạy các lint của Clippy
D. cargo clean để kiểm tra các lint bảo mật
Đáp án đúng: C

Nếu CI dùng cargo check --target cho nền tảng khác, kiểm tra nào vẫn cần bổ sung?
A. Chỉ kiểm tra warnings trên host là đủ
B. Link và test trên target khi điều kiện cho phép
C. Coi type check tương đương kiểm chứng runtime
D. Bỏ hết integration tests để giảm build time
Đáp án đúng: B
