Với hàm generic Rust được gọi bằng hai kiểu cụ thể, compiler thường tạo mã thực thi theo cơ chế nào?
A. Đơn hình hóa cho các kiểu được sử dụng
B. Dispatch động qua trait object cho mọi kiểu
C. Boxing giá trị vào đối tượng ở runtime
D. Suy diễn kiểu lại mỗi lần hàm được gọi
Đáp án đúng: A

Hàm generic cần ràng buộc `T: Display + Clone` nhưng khai báo nhiều tham số nên muốn tách phần bound; cú pháp nào phù hợp?
A. Đặt ràng buộc trong nhánh match
B. Đặt ràng buộc trong khối unsafe
C. Đặt ràng buộc trong mệnh đề where
D. Đặt ràng buộc trong macro export
Đáp án đúng: C

Hàm thư viện muốn in `T` với placeholder `{}` của format!, bound nào cung cấp hành vi cần thiết?
A. Dùng trait std::fmt::Display cho T
B. Dùng trait std::fmt::Debug cho T
C. Dùng trait std::hash::Hash cho T
D. Dùng trait std::cmp::Ord cho T
Đáp án đúng: A

Trong trait Iterator, `type Item` mang ý nghĩa gì đối với từng kiểu triển khai?
A. Kiểu generic do caller chọn cho mỗi next
B. Kiểu phần tử liên kết với implementor
C. Kiểu đối tượng được đóng hộp khi lặp
D. Kiểu phần tử luôn suy ra từ usize
Đáp án đúng: B

Một kiểu tự định nghĩa muốn nhận cả String và &str bằng hai triển khai chuyển đổi riêng; cơ chế nào phù hợp?
A. Triển khai một Display cho cả hai đầu vào
B. Triển khai một Deref cho cả hai đầu vào
C. Triển khai một Iterator cho cả hai đầu vào
D. Triển khai From<String> và From<&str>
Đáp án đúng: D

Một tham số hàm khai báo `x: impl Read` cho phép caller truyền giá trị thuộc các kiểu nào?
A. Mỗi lời gọi bắt buộc nhận &dyn Read
B. Mỗi lời gọi bắt buộc nhận Box<dyn Read>
C. Mỗi lời gọi nhận kiểu cụ thể thỏa Read
D. Mỗi lời gọi chỉ nhận một kiểu Read toàn cục
Đáp án đúng: C

Hàm khai báo `-> impl Iterator<Item = u8>` có hai nhánh trả iterator thuộc hai kiểu concrete khác nhau; vấn đề gì?
A. Compiler tự chọn trait object cho hai nhánh
B. Compiler tự bọc hai nhánh bằng Rc<dyn Iterator>
C. Mọi iterator u8 đều có cùng kiểu concrete
D. Hai nhánh không cùng một kiểu trả về cụ thể
Đáp án đúng: D

API lưu `Box<dyn Draw>` và gọi draw qua đối tượng ở runtime; dạng phân phối lời gọi nào được sử dụng?
A. Dispatch động thông qua trait object
B. Dispatch tĩnh từ const generic N
C. Inline bắt buộc mọi hàm của trait
D. Chuyển trait object thành enum tự sinh
Đáp án đúng: A

Trait có phương thức `fn run<T>(&self, x: T)` không giới hạn `Self: Sized`; ảnh hưởng chính tới `dyn Trait` là gì?
A. Method generic được gọi bằng vtable đa hình
B. Rust tự chọn một T cố định cho mọi object
C. Method được đổi thành associated constant
D. Trait không đáp ứng điều kiện dyn compatibility
Đáp án đúng: D

Một trait cần có phương thức factory `fn create() -> Self` nhưng vẫn muốn các method khác dùng qua dyn; nên ràng buộc factory thế nào?
A. Thêm where Self: Clone cho factory
B. Thêm where Self: Send cho factory
C. Thêm where Self: Sized cho factory
D. Thêm where Self: Sync cho factory
Đáp án đúng: C

Trong trait, muốn associated type phụ thuộc một lifetime được cung cấp khi sử dụng; tính năng nào diễn đạt?
A. Dùng generic associated type với lifetime
B. Dùng constant associated type cho lifetime
C. Dùng type alias cục bộ trong một method
D. Dùng trait object tự suy diễn mọi lifetime
Đáp án đúng: A

Một callback phải chấp nhận `&str` với mọi lifetime thích hợp thay vì một lifetime cố định; bound nào diễn đạt?
A. Dùng Fn(&'static str) trong bound
B. Dùng Fn(String) để tự mượn dữ liệu
C. Dùng for<'a> Fn(&'a str) trong bound
D. Dùng Fn(&mut String) cho mọi đầu vào
Đáp án đúng: C

Crate muốn triển khai trait của thư viện ngoài cho kiểu cũng từ thư viện ngoài; quy tắc nào thường ngăn điều này?
A. Orphan rule của trait coherence
B. Borrow checker về tham chiếu tạm
C. Lifetime elision cho tham số hàm
D. Quy tắc Send của một thread riêng
Đáp án đúng: A

Crate có blanket impl `impl<T: Debug> Show for T`, sau đó thêm impl Show riêng cho String; lỗi nào có thể xuất hiện?
A. String phải tự đổi sang trait object
B. Blanket impl chỉ chạy sau khi build
C. Hai triển khai trait chồng lấn nhau
D. Generic impl chỉ được dùng trong test
Đáp án đúng: C

Một trait `Report: std::fmt::Debug` được định nghĩa; kiểu implement Report cần đáp ứng thêm điều gì?
A. Đồng thời triển khai trait Display
B. Đồng thời triển khai trait Clone
C. Đồng thời triển khai trait Debug
D. Đồng thời triển khai trait Default
Đáp án đúng: C

Trait dùng `const LIMIT: usize;` và yêu cầu implementor cung cấp giá trị; đó là thành phần nào?
A. Associated constant của một trait
B. Generic const chỉ tồn tại trên hàm
C. Static mutable biến trong trait object
D. Field dữ liệu được lưu trong trait
Đáp án đúng: A

Hàm nhận tham chiếu `&T` và muốn cho phép cả giá trị `str` không Sized; bound nào cần cân nhắc?
A. Cho T bound Copy để tự cấp kích thước
B. Cho T bound ?Sized thay vì Sized mặc định
C. Cho T bound Into<str> để cấp phát lại
D. Cho T bound Default để tạo vùng nhớ
Đáp án đúng: B

API hỗ trợ mảng `[u8; N]` với kích thước N truyền như tham số ở compile time; cơ chế gì?
A. Dùng dyn Trait cho kích thước N
B. Dùng lifetime parameter cho số N
C. Dùng const generics cho tham số N
D. Dùng macro attribute cho kích thước N
Đáp án đúng: C

Closure dùng `move` để lấy String vào rồi chuyển nó ra khỏi closure body khi gọi; trait callable tối thiểu nào phù hợp?
A. Fn vì dữ liệu capture luôn mượn chung
B. FnOnce vì giá trị capture bị tiêu thụ
C. FnMut vì closure chỉ sửa biến capture
D. Fn trait object vì String nằm trên heap
Đáp án đúng: B

Closure tăng bộ đếm được capture qua mỗi lần gọi và không chuyển nó ra ngoài; loại trait callable nào cần thiết?
A. FnMut cho thay đổi trạng thái đã capture
B. Fn chỉ cho phép mượn dữ liệu bất biến
C. FnOnce chỉ cho phép gọi đúng một lần
D. Send luôn thay cho các callable trait
Đáp án đúng: A

Một closure chỉ đọc các biến được capture và có thể gọi lặp lại mà không thay đổi state; trait mạnh nhất nào thường phù hợp?
A. FnOnce chỉ gọi qua quyền sở hữu
B. Fn có thể gọi qua tham chiếu chung
C. FnMut bắt buộc quyền mượn mutable
D. DerefMut tự cấp callable cho closure
Đáp án đúng: B

Đặt từ khóa `move` trước closure khiến compiler ưu tiên cách capture nào, dù closure có thể vẫn gọi nhiều lần?
A. Capture luôn làm clone sâu dữ liệu
B. Capture bằng giá trị thay vì mượn
C. Capture luôn chỉ triển khai FnOnce
D. Capture luôn chạy trên thread khác
Đáp án đúng: B

Iterator gọi `.map(f)` nhưng chưa có consumer nào yêu cầu phần tử; khi nào closure f thường chạy?
A. Ngay khi tạo adapter map từ iterator
B. Ngay trước khi compiler tạo iterator
C. Khi gán iterator vào biến let mới
D. Khi iterator được tiêu thụ để lấy phần tử
Đáp án đúng: D

Sau `.map(...)`, lời gọi `.collect()` không có thông tin đủ về container đích; cách nào giúp compiler suy diễn?
A. Thêm trait bound Clone cho closure
B. Thêm keyword move vào biểu thức
C. Khai báo kiểu đích như Vec<_>
D. Chuyển map thành một trait object
Đáp án đúng: C

Muốn duyệt Vec<T> rồi sửa phần tử tại chỗ mà không tiêu thụ vector; phương thức nào nên dùng?
A. Dùng iter để lấy tham chiếu shared
B. Dùng into_iter để lấy ownership T
C. Dùng iter_mut để lấy &mut T
D. Dùng copied để lấy bản sao owned
Đáp án đúng: C

Một iterator cần lấy ba phần tử đầu rồi tiếp tục dùng chính iterator đó; adapter nào giúp mượn iterator tạm thời?
A. Dùng cloned trước khi gọi take(3)
B. Dùng collect trước khi gọi take(3)
C. Dùng cycle trước khi gọi take(3)
D. Dùng by_ref trước khi gọi take(3)
Đáp án đúng: D

Enum Node cần chứa dữ liệu Node tiếp theo theo kiểu đệ quy; dùng gì để có kích thước kiểu hữu hạn?
A. Dùng Node trực tiếp không có indirection
B. Dùng &Node mà không quan tâm lifetime
C. Dùng Vec<Node> bắt buộc cho mọi nhánh
D. Dùng Box<Node> cho nhánh đệ quy
Đáp án đúng: D

Với Rc<T>, gọi Rc::clone(&rc) trong cùng thread chủ yếu thực hiện thao tác nào?
A. Clone sâu toàn bộ dữ liệu T trong heap
B. Tăng số tham chiếu cùng sở hữu dữ liệu
C. Chuyển ownership khỏi biến rc ban đầu
D. Tạo bản sao T riêng trên stack mới
Đáp án đúng: B

Nhiều thread dùng Arc<T> chung; phát biểu nào đúng về an toàn khi truy cập dữ liệu T?
A. Arc tự khóa mọi phép đọc ghi vào T
B. Arc biến mọi T thành Send và Sync
C. Arc luôn sao chép T cho mỗi thread
D. Arc không tự đồng bộ nội dung mutable của T
Đáp án đúng: D

Hai Rc<Node> giữ strong reference tới nhau khiến dữ liệu không được giải phóng; giải pháp biểu diễn cạnh không sở hữu nào phù hợp?
A. Dùng Weak<Node> cho cạnh không sở hữu
B. Dùng Arc<Node> cho mọi cạnh sở hữu
C. Dùng Box<Node> ở cả hai chiều cạnh
D. Dùng Cell<Node> cho mọi cạnh của đồ thị
Đáp án đúng: A

Trong RefCell<T>, gọi borrow_mut khi đã có active immutable borrow có thể dẫn tới điều gì?
A. Compiler từ chối mọi lời gọi borrow_mut
B. Panic do vi phạm borrow rule ở runtime
C. Mutex tự chờ đến khi borrow kết thúc
D. Giá trị được clone trước khi borrow mutable
Đáp án đúng: B

Nhiều thread cần cập nhật một bộ đếm dùng chung với ownership chia sẻ và loại trừ khi ghi; cách nào hợp lý?
A. Dùng Rc<RefCell<usize>> giữa các thread
B. Dùng Box<Cell<usize>> chuyển vào mọi thread
C. Dùng &mut usize cấp cho mọi thread cùng lúc
D. Dùng Arc<Mutex<usize>> để chia sẻ
Đáp án đúng: D

API trả dữ liệu mượn nếu không cần sửa, chỉ tạo bản sao owned khi cần thay đổi; kiểu nào mô tả mô hình đó?
A. Dùng Rc<str> để tự sao chép khi ghi
B. Dùng Cow<'a, str> cho borrowed hoặc owned
C. Dùng Cell<str> cho cả borrowed và owned
D. Dùng Box<str> để luôn mượn chuỗi gốc
Đáp án đúng: B

Hàm nhận tham số &str; tại sao có thể truyền một &String thường mà không gọi as_str tường minh?
A. Borrow checker tự clone dữ liệu String
B. Compiler đổi tham số thành String owned
C. Lifetime elision tự cấp phát thêm bytes
D. Deref coercion chuyển &String thành &str
Đáp án đúng: D

Một cấu trúc self-referential cần bảo đảm đối tượng không bị chuyển vị trí qua thao tác safe sau khi được pin; khái niệm nào liên quan?
A. Box<T> tự bảo đảm mọi T không thể move
B. Pin<P> ràng buộc việc di chuyển pointee
C. Arc<T> tự cấm mọi thay đổi bên trong
D. Cell<T> tự giữ địa chỉ object không đổi
Đáp án đúng: B

Cần viết macro khai báo nhận các mẫu token và mở rộng thành mã Rust tại lúc biên dịch; công cụ nào phù hợp?
A. Dùng #[proc_macro] cho macro khai báo
B. Dùng dyn Macro để mở rộng ở runtime
C. Dùng macro_rules! cho declarative macro
D. Dùng impl Trait để sinh token stream
Đáp án đúng: C

Thư viện muốn `#[derive(Encode)]` tạo impl trait tự động cho struct, cơ chế macro nào phù hợp?
A. Dùng macro_rules! để định nghĩa attribute derive
B. Dùng std::fmt::Debug để tự tạo impl Encode
C. Dùng compiler flag để bật impl tự sinh
D. Dùng procedural derive macro tạo impl
Đáp án đúng: D

Thư viện công khai một trait có implementor ở crate khác; thêm phương thức bắt buộc không có default thường ảnh hưởng gì?
A. Là thay đổi breaking với implementor bên ngoài
B. Không ảnh hưởng vì compiler tự tạo default impl
C. Chỉ đổi codegen nên không thể phá API
D. Chỉ ảnh hưởng test nhưng không ảnh hưởng build
Đáp án đúng: A

Đánh dấu enum public bằng #[non_exhaustive] có tác dụng đáng chú ý nào với code ở crate khác?
A. Match luôn được bỏ qua nhánh wildcard
B. Match cần dự phòng biến thể tương lai
C. Compiler cố định số variant vĩnh viễn
D. Enum tự sinh một variant None ẩn
Đáp án đúng: B

Một trait public chỉ muốn crate sở hữu cung cấp impl nhưng các crate khác vẫn có thể dùng bound; mẫu thiết kế nào thường áp dụng?
A. Dùng sealed trait với private supertrait
B. Dùng marker trait Send cho mọi impl
C. Dùng macro_export để cấm impl ngoài
D. Dùng pub use thay cho định nghĩa trait
Đáp án đúng: A
