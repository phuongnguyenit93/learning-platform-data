Một công cụ Rust CLI có các lệnh con import, export và verify với tham số riêng, bạn sẽ thiết kế giao diện clap hoặc std::env::args để vừa dễ mở rộng vừa thông báo lỗi rõ ràng như thế nào?
Khi một chương trình CLI nhận đường dẫn nguồn, đường dẫn đích và cờ ghi đè, bạn sẽ kiểm tra tham số, trạng thái file và nguy cơ ghi đè dữ liệu quan trọng trước khi thực thi ra sao?
Một công cụ Rust được gọi trong shell pipeline, bạn sẽ phân biệt dữ liệu máy đọc qua stdout với cảnh báo và log qua stderr như thế nào?
Khi cần trả mã thoát khác nhau cho lỗi sử dụng lệnh, dữ liệu không hợp lệ và lỗi hệ thống, bạn sẽ tổ chức main trả Result hoặc ExitCode ra sao?
Trong một CLI chạy đồng thời trên Linux và Windows, OsString và String khác nhau thế nào khi xử lý đường dẫn và tham số có thể không phải UTF-8?
Một ứng dụng nhận tham số CLI từ std::env::args rồi panic khi gặp ký tự không chuyển được thành Unicode, bạn sẽ chẩn đoán và cân nhắc args_os ra sao?
Khi chương trình đọc cấu hình từ file, biến môi trường và đối số dòng lệnh, bạn sẽ xây chính sách ưu tiên, validation và hiển thị lỗi mà không làm lộ secret như thế nào?
Một CLI xử lý hàng nghìn file và cần hỗ trợ chế độ dry-run, bạn sẽ tách bước lập kế hoạch với bước thay đổi hệ thống file để bảo đảm tính kiểm chứng ra sao?
Khi một tiện ích xử lý file cần dừng do tín hiệu từ hệ điều hành, bạn sẽ thiết kế điểm hủy, dọn tài nguyên và báo cáo tiến độ để không để lại dữ liệu dang dở như thế nào?
Bạn sẽ lựa chọn giữa anyhow, thiserror và enum lỗi tự định nghĩa như thế nào để phân biệt lỗi có ngữ nghĩa ổn định với ngữ cảnh điều tra trong ứng dụng Rust?
Một hàm hệ thống có thể gặp io::Error do file không tồn tại, thiếu quyền hoặc lỗi thiết bị, bạn sẽ dùng ErrorKind và chuỗi nguồn lỗi để xây hành vi phục hồi ra sao?
Khi một hàm trả Result<T, E> và caller dùng toán tử ?, bạn sẽ giải thích cơ chế lan truyền lỗi, chuyển kiểu lỗi và bổ sung ngữ cảnh ở ranh giới ứng dụng như thế nào?
Một lệnh CLI cần xử lý nhiều file và tiếp tục sau lỗi của từng file, bạn sẽ chọn mô hình thu thập lỗi hay fail-fast thế nào để vẫn trả exit code có ý nghĩa?
Khi triển khai structured logging với tracing, bạn sẽ phân biệt span, event và trường dữ liệu nhạy cảm để theo dõi các bước trong cùng một phiên xử lý như thế nào?
Bạn sẽ tổ chức các module và library crate để CLI Rust có thể được kiểm thử mà không cần gọi process thật hoặc phụ thuộc vào std::env toàn cục như thế nào?
Một chương trình cần đọc file văn bản có kích thước nhiều gigabyte, bạn sẽ so sánh fs::read_to_string với BufReader và xử lý tuần tự theo dòng như thế nào?
Khi đọc từng dòng qua BufRead::lines, bạn sẽ xử lý lỗi I/O giữa quá trình duyệt và ảnh hưởng của quy tắc UTF-8 đối với file nhị phân ra sao?
Một giao thức nhị phân lưu record theo độ dài và payload, bạn sẽ sử dụng Read::read_exact và kiểm tra giới hạn kích thước để tránh đọc thiếu hoặc cấp phát không kiểm soát như thế nào?
Khi một lệnh write trên socket hoặc file chỉ ghi được một phần buffer, bạn sẽ phân biệt Write::write, write_all và khả năng bị gián đoạn để bảo đảm không mất dữ liệu ra sao?
Một ứng dụng ghi qua BufWriter rồi thoát mà chưa kiểm tra flush, bạn sẽ giải thích lỗi ghi trì hoãn và cách xử lý kết quả của flush hoặc into_inner như thế nào?
Bạn sẽ so sánh std::io::copy với việc tự tạo vòng đọc/ghi buffer về bộ nhớ đệm, xử lý lỗi và nhu cầu biến đổi dữ liệu giữa luồng như thế nào?
Khi đọc stdin có thể được nối từ pipe, bạn sẽ xác định ranh giới thông điệp, khả năng blocking và cách tránh chờ vô hạn khi phía gửi không đóng ra sao?
Một ứng dụng tạo file tạm rồi đổi tên thành file đích để giảm nguy cơ dữ liệu nửa chừng, bạn sẽ đánh giá tính nguyên tử của rename và giới hạn giữa filesystem như thế nào?
Khi một chương trình phải bảo đảm dữ liệu đã được ghi bền trước khi báo thành công, bạn sẽ phân biệt flush ở tầng buffer với sync_all và những bảo đảm còn phụ thuộc hệ điều hành như thế nào?
Hai process cùng ghi vào một file cấu hình, bạn sẽ thiết kế locking, versioning hoặc thay thế file để tránh lost update và dữ liệu bị trộn ra sao?
Một công cụ xóa file theo đường dẫn do người dùng cung cấp, bạn sẽ phòng lỗi canonicalize, symlink và tình huống đường dẫn thay đổi giữa kiểm tra với thao tác như thế nào?
Khi duyệt thư mục đệ quy bằng std::fs, bạn sẽ kiểm soát symlink cycle, lỗi permission, thứ tự duyệt và tiêu thụ bộ nhớ ra sao?
Một ứng dụng di chuyển file lớn giữa hai ổ đĩa nhưng rename thất bại, bạn sẽ chọn copy rồi verify và xóa nguồn thế nào để có thể phục hồi sau lỗi giữa chừng?
Bạn sẽ sử dụng Path và PathBuf khác nhau thế nào khi nhận tham số hàm, tạo đường dẫn mới và tránh cấp phát không cần thiết trong thao tác I/O?
Một công cụ cần đọc metadata của file rồi kiểm tra lại trước khi mở, bạn sẽ xem xét race condition và cách dùng file handle hoặc API phù hợp nền tảng ra sao?
Khi ứng dụng sử dụng File::create để ghi báo cáo và gặp lỗi vì thư mục cha chưa tồn tại, bạn sẽ thiết kế quá trình tạo thư mục, quyền truy cập và rollback theo thứ tự như thế nào?
Một chương trình phải xuất CSV và JSON với encoding chính xác trên các nền tảng khác nhau, bạn sẽ làm rõ hợp đồng byte output, newline và lỗi serialize như thế nào?
Khi cần xử lý file chứa dữ liệu có thể không phải UTF-8 hợp lệ, bạn sẽ phân biệt Vec<u8>, String và cơ chế chuyển đổi lossy để tránh mất dữ liệu như thế nào?
Một CLI hiển thị progress trong terminal nhưng stdout đang được redirect sang file, bạn sẽ quyết định vị trí output và khả năng phát hiện terminal tương tác như thế nào?
Khi một ứng dụng cần giới hạn số file descriptor mở đồng thời lúc quét nhiều file, bạn sẽ thiết kế vòng đời File, phạm vi sở hữu và giới hạn concurrency như thế nào?
Một hệ thống I/O cần truyền dữ liệu liên tục qua socket, bạn sẽ phân biệt read trả 0, timeout, lỗi tạm thời và việc peer đóng kết nối như thế nào?
Một CLI Rust gọi trình biên dịch bên ngoài bằng std::process::Command, bạn sẽ truyền tên chương trình và tham số thế nào để tránh rủi ro shell injection?
Khi chạy một process con cần kiểm soát working directory và biến môi trường, bạn sẽ cấu hình Command::current_dir, env và env_clear theo nguyên tắc tối thiểu ra sao?
Một chương trình gọi Command::output rồi gặp tiến trình con trả exit code khác 0, bạn sẽ phân biệt lỗi khởi chạy với kết quả thất bại của tiến trình ra sao?
Khi một process con ghi lượng lớn dữ liệu vào cả stdout và stderr qua pipe, bạn sẽ tổ chức đọc và chờ để tránh deadlock do buffer pipe đầy như thế nào?
Một ứng dụng dùng Command::spawn rồi không bao giờ gọi wait hoặc try_wait, bạn sẽ phân tích vòng đời process con và rủi ro giữ tài nguyên hệ điều hành ra sao?
Khi muốn stream stdout của process con để hiện progress liên tục, bạn sẽ thiết kế Stdio::piped, BufReader và xử lý lệnh con dừng bất ngờ như thế nào?
Một task Rust phải áp timeout cho chương trình ngoài, bạn sẽ kết hợp giám sát thời hạn, kill, wait và thu thập status để không bỏ lại process con ra sao?
Khi hai process trong một pipeline đều có stdin/stdout được nối qua pipe, bạn sẽ thiết kế đóng đầu pipe thừa và thứ tự chờ để không khiến hai phía chờ EOF mãi như thế nào?
Một ứng dụng chạy công cụ bên ngoài trên Linux và Windows, bạn sẽ phân biệt quy tắc argv, đường dẫn executable và cách biểu diễn lệnh để tránh phụ thuộc shell ra sao?
Khi một CLI cần hủy gracefully process con trước khi cưỡng bức kết thúc, bạn sẽ đánh giá khác biệt về signal, process group và API nền tảng thế nào?
Một ứng dụng giả định subprocess luôn trả UTF-8 rồi gọi String::from_utf8(...).unwrap(), bạn sẽ xử lý output nhị phân hoặc lỗi encoding ra sao?
Khi chạy chương trình ngoài do user chọn từ một thư mục không tin cậy, bạn sẽ xác định ranh giới quyền, PATH lookup và thực thi binary an toàn như thế nào?
Một test cần kiểm tra CLI tạo process con mà không gọi lệnh production thật, bạn sẽ tạo executable giả, cô lập env và xác minh exit status như thế nào?
Một hệ thống mở nhiều subprocess để xử lý batch, bạn sẽ áp giới hạn song song, hạn bộ nhớ và chính sách retry khi một process bị lỗi ra sao?
Một ứng dụng Rust dùng Serde để chuyển struct sang JSON, bạn sẽ giải thích vai trò của Serialize, Deserialize và derive macro trong việc duy trì hợp đồng dữ liệu như thế nào?
Khi một API đổi tên trường Rust từ user_id sang userId ở JSON, bạn sẽ chọn serde(rename) hoặc rename_all sao cho tương thích với client ra sao?
Một struct deserialize JSON có trường tùy chọn bị thiếu, null hoặc có giá trị, bạn sẽ phân biệt Option<T> với serde(default) như thế nào?
Khi dữ liệu từ đối tác chứa thêm trường không nằm trong schema, bạn sẽ cân nhắc cho phép bỏ qua hay dùng deny_unknown_fields theo nhu cầu tương thích ra sao?
Một payload JSON chứa số tiền thập phân và timestamp, bạn sẽ tránh mất độ chính xác hoặc hiểu nhầm múi giờ khi chọn kiểu Rust và định dạng wire ra sao?
Một API có hai biến thể event với payload khác nhau, bạn sẽ đánh giá enum Serde tagged, internally tagged và untagged về độ rõ ràng và tương thích ra sao?
Khi một struct có field nội bộ không được xuất hiện trong JSON response, bạn sẽ dùng skip_serializing và thiết kế DTO để tránh lộ thông tin nhạy cảm như thế nào?
Một field được bỏ qua khi serialize nhưng vẫn được nhận khi deserialize, bạn sẽ phân biệt skip_serializing, skip_deserializing và skip trong hợp đồng Serde ra sao?
Một API cần chấp nhận tên trường cũ khi nâng phiên bản, bạn sẽ thiết kế alias và quy tắc chuyển đổi schema để không tạo hai nguồn dữ liệu mâu thuẫn như thế nào?
Khi parse JSON đầu vào không tin cậy và có cấu trúc lồng rất sâu, bạn sẽ giới hạn byte, độ sâu và chi phí cấp phát trước khi deserialize ra sao?
Một JSON object thiếu trường bắt buộc gây lỗi deserialize, bạn sẽ kết hợp lỗi cấu trúc từ Serde với kiểm tra nghiệp vụ sau parse như thế nào?
Một file cấu hình sử dụng TOML thay vì JSON nhưng cùng domain struct Rust, bạn sẽ tổ chức trait Deserialize và validation để tách format khỏi logic ra sao?
Khi stream dữ liệu qua serde_json::Deserializer, bạn sẽ lựa chọn deserialize từng item thay vì đọc toàn bộ dữ liệu vào String như thế nào?
Một enum được đưa vào API công khai và sau này cần thêm variant, bạn sẽ thiết kế schema và chiến lược tương thích để client cũ xử lý variant chưa biết ra sao?
Khi một struct dùng serde(borrow) để tham chiếu dữ liệu từ buffer đầu vào, bạn sẽ giải thích ràng buộc lifetime và lợi ích cũng như giới hạn zero-copy như thế nào?
Một giao thức truyền binary bằng bincode hoặc format khác, bạn sẽ xác định ranh giới version, endianness và tính tương thích thay vì coi bytes Rust là chuẩn tự nhiên như thế nào?
Khi cần serialize một field có định dạng đặc biệt, bạn sẽ lựa chọn serialize_with, with module hay wrapper type để kiểm soát logic chuyển đổi như thế nào?
Một dịch vụ dùng Value động để đọc JSON rồi truy cập field bằng index, bạn sẽ quyết định thời điểm chuyển sang struct có kiểu tĩnh nhằm tránh lỗi runtime như thế nào?
Một buffer dữ liệu lớn cần được truyền giữa các lớp không bị copy nhiều lần, bạn sẽ lựa chọn slice tham chiếu, Vec<u8>, Bytes hoặc Cow tùy ownership ra sao?
Một hàm trả tham chiếu tới dữ liệu được tạo cục bộ rồi bị compiler từ chối, bạn sẽ giải thích lifetime của giá trị và chọn trả ownership, Box hoặc tham số output thế nào?
Khi một dữ liệu heap có kích thước lớn cần một chủ sở hữu duy nhất, bạn sẽ phân biệt Box<T> với Vec<T> và việc thực sự cấp phát vùng nhớ như thế nào?
Một hệ thống cần chia sẻ dữ liệu đọc giữa các thread, bạn sẽ so sánh Arc<T> với Rc<T> về atomic reference count và các ràng buộc Send/Sync như thế nào?
Khi một object graph dùng Rc<RefCell<T>> có liên kết hai chiều, bạn sẽ phân tích vòng tham chiếu mạnh và cách Weak tránh memory leak ra sao?
Một struct giữ file handle và buffer, khi struct rời scope bạn sẽ giải thích thứ tự Drop, RAII và hạn chế của việc phụ thuộc vào destructor để báo lỗi I/O như thế nào?
Khi một module cần chia sẻ bộ nhớ mutable giữa nhiều thread, bạn sẽ so sánh Arc<Mutex<T>> với channel message-passing về ownership, lock contention và khả năng test ra sao?
Trong Rust, từ khóa unsafe cho phép lập trình viên thực hiện những thao tác nào không có trong safe Rust, và vì sao nó không tự tắt mọi quy tắc kiểm tra của compiler?
Một API safe bên ngoài dùng unsafe bên trong để tối ưu, bạn sẽ mô tả những bất biến cần chứng minh để người gọi safe không thể gây undefined behavior như thế nào?
Khi dereference con trỏ thô *const T hoặc *mut T, bạn sẽ xác minh alignment, vùng nhớ hợp lệ, khởi tạo và quy tắc aliasing trước thao tác ra sao?
Một hàm nhận raw pointer và length từ thư viện C rồi tạo slice Rust, bạn sẽ kiểm tra điều kiện hợp lệ của slice::from_raw_parts như thế nào?
Khi một thư viện Rust có thể nhận pointer null từ FFI, bạn sẽ phân biệt pointer null với slice rỗng và thiết kế Option<NonNull<T>> thế nào?
Một hàm native cấp phát buffer rồi trả pointer và độ dài cho Rust, bạn sẽ thiết kế cơ chế giải phóng đúng allocator và tránh double free hoặc use-after-free ra sao?
Một Vec<T> bị tách thành raw parts rồi tái tạo bằng Vec::from_raw_parts, những điều kiện về pointer, length, capacity và allocator phải được giữ thế nào?
Nếu hai vùng nhớ có thể chồng lấn mà code dùng ptr::copy_nonoverlapping, bạn sẽ giải thích rủi ro và khi nào cần chọn ptr::copy như thế nào?
Khi chuyển đổi một giá trị bằng std::mem::transmute, bạn sẽ giải thích vì sao chỉ khớp kích thước không đủ để bảo đảm bit pattern và lifetime hợp lệ ra sao?
Một struct Rust được gửi trực tiếp qua ABI C, bạn sẽ giải thích repr(C) ảnh hưởng layout và những điều vẫn phải kiểm tra về field types như thế nào?
Khi đọc trường từ repr(packed) struct, bạn sẽ phân tích nguy cơ tham chiếu không aligned và cách đọc unaligned hợp lệ như thế nào?
Một buffer uninitialized được khai báo bằng MaybeUninit<T>, bạn sẽ xác định thời điểm nào được phép assume_init và cách dọn những phần tử đã khởi tạo ra sao?
Một mảng lớn được khởi tạo từng phần bằng MaybeUninit, bạn sẽ xử lý lỗi xảy ra giữa chừng để không đọc bộ nhớ chưa khởi tạo hoặc làm rò tài nguyên như thế nào?
Khi một API expose unsafe fn nhưng caller không có đủ thông tin về precondition, bạn sẽ tổ chức phần Safety của tài liệu và kiểm thử hợp đồng ra sao?
Một trait có unsafe impl Send hoặc Sync cho wrapper quanh raw pointer, bạn sẽ chứng minh tính thread-safe của dữ liệu và vòng đời phía sau con trỏ thế nào?
Một lớp Rust chia sẻ con trỏ nội bộ giữa thread nhưng giả định GIL của Python sẽ bảo vệ, bạn sẽ phân tích ranh giới đồng bộ của Rust và các runtime ngoại lai ra sao?
Khi một struct chứa dữ liệu tự tham chiếu cần địa chỉ ổn định, bạn sẽ giải thích vai trò Pin và điều gì mà Pin không tự bảo đảm về tính hợp lệ dữ liệu?
Một hàm safe trả reference 'static bằng cách ép lifetime từ dữ liệu ngắn hạn, bạn sẽ giải thích cách lỗi soundness phát sinh và thay đổi thiết kế thế nào?
Một API muốn dùng UnsafeCell<T> để mutation qua shared reference, bạn sẽ làm rõ sự khác biệt giữa interior mutability hợp lệ và data race như thế nào?
Một chương trình tối ưu bằng get_unchecked cho slice index, bạn sẽ xác minh chỉ số, giả định compiler và so sánh với bounds checking qua benchmark ra sao?
Khi Rust và C trao đổi chuỗi, bạn sẽ phân biệt CString, CStr, ký tự NUL và ownership của buffer đi qua FFI như thế nào?
Một C API trả về char* trỏ đến vùng tạm chỉ có hiệu lực đến lần gọi kế tiếp, bạn sẽ chuyển dữ liệu sang Rust và xác định thời điểm copy như thế nào?
Khi khai báo extern "C" cho function trong thư viện native, bạn sẽ kiểm tra calling convention, kích thước kiểu dữ liệu và thứ tự tham số trên từng target ra sao?
Một Rust function được expose sang C qua extern "C" và no_mangle hoặc export_name, bạn sẽ kiểm soát tên symbol, ABI và trách nhiệm đảm bảo an toàn khi gọi ra sao?
Khi callback Rust được truyền làm function pointer cho C và có thể gọi sau khi hàm Rust trả về, bạn sẽ thiết kế context pointer và ownership để tránh dangling state ra sao?
Một thư viện C có thể gọi callback từ thread tự tạo, bạn sẽ xác định trách nhiệm Send/Sync, đồng bộ trạng thái và cấm gọi Rust object không thread-safe ra sao?
Khi một panic Rust phát sinh trong callback được gọi qua C ABI không hỗ trợ unwind, bạn sẽ thiết kế ranh giới catch_unwind và quy tắc không để unwind đi qua ABI ra sao?
Một API FFI nhận struct C có chứa flexible array member, bạn sẽ xác định layout, độ dài dữ liệu và cách đọc vùng phụ trợ bằng Rust như thế nào?
Khi một chương trình Rust link thư viện C động, bạn sẽ phân biệt lỗi compile-time, link-time và runtime loader, cùng cách đóng gói dependency ra sao?
Một dự án dùng build.rs để biên dịch mã C qua crate cc, bạn sẽ bảo đảm flags, include path và rebuild trigger phù hợp với từng target như thế nào?
Khi dùng bindgen để tạo Rust bindings từ C headers, bạn sẽ kiểm tra các kiểu opaque, macro, layout và sự ổn định của ABI thay vì chỉ tin mã sinh ra ra sao?
Một crate Rust được gọi từ ứng dụng C và cần xuất header tự động, bạn sẽ tổ chức cbindgen, test ABI và versioning của interface như thế nào?
Một dự án dùng C++ qua FFI, bạn sẽ giải thích vì sao cần lớp wrapper ABI phù hợp thay vì trực tiếp giả định Rust hiểu ABI của mọi class C++ như thế nào?
Khi một exception C++ được ném qua ranh giới FFI, bạn sẽ kiểm soát chuyển đổi lỗi thành mã trạng thái hoặc error object để không unwind sai ABI như thế nào?
Một binary Rust dùng tài nguyên native được cấp phát bởi DLL khác, bạn sẽ chọn hàm free tương ứng và tránh trộn allocator giữa các thư viện như thế nào?
Bạn sẽ dùng Miri, sanitizers và fuzz testing bổ trợ nhau như thế nào để tìm lỗi UB, lỗi memory và đầu vào bất ngờ trong code có unsafe?
Khi fuzz một parser binary có unsafe optimization, bạn sẽ thiết kế invariant, corpus, sanitizer và tiêu chí dừng để không chỉ kiểm tra panic mà còn kiểm tra memory safety như thế nào?
Một audit cần phân loại các block unsafe trong codebase, bạn sẽ làm thế nào để xác định precondition, giảm phạm vi unsafe và buộc kiểm thử đối với mỗi boundary?
Một ứng dụng Rust dùng FFI với C library không đảm bảo thread-safe, bạn sẽ thiết kế wrapper API và quy tắc khóa để giữ mọi lời gọi native tuân thủ hợp đồng như thế nào?
Khi thiết kế một struct sở hữu handle C opaque, bạn sẽ tổ chức RAII với Drop, cấm copy không mong muốn và chuyển lỗi từ hàm đóng tài nguyên ra sao?
Một chương trình Rust chạy chậm hơn kỳ vọng khi build debug, bạn sẽ phân biệt profile dev và release, tối ưu compiler và chi phí kiểm tra runtime như thế nào?
Khi dùng cargo bench hoặc Criterion để đo hàm xử lý dữ liệu nhỏ, bạn sẽ tổ chức warm-up, số mẫu và black_box để tránh compiler loại bỏ phép tính như thế nào?
Một benchmark cho thấy tối ưu nhanh hơn 3% nhưng số liệu giữa các lần chạy dao động mạnh, bạn sẽ đánh giá sai số, môi trường và tính đại diện của workload ra sao?
Khi ứng dụng dùng nhiều allocation Vec nhỏ trong vòng lặp nóng, bạn sẽ xác định điểm cấp phát và cân nhắc with_capacity, reuse buffer hoặc thay đổi thuật toán như thế nào?
Một parser Rust nhận buffer từ socket rồi sao chép dữ liệu qua nhiều lớp, bạn sẽ thiết kế borrow từ slice và giới hạn lifetime để giảm copy an toàn ra sao?
Khi một module dùng String để xử lý byte nhị phân và thường xuyên chuyển đổi UTF-8, bạn sẽ xác định lại kiểu dữ liệu và ranh giới decode để giảm overhead ra sao?
Bạn sẽ dùng flamegraph, perf hoặc profiler phù hợp hệ điều hành như thế nào để tìm call stack tiêu tốn CPU thực tế thay vì đoán từ source?
Một dịch vụ có CPU thấp nhưng latency p99 cao, bạn sẽ kết hợp tracing spans, thời gian chờ lock, I/O và queue để phân biệt bottleneck ra sao?
Khi nhiều thread cập nhật counter độc lập nhưng ở sát nhau trong bộ nhớ, bạn sẽ phân tích false sharing, cache line và cách xác minh bằng benchmark thế nào?
Một đường xử lý có nhiều Arc clone và Mutex lock, bạn sẽ đo chi phí reference counting, tranh chấp khóa và chọn ownership khác thay vì tối ưu mù quáng ra sao?
Khi thay HashMap bằng BTreeMap cho dữ liệu vừa tra cứu vừa duyệt có thứ tự, bạn sẽ so sánh locality, độ phức tạp và mẫu truy cập thực tế thế nào?
Một ứng dụng xử lý dữ liệu lớn bằng iterator chain, bạn sẽ kiểm tra nơi materialize, allocation và cơ hội compiler inline so với vòng for thủ công ra sao?
Khi cấu hình Cargo release profile với lto, codegen-units và opt-level, bạn sẽ đánh giá đánh đổi giữa thời gian build, tốc độ binary và kích thước file như thế nào?
Một công cụ embedded cần firmware nhỏ, bạn sẽ cân nhắc opt-level = "z", strip, panic abort và tác động đến debug hoặc hiệu năng ra sao?
Khi một thuật toán dùng unsafe để bỏ bounds check nhưng kết quả benchmark không cải thiện, bạn sẽ xem assembly, optimizer và rủi ro soundness trước khi giữ mã unsafe như thế nào?
Một hệ thống định mmap file lớn để tránh read copy, bạn sẽ phân tích vòng đời mapping, thay đổi file bởi process khác và nguy cơ page fault ra sao?
Khi Rust gọi thư viện native đã tối ưu vector hóa, bạn sẽ đo tổng chi phí chuyển dữ liệu qua FFI thay vì chỉ đo tốc độ kernel native như thế nào?
Một loop toán học có tiềm năng SIMD, bạn sẽ cân nhắc auto-vectorization, target-cpu, portable SIMD và ràng buộc tương thích CPU đích ra sao?
Khi đo memory của binary Rust, bạn sẽ tách mức RSS, peak allocation, fragmentation và dữ liệu trong cache để không kết luận leak từ một chỉ số ra sao?
Một ứng dụng dùng panic làm cơ chế kiểm soát lỗi thường gặp, bạn sẽ so sánh chi phí và hành vi của panic, Result và chiến lược unwind hoặc abort ra sao?
Một thư viện Rust muốn chạy trong môi trường không có hệ điều hành, no_std thay đổi tập API và cách ứng dụng tổ chức phụ thuộc như thế nào?
Trong crate no_std, bạn sẽ phân biệt các chức năng của core, alloc và std cùng điều kiện để sử dụng heap allocation như thế nào?
Một firmware cần dùng Vec trong no_std, bạn sẽ xác định yêu cầu cung cấp allocator và chính sách xử lý lỗi hết bộ nhớ ra sao?
Một ứng dụng bare-metal không có runtime OS, bạn sẽ thiết kế entry point, panic handler và quá trình khởi tạo bộ nhớ trước khi chạy logic Rust như thế nào?
Khi xây firmware cho vi điều khiển, bạn sẽ phân biệt vị trí dữ liệu trong flash, RAM, stack và heap để kiểm soát bộ nhớ hạn chế ra sao?
Một chip không hỗ trợ đầy đủ atomic primitive, bạn sẽ kiểm tra khả năng của target và thiết kế cơ chế đồng bộ an toàn cho ISR với main loop như thế nào?
Khi một interrupt handler và main loop cùng truy cập thanh ghi hoặc dữ liệu shared, bạn sẽ giải thích vai trò critical section, atomics và volatile đọc ghi như thế nào?
Một driver Rust thao tác thanh ghi memory-mapped I/O, bạn sẽ phân biệt read_volatile/write_volatile với đồng bộ thread và yêu cầu ordering của thiết bị ra sao?
Bạn sẽ sử dụng kiểu wrapper hoặc abstraction nào để giới hạn unsafe khi thao tác con trỏ MMIO mà vẫn cung cấp API an toàn cho phần firmware bên ngoài?
Khi chương trình no_std cần ghi log mà không có stdout, bạn sẽ đánh giá RTT, UART hoặc backend logging phù hợp và ảnh hưởng của log lên thời gian thực như thế nào?
Một crate được dùng cả trên desktop std và vi điều khiển no_std, bạn sẽ tổ chức feature flags và conditional compilation để không vô tình kéo phụ thuộc std ra sao?
Khi viết code hỗ trợ cả target 32-bit và 64-bit, bạn sẽ kiểm tra kích thước usize, alignment và chuyển kiểu pointer/integer để tránh tràn ra sao?
Một binary được cross-compile từ Linux sang ARM nhúng, bạn sẽ giải thích target triple, target specification, linker và runtime library cần có như thế nào?
Khi rustup target add thành công nhưng cargo build vẫn không link được binary, bạn sẽ điều tra toolchain linker, C runtime và native dependency như thế nào?
Một ứng dụng có build.rs phụ thuộc thư viện C được biên dịch cho host, bạn sẽ tách HOST và TARGET để tránh link sai kiến trúc thế nào?
Khi chuyển một crate dùng std::fs và std::thread sang no_std, bạn sẽ xác định ranh giới phụ thuộc hệ điều hành và đưa ra abstraction thay thế ra sao?
Một thư viện Rust phải chạy trên wasm32-unknown-unknown và môi trường native, bạn sẽ kiểm tra sự khác nhau về I/O, threading và khả năng gọi API hệ thống như thế nào?
Khi một ứng dụng cần WASI thay vì WebAssembly trong trình duyệt, bạn sẽ giải thích khác biệt interface hệ thống và cách chọn target phù hợp như thế nào?
Một file binary do Rust ghi được chuyển giữa big-endian và little-endian machine, bạn sẽ thiết kế biểu diễn số, version header và kiểm tra tương thích ra sao?
Khi code dùng cfg(target_os), cfg(target_arch) và feature flags, bạn sẽ lập ma trận build và test để không bỏ sót nhánh chỉ biên dịch trên platform khác như thế nào?
Một thư viện phụ thuộc unsafe native bindings có thể chạy trên ARM và x86, bạn sẽ kiểm tra alignment, endianness, ABI và bộ test trên từng kiến trúc thế nào?
Một target không có khả năng unwind đầy đủ, bạn sẽ xác định chiến lược panic và tác động đến FFI, destructors và xử lý lỗi trong firmware ra sao?
Khi package Rust có phụ thuộc vào thư viện C động và được cross-compile, bạn sẽ tổ chức sysroot, linker search path và artifact deployment để không thiếu runtime library như thế nào?
Một nhóm cần bảo đảm bản phát hành CLI Rust có thể chạy trên nhiều bản Linux khác nhau, bạn sẽ đánh giá libc, target musl và phạm vi tương thích binary ra sao?
Khi kiểm thử no_std firmware mà phần cứng thật khan hiếm, bạn sẽ kết hợp unit test ở host, mô phỏng QEMU và test trên thiết bị thực như thế nào?
Khi bàn giao binary Rust có nhiều feature và target, bạn sẽ tài liệu hóa artifact, ký hash, ma trận tương thích, symbol debug và quy trình rollback ra sao?
