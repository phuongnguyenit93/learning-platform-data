Một nhóm mới nhận dự án Rust có nhiều crate trong cùng workspace; bạn sẽ dùng rustup, rustc và Cargo vào những bước nào để thiết lập môi trường và xác nhận bản build có thể lặp lại?
Khi một lập trình viên chạy rustc trực tiếp còn đồng nghiệp dùng cargo build cho cùng dự án, bạn sẽ giải thích khác biệt về quản lý dependency, profile và artifact như thế nào?
Một dự án cần hỗ trợ một phiên bản compiler tối thiểu; bạn sẽ xác định và công bố MSRV bằng trường rust-version cùng ma trận kiểm thử ra sao?
Một người muốn kiểm tra mã Rust nhanh trước khi chạy binary, bạn sẽ chọn cargo check hay cargo build trong từng tình huống và giải thích khác biệt về kết quả nào?
Khi một bài test thất bại nhưng cargo check thành công, bạn sẽ phân biệt các pha kiểm tra kiểu, tạo mã máy, liên kết và thực thi kiểm thử như thế nào?
Một workspace có executable và thư viện dùng chung, bạn sẽ chọn cấu trúc package, crate và target như thế nào để tách trách nhiệm?
Khi thêm dependency bằng Cargo mà bản local khác CI, bạn sẽ điều tra manifest, Cargo.lock và cơ chế resolution theo thứ tự nào?
Một maintainer muốn kiểm tra feature flags đã kích hoạt trong một bản dựng Cargo, bạn sẽ dùng thông tin nào để giải thích vì sao hai bản build hành xử khác nhau?
Một chương trình biên dịch được ở môi trường dev nhưng lỗi trên target khác, bạn sẽ phân biệt host toolchain, compilation target và phụ thuộc nền tảng ra sao?
Một nhóm sử dụng cargo fmt và cargo clippy trong CI, bạn sẽ làm rõ vai trò riêng của hai công cụ và tiêu chí nào không thể thay thế bằng chúng?
Một thư viện muốn trình bày các ví dụ chạy được trong tài liệu API, bạn sẽ sử dụng rustdoc và doctest theo cách nào để ngăn ví dụ bị lỗi thời?
Khi một thành viên chạy cargo test với nhiều feature configurations, bạn sẽ thiết kế bộ tổ hợp kiểm thử ra sao để không bỏ sót một đường biên dịch quan trọng?
Một dự án có thư viện và binary trong cùng package, bạn sẽ phân biệt đường import từ crate library với phạm vi mã thuộc binary như thế nào?
Khi một lỗi chỉ xuất hiện ở release profile, bạn sẽ kiểm tra khác biệt với debug profile, overflow checks và optimization mà không dựa vào giả định nào?
Một nhóm muốn tạo môi trường phát triển ổn định nhưng vẫn cập nhật compiler, bạn sẽ đề xuất quản lý toolchain channel và file rust-toolchain.toml như thế nào?
Bạn sẽ giải thích mối quan hệ giữa package name trong Cargo.toml, crate name và đường dẫn module khi dự án có tên phân phối chứa dấu gạch ngang như thế nào?
Một dự án đổi edition trong Cargo.toml sang 2024 nhưng chưa cập nhật compiler, bạn sẽ xác định phiên bản rustc tối thiểu và trình tự nâng cấp toolchain như thế nào?
Khi thư viện đang dùng Edition 2021 còn binary chuyển sang Edition 2024, bạn sẽ giải thích vì sao các crate vẫn có thể liên kết và trao đổi API với nhau ra sao?
Một nhóm định đổi edition bằng cách sửa manifest rồi coi mọi code cũ đã tự tương thích, bạn sẽ xây quy trình với cargo fix --edition, cargo test và rà soát thủ công thế nào?
Khi cargo fix --edition tạo các chỉnh sửa để giữ nguyên hành vi cũ, bạn sẽ giải thích vì sao nhóm không nên mặc nhiên coi chúng là thiết kế tối ưu cho Edition 2024?
Một biến hoặc function được đặt tên gen trong mã cũ gặp vấn đề khi chuyển edition; bạn sẽ dùng tài liệu keyword và raw identifier để xác định hướng sửa như thế nào?
Một module FFI dùng extern block không ghi unsafe, bạn sẽ xác minh yêu cầu của Edition 2024 và phân biệt tính an toàn của từng khai báo bên trong như thế nào?
Khi một crate dùng thuộc tính như no_mangle và gặp lint về unsafe attributes trong đợt migration, bạn sẽ đánh giá ranh giới bảo đảm an toàn cần được lập luận ra sao?
Một đoạn code dùng if let gắn với temporary có destructor và hành vi drop khác sau chuyển edition; bạn sẽ thiết kế test để quan sát phạm vi sống của temporary như thế nào?
Một câu lệnh match sử dụng reference patterns phức tạp bị từ chối sau khi chuyển Edition 2024; bạn sẽ lần theo match ergonomics và sửa pattern mà giữ ý nghĩa như thế nào?
Một function trả về impl Trait chứa lifetime có thể bị ảnh hưởng bởi quy tắc capture mới của Edition 2024; bạn sẽ phân tích type parameters và lifetime được capture ra sao?
Một nhóm thấy dự án ở edition mới nhưng dependency crate vẫn dùng edition cũ; bạn sẽ tách nghĩa của edition khỏi phiên bản compiler và khả năng dùng thư viện như thế nào?
Một maintainer muốn biết một cảnh báo migration đến từ edition lint hay lỗi logic vốn có, bạn sẽ xác định nguồn lint và tái hiện trên hai cấu hình edition ra sao?
Một thành viên cho rằng đổi edition tự động nâng version của tất cả dependencies, bạn sẽ phân biệt cargo update, lockfile và trường edition trong manifest như thế nào?
Khi thử chuyển một crate sang Edition 2024, bạn sẽ lên danh sách regression test nào cho parse, scope, drop order và public API trước khi kết luận tương thích?
Trong một hàm Rust nhận số nguyên nhưng không biết kích thước dữ liệu, bạn sẽ chọn i32, u64 hay usize theo những tiêu chí nào thay vì chỉ để compiler suy luận?
Khi khai báo let x = 1 rồi gán x = 2 không thành công, bạn sẽ giải thích bất biến của binding và phân biệt mut với shadowing như thế nào?
Một biến ban đầu là chuỗi rồi được shadow thành số đã parse, bạn sẽ so sánh thay đổi type bằng shadowing với phép gán lên mutable binding ra sao?
Một tuple chứa số, boolean và string slice được truyền giữa các hàm, bạn sẽ chọn destructuring hay truy cập bằng index theo độ rõ của API như thế nào?
Khi một function có thể thất bại khi đổi i64 sang u8, bạn sẽ so sánh ép kiểu bằng as với TryFrom và quy tắc xử lý lỗi ra sao?
Một developer dùng phép chia nguyên rồi mong nhận phần thập phân, bạn sẽ mô tả cách Rust chọn phép toán theo kiểu operand và cách thiết kế test để tránh sai sót như thế nào?
Khi tính tổng số lớn có nguy cơ integer overflow, bạn sẽ đánh giá checked_add, saturating_add, wrapping_add và điều kiện debug/release như thế nào?
Một dữ liệu ngoại vi cần số byte trong buffer, bạn sẽ giải thích vì sao chỉ số slice dùng usize và cách chuyển từ các kiểu integer khác sao cho an toàn ra sao?
Một chương trình cần biểu diễn một ký tự Unicode độc lập, bạn sẽ so sánh char, u8 và &str theo giá trị, kích thước và encoding như thế nào?
Một function không có câu lệnh return nhưng kết thúc bằng một biểu thức, bạn sẽ giải thích giá trị của block expression và tác động khi thêm dấu chấm phẩy ra sao?
Khi một hàm được khai báo trả () nhưng tác giả nghĩ nó trả giá trị của lệnh cuối, bạn sẽ dùng kiểu unit và biểu thức để chẩn đoán lỗi thế nào?
Một closure đóng trên biến từ scope ngoài trong phép lọc dữ liệu, bạn sẽ phân biệt capture bằng mượn, mutable borrow và move theo trường hợp dùng như thế nào?
Khi thiết kế dữ liệu với mảng [T; N] và Vec<T>, bạn sẽ chọn mô hình nào dựa trên độ dài tại compile time và nhu cầu thay đổi runtime?
Một biến bool được tạo từ phép so sánh rồi dùng trong if, bạn sẽ giải thích vì sao Rust không tự chuyển số nguyên thành boolean như một số ngôn ngữ khác?
Khi một hàm dùng diverging expression như panic! hoặc loop không thoát trong nhánh match, bạn sẽ giải thích cách kiểu never tương tác với kỳ vọng kiểu của nhánh ra sao?
Một type alias đặt tên mới cho một kiểu số nhưng cần phân biệt hai đơn vị nghiệp vụ, bạn sẽ so sánh alias với newtype struct như thế nào?
Một dữ liệu có nhiều trường tùy chọn được biểu diễn bằng tuple dài, bạn sẽ quyết định khi nào nên thay bằng struct có tên trường rõ ràng?
Khi một function nhận tham số generic nhưng code dùng literal số có thể gây ambiguous type, bạn sẽ dựa vào type annotations và constraints để chẩn đoán ra sao?
Một function nhận String rồi caller không dùng được biến cũ, bạn sẽ giải thích move semantics và lựa chọn giữa chuyển quyền sở hữu với mượn như thế nào?
Khi một String được gán sang biến khác nhưng không tạo bản sao buffer, bạn sẽ phân biệt move với deep clone và tác động tới chi phí bộ nhớ ra sao?
Một số nguyên i32 vẫn dùng được sau khi gán sang biến mới, bạn sẽ phân tích trait Copy và lý do String không có hành vi giống vậy như thế nào?
Khi cần nhân bản một object sở hữu Vec và String bên trong, bạn sẽ cân nhắc Clone và thiết kế API để tránh copy dữ liệu lớn không cần thiết ra sao?
Một function trả về giá trị String đã tạo trong thân, bạn sẽ mô tả cách quyền sở hữu được chuyển cho caller mà không phụ thuộc vào biến local sống lâu ra sao?
Khi một Vec bị đưa vào thread hoặc function khác theo giá trị, bạn sẽ xác định nơi ownership đi tới và cách trao lại dữ liệu nếu caller còn cần như thế nào?
Một struct chứa trường tên kiểu String bị move ra khỏi instance, bạn sẽ giải thích partial move và các giới hạn khi tiếp tục dùng instance như thế nào?
Khi một type implement Drop và có nhiều trường sở hữu resource, bạn sẽ phân tích thứ tự dọn dẹp theo scope và giới hạn của việc move từng field ra sao?
Một struct được dùng làm return value và developer lo copy toàn bộ byte, bạn sẽ phân biệt move ở cấp ngữ nghĩa với chiến lược tối ưu hóa bộ nhớ của compiler ra sao?
Khi dùng std::mem::take để rút String ra khỏi một trường mutable, bạn sẽ giải thích giá trị thay thế và lợi ích so với move trực tiếp như thế nào?
Một buffer cần được tái sử dụng trong vòng lặp mà helper đang nhận nó theo value, bạn sẽ đề xuất sửa signature để tránh mất ownership ngoài ý muốn ra sao?
Một API lưu String trong struct nhưng nhận đối số &str, bạn sẽ giải thích vì sao cần tạo owned value khi lưu lâu hơn lời gọi như thế nào?
Khi builder tiêu thụ self trong mỗi method, bạn sẽ mô tả lợi ích của owned chaining và điểm bất tiện khi caller muốn dùng lại builder ra sao?
Một builder khác nhận &mut self và trả &mut Self, bạn sẽ so sánh với thiết kế consume self xét về khả năng chain và giữ ownership như thế nào?
Một struct đại diện file handle được đưa qua nhiều tầng hàm, bạn sẽ quyết định tầng nào chịu trách nhiệm đóng và cách biểu đạt trách nhiệm bằng ownership thế nào?
Khi muốn cấm hai nơi cùng sở hữu một tài nguyên độc quyền, bạn sẽ tận dụng move semantics để thiết kế API hạn chế invalid state như thế nào?
Một function chỉ đọc String nhưng khai tham số String, bạn sẽ đánh giá tác động của signature tới khả năng tái sử dụng biến ở caller ra sao?
Khi một giá trị có Drop bị đưa vào closure move, bạn sẽ giải thích lúc nào closure sở hữu giá trị và điều gì quyết định lúc destructor chạy?
Một developer gọi std::mem::forget trên tài nguyên và nghĩ đó là cách đóng an toàn, bạn sẽ phân tích khác biệt giữa bỏ qua Drop và giải phóng tài nguyên như thế nào?
Một function cần chuyển dữ liệu từ Option<String> trong struct mà vẫn để lại trạng thái hợp lệ, bạn sẽ sử dụng Option::take và phân tích thay đổi ownership ra sao?
Khi struct có tham chiếu tới dữ liệu ngoài và được move giữa các biến, bạn sẽ phân biệt việc di chuyển struct với thời gian sống của dữ liệu nó đang mượn thế nào?
Một chương trình bị double-free trong thư viện native nhưng phần Rust safe không cho copy ownership, bạn sẽ phân tích ranh giới kiểm soát của Rust và trách nhiệm FFI như thế nào?
Khi thiết kế một cache chứa giá trị lớn, bạn sẽ chọn sở hữu trực tiếp, mượn từ caller hay tham chiếu đếm theo các ràng buộc vòng đời nào?
Một function chỉ cần đọc nội dung Vec của caller, bạn sẽ chọn &[T] hay Vec<T> trong chữ ký và giải thích lợi ích của việc mượn ra sao?
Khi một function muốn sửa phần tử của slice, bạn sẽ mô tả vì sao cần &mut [T] và phạm vi độc quyền của borrow kéo dài đến đâu?
Một developer tạo hai &mut tới cùng biến trong cùng thời điểm, bạn sẽ giải thích quy tắc aliasing và cách chia công việc thành các scope tuần tự thế nào?
Một chương trình có nhiều & tham chiếu bất biến rồi cố tạo &mut trong khi chúng còn được dùng, bạn sẽ giải thích lý do borrow checker từ chối như thế nào?
Một function mượn mutable reference nhưng không dùng lại về sau, bạn sẽ giải thích non-lexical lifetimes cho phép kết thúc borrow trước dấu ngoặc scope ra sao?
Khi gọi Vec::push trong lúc còn giữ tham chiếu tới một phần tử của Vec, bạn sẽ giải thích nguy cơ reallocation và cách sửa theo index hoặc scope thế nào?
Một struct muốn đồng thời mượn mutable hai trường độc lập, bạn sẽ mô tả khi nào borrow checker có thể chứng minh chúng không chồng lấn như thế nào?
Khi muốn lấy hai mutable references từ hai vị trí khác nhau trong slice, bạn sẽ dùng split_at_mut hoặc phương pháp được kiểm soát thế nào?
Một function nhận &String thay vì &str làm API khó dùng với string literals, bạn sẽ giải thích deref coercion và lựa chọn signature tổng quát hơn ra sao?
Một helper nhận &Vec<i32> dù chỉ truy cập phần tử theo thứ tự, bạn sẽ cân nhắc &[i32] để mở rộng nguồn dữ liệu đầu vào như thế nào?
Khi cần truyền mutable borrow vào helper liên tục, bạn sẽ thiết kế thời điểm tái mượn và tránh giữ borrow dài hơn cần thiết ra sao?
Một closure mượn mutable biến ngoài làm lỗi khi truy cập biến trong lúc closure còn được sử dụng, bạn sẽ phân tích thời gian sống của borrow và kiểu FnMut như thế nào?
Một hàm trả tham chiếu tới phần tử trong HashMap và caller muốn chèn thêm entry trước khi dùng kết quả, bạn sẽ giải thích xung đột borrow ra sao?
Khi một function nhận &mut T rồi muốn trả &T từ cùng đối tượng, bạn sẽ thiết kế lifetime và thứ tự mượn để không tạo alias mutable trái phép thế nào?
Một API chứa RefCell<T> cho phép mutable borrow ở runtime, bạn sẽ so sánh kiểm tra borrow động với &mut T ở compile time theo rủi ro nào?
Một developer gọi borrow_mut hai lần trên cùng RefCell trước khi thả guard, bạn sẽ giải thích tình huống panic và cách thu hẹp scope như thế nào?
Khi code dùng Rc<RefCell<T>> để chia sẻ mutable state, bạn sẽ phân tích những bảo đảm không còn được kiểm tra tĩnh và giới hạn thread-safety ra sao?
Một chương trình sử dụng Mutex<T> để chia sẻ mutable data giữa thread, bạn sẽ phân biệt bảo vệ độc quyền qua lock guard với &mut T thông thường thế nào?
Một function nhận &mut String rồi gọi phương thức tạo một &str tới buffer, bạn sẽ giải thích lúc nào có thể sửa tiếp String và tại sao?
Khi mutable reference được reborrow cho một function con, bạn sẽ giải thích vì sao caller không thể dùng reference gốc đồng thời trong thời gian mượn con như thế nào?
Một người giải thích rằng borrow checker chỉ ngăn lỗi syntax mà không liên quan memory safety, bạn sẽ dùng ví dụ mutation gây invalid reference để phản biện ra sao?
Khi một API chỉ cần xem một phần của array, bạn sẽ dùng slice borrowing thay vì copy toàn bộ array và kiểm tra boundary như thế nào?
Một iterator mượn &mut collection trong vòng for, bạn sẽ phân tích vì sao chèn hoặc xóa qua chính collection ở giữa vòng lặp không hợp lệ ra sao?
Một function trả về &mut của trường trong self, bạn sẽ xác định hạn chế đối với việc truy cập các trường khác của self trong lúc reference được giữ như thế nào?
Một hàm nhận hai &str và trả &str được viết thiếu lifetime annotations, bạn sẽ giải thích vì sao compiler cần biết mối quan hệ giữa input và output ra sao?
Khi viết một hàm chọn chuỗi dài hơn giữa hai tham chiếu, bạn sẽ dùng lifetime parameter để ràng buộc kết quả mà không hứa nó sống lâu hơn inputs như thế nào?
Một developer cho rằng lifetime annotation giúp dữ liệu thật tồn tại lâu hơn, bạn sẽ phân biệt ký pháp kiểm tra mượn với thời điểm tài nguyên được tạo và hủy ra sao?
Một function tạo String local rồi trả &str tới nội dung của nó, bạn sẽ giải thích lỗi dangling reference và các lựa chọn thay đổi return type thế nào?
Một struct giữ &str trỏ tới dữ liệu do caller quản lý, bạn sẽ mô tả lifetime parameter trên struct và giới hạn đối tượng chứa được sử dụng ra sao?
Khi thiết kế một struct sở hữu String thay vì mượn &str, bạn sẽ cân nhắc giảm độ phức tạp lifetime so với chi phí cấp phát như thế nào?
Một phương thức có &self và trả &str trỏ tới một trường, bạn sẽ giải thích quy tắc lifetime elision liên hệ kết quả với self ra sao?
Một API trả &str trỏ tới static string literal, bạn sẽ giải thích nghĩa &'static str và khác biệt với việc cấp phát String tại runtime như thế nào?
Một object được đặt trong biến static nhưng nội dung bên trong được tạo động từ request, bạn sẽ giải thích vì sao không thể mặc nhiên gắn mọi borrow của nó với 'static?
Khi một function muốn trả một reference chọn từ hai đầu vào mà chỉ một input có thời gian sống dài, bạn sẽ thiết kế ràng buộc lifetime an toàn như thế nào?
Một iterator cho phép duyệt qua phần tử mượn từ collection, bạn sẽ mô tả quan hệ lifetime giữa iterator và collection trong API ra sao?
Khi cần xử lý dòng dữ liệu theo từng chunk, bạn sẽ tránh trả tham chiếu tới buffer tạm đã bị thay đổi ở vòng tiếp theo như thế nào?
Một struct tự chứa cả String sở hữu và &str mượn vào chính String đó gây khó khăn, bạn sẽ giải thích self-referential borrowing và các thiết kế thay thế nào?
Một function dùng tham chiếu tới dữ liệu stack trong closure có thể được lưu và gọi sau scope, bạn sẽ phân tích các điều kiện về ownership và lifetime như thế nào?
Một team thấy thông báo compiler về lifetime may not live long enough, bạn sẽ hướng dẫn cách truy theo nguồn reference, thời điểm drop và escape path để sửa nguyên nhân gốc ra sao?
Một API trả impl Iterator<Item=&T> từ phương thức &self, bạn sẽ mô tả ràng buộc lifetime ẩn ở return value và cách thử tình huống caller giữ iterator ra sao?
Khi một struct có hai borrowed fields với thời gian sống độc lập, bạn sẽ quyết định dùng một hay nhiều lifetime parameters theo yêu cầu API như thế nào?
Một developer thay tất cả references bằng owned Strings để dập lỗi lifetime, bạn sẽ đánh giá cái được và chi phí memory/copy trước khi chấp nhận thay đổi ra sao?
Một API kết nối có trạng thái Disconnected, Connected và Closed, bạn sẽ dùng enum để biểu diễn các trạng thái và ngăn tổ hợp field không hợp lệ như thế nào?
Khi kết quả truy vấn có thể không tồn tại nhưng không phải lỗi hệ thống, bạn sẽ chọn Option<T> hay Result<T,E> dựa trên ngữ nghĩa nào?
Một hàm validate input trả về thành công hoặc thông tin lỗi chi tiết, bạn sẽ thiết kế enum lỗi thay vì string tùy ý theo các trường hợp nào?
Một enum có variant chứa dữ liệu khác nhau, bạn sẽ dùng match để xử lý exhaustive và tận dụng compiler khi thêm variant mới ra sao?
Một state machine đang lưu ba cờ bool với nhiều tổ hợp vô nghĩa, bạn sẽ chuyển sang một enum có dữ liệu gắn theo trạng thái để tránh invalid states như thế nào?
Khi một struct cần trường tùy chọn mà caller có thể bỏ trống, bạn sẽ chọn Option<T> thay cho sentinel tự đặt theo các lợi ích nào?
Một API phân biệt Empty, Loading, Loaded(data) và Failed(error), bạn sẽ tổ chức variants cùng transition rules để tránh state không hợp lệ ra sao?
Một builder yêu cầu tên trước khi build instance hoàn chỉnh, bạn sẽ so sánh runtime validation với thiết kế type-state generic theo mức phức tạp nào?
Khi struct có các trường public cho phép caller thay đổi sai invariant, bạn sẽ chọn visibility và constructor để bảo vệ hợp đồng như thế nào?
Một struct chứa Vec<T> và muốn mượn dữ liệu ra bên ngoài dưới dạng slice, bạn sẽ thiết kế accessor để không lộ khả năng sửa storage ngoài ý muốn ra sao?
Khi chuyển một state enum từ Pending sang Done và cần chuyển quyền sở hữu payload, bạn sẽ dùng match cùng std::mem::replace hoặc take thế nào?
Một API cần phân biệt ID sản phẩm và ID đơn hàng dù đều là u64, bạn sẽ dùng newtype wrappers để làm rõ trách nhiệm loại dữ liệu ra sao?
Một enum có nhiều variants mà code chỉ quan tâm một variant, bạn sẽ cân nhắc if let so với match và giới hạn tính exhaustive như thế nào?
Một báo cáo lỗi cho biết một biến vẫn có giá trị sau khi đã move vào enum variant, bạn sẽ kiểm tra kiểu Copy và việc pattern binding có move hay borrow như thế nào?
Một payload enum rất lớn được truyền nhiều lần, bạn sẽ cân nhắc borrowed payload, Box hoặc owned variant với các đánh đổi nào?
Khi một struct dùng Default để tạo trạng thái ban đầu, bạn sẽ kiểm tra những invariants nào để tránh giá trị default không an toàn về mặt nghiệp vụ?
Một developer dùng wildcard _ trong match state machine và vô tình bỏ qua variant mới, bạn sẽ cân nhắc khi nào nên liệt kê tường minh từng variant như thế nào?
Khi muốn thiết kế trạng thái transaction theo hướng chỉ cho commit sau khi validate, bạn sẽ mô tả khả năng tách type/constructor để compiler loại bỏ thao tác không hợp lệ ra sao?
Một enum biểu diễn thông điệp mạng kèm dữ liệu, bạn sẽ thiết kế pattern matching để không clone payload khi chỉ cần đọc và ghi log như thế nào?
Khi một API cho phép người dùng tự tạo struct với field tùy ý, bạn sẽ đánh giá khả năng thay bằng constructor riêng và getters để bảo đảm invariant ra sao?
Một thư viện cần hàm dùng được với nhiều kiểu có thể in debug, bạn sẽ chọn generic bound T: Debug thay vì một enum kiểu đầu vào như thế nào?
Khi viết trait cho phép chuyển đổi một giá trị thành dạng chuẩn hóa, bạn sẽ chọn associated type hay generic parameter theo mục tiêu API ra sao?
Một function generic đòi nhiều trait bounds và signature trở nên khó đọc, bạn sẽ dùng where clause để tăng tính dễ hiểu như thế nào?
Khi hai trait cùng định nghĩa method cùng tên và type cài cả hai, bạn sẽ sử dụng cú pháp fully qualified để gọi đúng implementation ra sao?
Một trait có default method và một struct cần override hành vi, bạn sẽ thiết kế override mà không phá contract được trait mô tả như thế nào?
Một developer viết impl trait cho kiểu từ crate ngoài nhưng compiler từ chối, bạn sẽ giải thích orphan rule và phương án newtype wrapper như thế nào?
Một public API trả impl Iterator thay vì Box<dyn Iterator>, bạn sẽ so sánh static dispatch, concrete type ẩn và giới hạn lựa chọn implementation ra sao?
Một plugin system cần lưu nhiều kiểu triển khai chung một trait trong collection, bạn sẽ chọn trait objects và mô tả điều kiện object safety như thế nào?
Một trait có method generic rồi muốn dùng dyn Trait, bạn sẽ kiểm tra tính dyn-compatible và các cách tách interface ra sao?
Khi custom type implement Display để xuất chuỗi cho user, bạn sẽ phân biệt Display với Debug và chuẩn lỗi của fmt::Result như thế nào?
Một struct chứa reference và được derive Clone, bạn sẽ giải thích ý nghĩa của clone đối với reference bên trong và khi nào cần owned copy thực sự?
Một function nhận T: AsRef<str> để làm việc với nhiều kiểu string, bạn sẽ so sánh AsRef, Into và Borrow theo hợp đồng API như thế nào?
Một API nhận impl Into<String> rồi lưu String, bạn sẽ đánh giá sự thuận tiện của caller so với quyền sở hữu và chi phí chuyển đổi ra sao?
Một iterator adapter muốn hoạt động với dữ liệu generic và không cần allocation, bạn sẽ xác định các trait bounds tối thiểu dựa trên operation dùng như thế nào?
Một team muốn auto-derive Eq và Hash cho struct có trường mutable nội bộ, bạn sẽ phân tích invariant khi dùng struct làm key trong HashMap như thế nào?
Một API public có blanket implementation cho mọi T thỏa một trait, bạn sẽ cân nhắc coherence và khả năng mở rộng implementation trong tương lai ra sao?
Một chương trình nhận dòng dữ liệu tăng dần mà không biết trước số phần tử, bạn sẽ chọn Vec<T> hay array cố định và cân nhắc phân bổ bộ nhớ như thế nào?
Khi một Vec cần thêm hàng nghìn phần tử, bạn sẽ dùng reserve hoặc with_capacity theo hiểu biết về capacity và length ra sao?
Một developer gọi vec.remove(0) nhiều lần để xử lý queue, bạn sẽ đánh giá chi phí dịch chuyển phần tử và cân nhắc VecDeque như thế nào?
Một chương trình cần lấy và xóa phần tử cuối Vec, bạn sẽ so sánh pop với remove theo mặt độ phức tạp và kiểu kết quả như thế nào?
Khi muốn dùng một vùng liên tiếp của Vec mà không sở hữu dữ liệu riêng, bạn sẽ thiết kế API nhận &[T] và kiểm tra giới hạn chỉ số ra sao?
Một function duyệt mutable từng phần tử Vec, bạn sẽ chọn iter_mut và mô tả quyền mượn collection trong thời gian iterator tồn tại như thế nào?
Một consumer muốn lấy ownership từng phần tử của Vec, bạn sẽ giải thích into_iter và khác biệt với iter hoặc iter_mut như thế nào?
Một HashMap cần đếm số lần xuất hiện của các từ khóa, bạn sẽ dùng entry API để tránh tra cứu trùng lặp như thế nào?
Một HashMap đang có value thuộc quyền sở hữu map, bạn sẽ phân biệt get, get_mut và remove xét về borrow và move như thế nào?
Một developer giữ reference tới value của HashMap rồi muốn thêm key mới, bạn sẽ giải thích xung đột với mutable borrow của map ra sao?
Một ứng dụng cần lưu tập ID duy nhất không quan tâm value đi kèm, bạn sẽ cân nhắc HashSet thay vì HashMap theo API và chi phí như thế nào?
Khi logic phụ thuộc thứ tự phần tử được duyệt từ HashMap, bạn sẽ đánh giá rủi ro giả định thứ tự ổn định và lựa chọn BTreeMap như thế nào?
Một chương trình cần trả về kết quả theo thứ tự key đã sắp, bạn sẽ so sánh BTreeMap với HashMap cộng bước sort ra sao?
Một Vec đang được duyệt và cần xóa các phần tử không hợp lệ, bạn sẽ dùng retain để tránh lỗi borrow và sai lệch chỉ số như thế nào?
Một ứng dụng gom nhiều dữ liệu String thành một chuỗi, bạn sẽ cân nhắc push_str với format! lặp đi lặp lại để giảm cấp phát như thế nào?
Khi một slice được tạo từ Vec bằng range, bạn sẽ thiết kế kiểm tra bounds và tránh panic ngoài ý muốn do input người dùng như thế nào?
Một thao tác xử lý mảng cần chia hai nửa và sửa độc lập, bạn sẽ dùng split_at_mut để thỏa quy tắc aliasing ra sao?
Khi HashMap dùng String keys nhưng truy vấn bằng &str, bạn sẽ giải thích khả năng borrowed lookup và tránh cấp phát key mới như thế nào?
Một nhóm muốn cache lookup bằng HashMap nhưng key thuộc kiểu mutable có hash thay đổi, bạn sẽ xác định hợp đồng Eq/Hash để tránh lỗi logic ra sao?
Một data pipeline có yêu cầu dùng stack và queue luân phiên, bạn sẽ chọn Vec hay VecDeque cho từng pattern thao tác dựa trên độ phức tạp nào?
Một hàm nhận dữ liệu chuỗi để chỉ đọc, bạn sẽ chọn &str hay String trong signature nhằm cho phép cả string literal và owned String như thế nào?
Khi một String được truyền đi theo value rồi caller muốn dùng tiếp, bạn sẽ cân nhắc dùng &str, &String hoặc clone theo mục tiêu API ra sao?
Một developer dùng string[index] để lấy ký tự thứ hai và bị từ chối, bạn sẽ giải thích lý do UTF-8 và giới hạn của byte indexing như thế nào?
Khi cần tìm chuỗi con bằng chỉ số byte trong String, bạn sẽ xác minh UTF-8 character boundary trước khi cắt như thế nào?
Một chuỗi chứa emoji được đo len lớn hơn số glyph người dùng thấy, bạn sẽ phân biệt byte, Unicode scalar value và grapheme cluster ra sao?
Khi duyệt qua tiếng Việt có dấu, bạn sẽ chọn bytes, chars hay giải pháp phân đoạn grapheme tùy theo yêu cầu sản phẩm như thế nào?
Một API nhận &str và cần biến đổi thêm ở cuối, bạn sẽ phân biệt to_string với to_owned và mục tiêu cấp phát String như thế nào?
Khi một buffer String bị clear nhưng capacity vẫn có thể giữ nguyên, bạn sẽ mô tả phân biệt length, capacity và chính sách tái sử dụng như thế nào?
Một chuỗi được sinh từ dữ liệu nhị phân chưa chắc là UTF-8, bạn sẽ cân nhắc String::from_utf8 so với from_utf8_lossy trong xử lý lỗi ra sao?
Khi ghép nhiều chuỗi bằng toán tử +, bạn sẽ giải thích quyền sở hữu của operand đầu và lý do không thể mặc định tái sử dụng nó như thế nào?
Một ứng dụng parse lệnh theo dấu phẩy với split và collect, bạn sẽ cân nhắc iterator lazy cùng các phần tử &str mượn từ input như thế nào?
Một hàm trả &str con của String do caller cung cấp, bạn sẽ mô tả lifetime trả về liên quan tới input và các thao tác nào có thể làm invalid borrow ra sao?
Một library cần biểu diễn chuỗi có thể borrowed hoặc owned tùy trường hợp, bạn sẽ đánh giá Cow<str> và các trade-off API như thế nào?
Khi dùng format! tạo thông báo lỗi, bạn sẽ phân biệt chuỗi được cấp phát với cách ghi trực tiếp vào io::Write để giảm allocation như thế nào?
Một ứng dụng phải phân biệt chuẩn hóa Unicode với byte equality của &str, bạn sẽ xác định yêu cầu nghiệp vụ trước khi so sánh chuỗi như thế nào?
Một hàm tìm phần tử trong collection có thể không thấy kết quả, bạn sẽ chọn Option<T> hay Result<T,E> dựa trên việc thiếu dữ liệu có phải lỗi hay không?
Khi viết hàm đọc file có thể thất bại, bạn sẽ dùng Result<T,E> để giữ thông tin lỗi thay vì trả giá trị sentinel như thế nào?
Một developer gọi unwrap trên Result trong đường xử lý request và chương trình panic, bạn sẽ đề xuất cách chuyển sang match hoặc ? ra sao?
Khi nào expect có ích hơn unwrap trong mã ví dụ hoặc invariant đã được chứng minh, và bạn sẽ cân nhắc rủi ro panic cho ứng dụng production thế nào?
Một hàm trả Result<String, Error> gọi nhiều thao tác I/O, bạn sẽ dùng dấu ? để lan truyền lỗi và giải thích yêu cầu về chuyển đổi error type ra sao?
Một function trả Result với custom enum Error nhưng gọi thư viện tạo io::Error, bạn sẽ thiết kế From conversion hoặc map_err như thế nào?
Một API parse số từ input người dùng, bạn sẽ giữ lại ParseIntError và ngữ cảnh input trong thông báo mà không làm mất nguyên nhân gốc ra sao?
Một caller muốn dùng giá trị mặc định khi Option là None, bạn sẽ so sánh unwrap_or và unwrap_or_else về thời điểm tính fallback như thế nào?
Khi phải biến Option<T> thành Result<T,E> để trả thông báo thiếu dữ liệu, bạn sẽ sử dụng ok_or hay ok_or_else theo tiêu chí nào?
Một hàm có Result<Option<T>,E> nhưng caller muốn Option<Result<T,E>>, bạn sẽ giải thích vai trò của transpose bằng tình huống nào?
Một iterator trả Result<T,E> cho từng phần tử và cần dừng tại lỗi đầu tiên, bạn sẽ dùng collect::<Result<Vec<_>,_>>() và giải thích kết quả ra sao?
Khi viết một chương trình CLI, bạn sẽ quyết định trả Result từ main hay chủ động chọn exit code và in lỗi theo các yêu cầu nào?
Một nhóm dùng panic! cho lỗi đọc cấu hình do user cung cấp, bạn sẽ phân biệt unrecoverable invariant với lỗi vận hành có thể xử lý như thế nào?
Một function bắt lỗi rồi chuyển tất cả thành một String chung, bạn sẽ đánh giá việc mất kiểu lỗi và khả năng phục hồi của caller ra sao?
Một thư viện muốn public error enum đủ ổn định để consumer match, bạn sẽ thiết kế variants và cân nhắc tác động của việc thêm variant mới thế nào?
Một ứng dụng cần thêm context vào lỗi ở nhiều tầng nhưng muốn giữ error source, bạn sẽ mô tả thiết kế kiểu lỗi và std::error::Error như thế nào?
Khi try block không có trong code đang viết, bạn sẽ xây chuỗi match và ? để xử lý nhiều kết quả có thể lỗi mà vẫn dễ đọc như thế nào?
Một function trả Option nhưng dùng ? trên Result ở một bước trong thân, bạn sẽ giải thích sự khác nhau của residual/return type và cách điều chỉnh API ra sao?
Khi caller không thể phục hồi sau lỗi cấu hình bắt buộc, bạn sẽ so sánh thông báo lỗi rõ ràng với một panic mơ hồ và chính sách kết thúc chương trình như thế nào?
Một API xử lý nhiều phần tử và muốn trả tất cả lỗi validation thay vì dừng ngay, bạn sẽ cân nhắc thu thập lỗi và điều kiện sử dụng ? như thế nào?
Khi một dự án có nhiều module, bạn sẽ tổ chức mod, use và visibility pub như thế nào để tách API public khỏi implementation details?
Một developer thấy module con truy cập được private item của module cha nhưng crate ngoài không thể, bạn sẽ giải thích quy tắc module privacy như thế nào?
Một thư viện muốn public một type qua đường import ngắn mà giữ module nội bộ, bạn sẽ dùng pub use để re-export và kiểm soát API như thế nào?
Khi một test cần truy cập hàm private để kiểm tra thuật toán nội bộ, bạn sẽ tổ chức unit tests trong module và integration tests ngoài crate theo giới hạn nào?
Một package có file tests/ và test trong source, bạn sẽ phân biệt chúng về phạm vi nhìn thấy, môi trường biên dịch và API mục tiêu như thế nào?
Khi test cho hàm thuần nhận cả trường hợp hợp lệ và biên, bạn sẽ dùng assertion macros và thiết kế dữ liệu kiểm thử để tránh phụ thuộc thứ tự test như thế nào?
Một crate có feature flag bật tùy chọn runtime path, bạn sẽ dùng cfg và cargo test --features thế nào để không bỏ sót nhánh được biên dịch?
Một member dùng cargo doc --open để xem API nhưng tài liệu thiếu ví dụ lỗi, bạn sẽ thêm rustdoc comments và doctests theo hợp đồng nào?
Một nhóm muốn dùng macro_rules! cho code lặp lại nhưng chưa chắc cần macro, bạn sẽ so sánh với function và generics để chọn công cụ đơn giản hơn như thế nào?
Khi mã Rust dựa vào external crate, bạn sẽ giải thích việc thêm Cargo dependencies và cách use đưa item vào scope mà không biến item thành public API ra sao?
Một crate có hàm public trả về type private của module, bạn sẽ đánh giá lỗi visibility trong public interface và chọn cách sửa như thế nào?
Khi ứng dụng chạy với nhiều compilation targets, bạn sẽ thiết kế conditional compilation sao cho kiểm thử không vô tình bỏ qua code trên OS khác như thế nào?
Một CLI đọc file cấu hình, parse các record và xây HashMap; bạn sẽ phân chia ownership giữa parser và storage để tránh clone không cần thiết nhưng không giữ dangling references như thế nào?
Một service Rust cần cache dữ liệu vừa đọc bằng Vec<String> rồi trả về slice cho caller; bạn sẽ thiết kế API đọc và mutate dữ liệu để borrow checker bảo vệ tính hợp lệ ra sao?
Một ứng dụng chuyển qua các trạng thái Loading, Ready và Failed khi nhận sự kiện, bạn sẽ kết hợp enum với Result để tránh nhiều bool khó kiểm soát như thế nào?
Khi một hàm xử lý String đầu vào gọi nhiều helper chỉ đọc và cuối cùng lưu kết quả, bạn sẽ quyết định chỗ nào mượn và chỗ nào chuyển ownership theo data flow ra sao?
Một game loop giữ Vec<Entity> và cần xóa các entity đã kết thúc trong lúc update, bạn sẽ chọn chiến lược retain, phân chia lượt xử lý hoặc indexing để tránh xung đột borrow như thế nào?
Một hệ thống tải dữ liệu có key lookup từ &str và map lưu String, bạn sẽ tổ chức lookup và insertion để cân bằng allocation, borrowing và tính rõ ràng của code ra sao?
Một library quản lý token cần phân biệt ID người dùng với ID phiên và ngăn nhầm lẫn khi truyền tham số, bạn sẽ kết hợp newtype cùng traits cơ bản như thế nào?
Một ứng dụng gặp lỗi lifetime khi muốn lưu reference đến dữ liệu được tạo trong function rồi trả về object, bạn sẽ phân tích khả năng đổi sang owned value hoặc thay đổi nơi quản lý dữ liệu ra sao?
Một nhóm nâng crate lên Edition 2024, trong khi code dùng if let, match reference và API FFI, bạn sẽ lập kế hoạch migration và kiểm thử bảo toàn hành vi cụ thể như thế nào?
Một chương trình đọc nhiều tệp và muốn không panic khi một tệp thiếu, bạn sẽ thiết kế Result, logging và chính sách tiếp tục hay dừng ở từng tầng như thế nào?
Một thư viện nhận dữ liệu user rồi chuyển qua nhiều structs, bạn sẽ thiết kế phạm vi lifetime và ownership sao cho public API dùng dễ mà vẫn an toàn bộ nhớ như thế nào?
Một parser cần trả kết quả trạng thái hợp lệ cho bước kế và bảo đảm không gọi bước commit khi validate lỗi, bạn sẽ kết hợp enum state, constructors và error types ra sao?
Một container tự viết cần hỗ trợ iteration an toàn, bạn sẽ cân nhắc Iterator, IntoIterator, borrowing và thời gian sống của phần tử được trả về như thế nào?
Một API xử lý danh sách số lớn cần hiệu năng nhưng caller vẫn cần dữ liệu gốc, bạn sẽ so sánh &[T], Vec<T> và iterator trong chữ ký cùng trade-off ra sao?
Khi một lỗi chỉ xuất hiện trên release profile sau khi chuyển edition, bạn sẽ tổ chức tái hiện, kiểm thử phạm vi drop và phân tích nguyên nhân thay vì gán ngay cho optimizer như thế nào?
