Một thư viện Rust có hàm xử lý dữ liệu cho nhiều kiểu số nhưng mỗi lần thêm kiểu mới lại phải sao chép logic, khiến API khó bảo trì; nhóm cần thiết kế tham số generic và ràng buộc trait phù hợp với phép toán cần dùng.
Một API generic công khai chấp nhận mọi T nhưng bên trong cần hiển thị giá trị để ghi log, dẫn đến lỗi biên dịch ở client; nhóm cần xác định nơi đặt bound định dạng và tác động tới hợp đồng của hàm.
Một bộ phân tích dữ liệu dùng các trait bound lặp lại ở nhiều hàm với cú pháp dài, làm người đọc khó nhận ra hợp đồng chính; nhóm cần cân nhắc where clause và cách tổ chức ràng buộc dễ tiến hóa.
Một thư viện sắp xếp muốn chấp nhận kiểu chỉ triển khai PartialOrd, nhưng dữ liệu có giá trị không so sánh được nên thứ tự đầu ra không xác định; nhóm cần làm rõ mức trait bound và chính sách xử lý.
Một tiện ích chuyển đổi dữ liệu trả giá trị generic thông qua From, nhưng caller truyền kiểu có phép chuyển đổi có thể thất bại; nhóm cần phân biệt hợp đồng chuyển đổi luôn thành công và có lỗi.
Một client gọi hàm generic với nhiều kiểu dữ liệu nhỏ, khiến kích thước binary tăng đáng kể sau tối ưu; nhóm cần đánh giá chi phí monomorphization và phương án giảm số bản mã máy.
Một thư viện sử dụng tham số const generic cho kích thước buffer cố định, nhưng người dùng muốn kích thước chỉ biết ở runtime; nhóm cần thiết kế ranh giới giữa mảng cố định và vùng nhớ động.
Một API ma trận dùng const generics cho số chiều nhưng một biểu thức tính toán kích thước kiểu chưa được compiler ổn định hỗ trợ; nhóm cần xác định giới hạn phiên bản công cụ trước khi công bố.
Một bộ xử lý nhận Iterator<Item = &Record> nhưng caller chỉ có iterator trả Record sở hữu dữ liệu, khiến lỗi kiểu khó đọc; nhóm cần xác định ownership của phần tử qua hợp đồng generic.
Một thư viện có hai cách truyền callback, một nhận tham số generic và một nhận con trỏ trait, nhưng benchmark cho thấy bộ nhớ và thời gian khác nhau; nhóm cần cân nhắc static và dynamic dispatch.
Một hàm nhận impl Display trong tham số được chuyển thành đối tượng trait để lưu lâu dài, nhưng caller nhận lỗi liên quan lifetime; nhóm cần phân tích ranh giới của impl Trait ở vị trí tham số.
Một API trả impl Iterator giúp giấu kiểu thực thi nhưng bản phát hành mới muốn trả kiểu iterator khác ở một nhánh runtime, khiến compile lỗi; nhóm cần đánh giá tính thống nhất kiểu trả về.
Một thư viện lưu nhiều bộ xử lý generic khác kiểu trong cùng Vec và compiler không thể suy ra một kiểu phần tử, dù mọi bộ xử lý có hành vi chung; nhóm cần lựa chọn biểu diễn đa hình phù hợp.
Một lớp adapter đặt bound Clone lên toàn bộ cấu trúc generic dù chỉ một phương thức cần clone, làm loại dữ liệu không sao chép được bị loại; nhóm cần phân bố trait bound theo chức năng.
Một API dùng generic type parameter với giá trị mặc định, sau đó đổi mặc định để tối ưu hóa mà không sửa tên kiểu, khiến code client suy diễn khác; nhóm cần đánh giá ổn định của public API.
Một constructor generic nhận Into<String> để giảm cấp phát cho caller, nhưng một số đầu vào chuyển ownership và biến nguồn không còn dùng được; nhóm cần xác định semantics chuyển đổi và sở hữu.
Một thư viện nhận AsRef<Path> cho mọi đường dẫn, nhưng caller muốn cache đường dẫn sau khi hàm kết thúc và gặp lỗi mượn dữ liệu; nhóm cần phân biệt tham chiếu tạm và quyền sở hữu lâu dài.
Một collection wrapper muốn hỗ trợ so sánh với kiểu khóa vay mượn bằng Borrow, nhưng khi khóa có dạng chuẩn hóa khác, tra cứu trả kết quả sai; nhóm cần xem hợp đồng Eq và Hash khi borrow.
Một hàm dùng Copy trong trait bound để tiện nhân bản dữ liệu, nhưng kiểu handle sở hữu tài nguyên không thể Copy; nhóm cần xác định chỗ thật sự đòi sao chép ngầm và giới hạn API.
Một struct tổng hợp nhiều field muốn derive Clone, nhưng một field chứa đối tượng chỉ có thể di chuyển khiến derive thất bại; nhóm cần đánh giá sao chép sâu và ý nghĩa Clone cho struct.
Một thư viện dùng generic trait cho phép xuất dữ liệu ra nhiều định dạng, nhưng cùng kiểu đầu vào cần hỗ trợ hai cách xuất với loại lỗi khác; nhóm cần thiết kế tham số generic hoặc associated type.
Một trait có associated type Item được hiện thực cho nhiều collection, nhưng client muốn cùng một loại collection trả hai loại Item theo chế độ; nhóm cần kiểm tra tính duy nhất của associated type trong từng impl.
Một giao diện nguồn dữ liệu dùng generic associated type để trả iterator vay mượn từ self, nhưng caller đang đòi iterator sống lâu hơn nguồn; nhóm cần kiểm tra các quan hệ lifetime tại ranh giới trait.
Một thư viện muốn viết adapter cho một trait có GAT nhưng đồng thời lưu các implementer sau dyn Trait, khiến compiler từ chối kiểu đối tượng; nhóm cần đánh giá khả năng tạo trait object của giao diện.
Một giao diện có phương thức generic và team muốn dùng Box<dyn Trait> để đăng ký plugin khác kiểu, nhưng compiler báo trait không dyn-compatible; nhóm cần thiết kế lại ranh giới phương thức.
Một service dùng trait với phương thức trả Self cho mỗi thao tác clone, nhưng muốn chứa nhiều implementation trong Vec<Box<dyn Trait>>; nhóm cần xác định giới hạn object safety của phương thức.
Một thư viện định thêm associated constant vào trait công khai đã có nhiều triển khai bên ngoài, khiến các crate phụ thuộc không còn compile; nhóm cần đánh giá cách phát triển trait và tương thích nguồn.
Một trait công khai thêm một phương thức bắt buộc mới khi nâng bản nhỏ, khiến downstream implementation thiếu method; nhóm cần xây chính sách default method và thay đổi phá vỡ API.
Một blanket implementation áp dụng trait cho mọi kiểu thỏa một bound mới, nhưng vô tình chồng lấp implementation cụ thể của crate khác; nhóm cần kiểm tra coherence và phạm vi triển khai.
Một thư viện muốn impl một trait ngoài cho kiểu ngoài để tiện sử dụng, nhưng luật orphan của Rust từ chối dù hai crate đã được import; nhóm cần thiết kế kiểu bao cục bộ và đánh giá chi phí API.
Một package tạo newtype quanh Vec<u8> để thêm xử lý riêng, nhưng sau đó các caller kỳ vọng mọi phương thức và phép chuyển đổi của Vec tự xuất hiện; nhóm cần thiết kế lớp wrapper dễ dùng.
Một client có hai trait cùng khai báo phương thức parse và cùng được import, khiến lời gọi tên ngắn trở nên mơ hồ; nhóm cần dùng cơ chế phân giải tên và thiết kế API rõ ràng.
Một thư viện khai báo trait kế thừa một trait khác, nhưng implementer chỉ viết phương thức của trait con mà quên yêu cầu của trait cha; nhóm cần làm rõ hợp đồng supertrait và tài liệu công khai.
Một API dùng default implementation của trait để ghi log nhưng hai kiểu đặc biệt cần thay thế hành vi, khiến code người dùng phụ thuộc kết quả mặc định; nhóm cần phân tích độ ổn định của phương thức.
Một trait marker dùng để phân biệt nguồn dữ liệu đã được kiểm tra, nhưng người dùng có thể triển khai trait cho kiểu chưa xác minh và vượt ràng buộc; nhóm cần xem cách giới hạn quyền implement.
Một thư viện muốn công khai trait chỉ dành cho các kiểu nội bộ để giữ quyền thêm phương thức trong tương lai, nhưng client đã dựa vào việc tự triển khai; nhóm cần đánh giá mô hình sealed trait.
Một API thay tham số dyn Trait bằng generic T: Trait để tối ưu hiệu năng, nhưng client sử dụng trait object cũ không đáp ứng bound Sized mặc định; nhóm cần xem tác động tương thích.
Một phương thức trait được khai báo chỉ cho Self: Sized để giữ khả năng dùng dyn Trait, nhưng client gọi nó qua biến trait object và bị từ chối; nhóm cần tách thao tác tĩnh và động.
Một bộ xử lý khai báo trait object có bound Send + Sync để chạy qua thread, nhưng plugin chỉ dùng Rc<RefCell<...>>; nhóm cần xác định yêu cầu thread safety và ranh giới chuyển đổi.
Một thư viện biểu diễn callback bằng dyn FnMut, nhưng nhiều thread cùng gọi callback trong runtime làm nảy sinh vấn đề đồng bộ; nhóm cần phân tích bound, ownership và nơi giữ trạng thái.
Một ứng dụng muốn trả Box<dyn Error> từ API thư viện, nhưng khi chuyển sang worker thread không thể gửi lỗi qua channel do thiếu bound; nhóm cần thiết kế loại lỗi công khai phù hợp.
Một error wrapper dùng associated source và các kiểu lỗi con khác nhau, nhưng mỗi nhánh trả một kiểu cụ thể khiến trait object phức tạp; nhóm cần xác định ranh giới type erasure cho lỗi.
Một giao diện khai báo associated type Error cho từng implementer, nhưng pipeline muốn kết hợp nhiều implementation cùng kết quả; nhóm cần phân tích phương án ánh xạ lỗi về một hợp đồng chung.
Một kiểu dữ liệu impl Debug nhưng không impl Display, trong khi API ghi log mới yêu cầu cả hai, khiến client ngoài dự kiến không biên dịch; nhóm cần kiểm tra thay đổi bound trong phiên bản thư viện.
Một thư viện đưa bound 'static lên tất cả callback để tiện lưu trong registry, nhưng client muốn đăng ký closure vay mượn dữ liệu sống theo scope; nhóm cần xác định vòng đời thật sự cần thiết.
Một hàm generic dùng higher-ranked trait bound để nhận callback có thể xử lý tham chiếu với nhiều lifetime, nhưng một closure lưu lại tham chiếu được truyền; nhóm cần phân tích mối quan hệ lifetime.
Một trait cung cấp iterator vay mượn từ đối tượng nguồn, nhưng caller trả iterator khỏi hàm trong khi nguồn được tạo cục bộ; nhóm cần xác định ranh giới lifetime của giá trị trả.
Một cấu trúc generic giữ tham chiếu nhưng trường PhantomData bị khai báo không phản ánh quan hệ sở hữu mong muốn, khiến kiểm tra lifetime và drop có hành vi bất ngờ; nhóm cần xem kiểu marker.
Một thư viện dùng PhantomData để biểu diễn liên kết với kiểu chưa lưu trong field, nhưng impl Send và Sync tự động thay đổi theo marker; nhóm cần đánh giá ảnh hưởng auto trait của thiết kế.
Một API cung cấp mutable reference tới dữ liệu cache và caller cần đồng thời đọc snapshot từ cache đó, khiến borrow checker ngăn hai mượn chồng lấp; nhóm cần thiết kế phạm vi truy cập.
Một hàm dùng Cow<str> để giảm sao chép khi chuẩn hóa chuỗi, nhưng mỗi nhánh đều gọi into_owned sớm khiến allocation không giảm; nhóm cần đo thời điểm tạo bản sở hữu.
Một thư viện chấp nhận dữ liệu dưới dạng &str và String ở nhiều lớp nhưng liên tục clone chuỗi do ràng buộc kiểu không nhất quán; nhóm cần thiết kế API mượn và sở hữu rõ ràng.
Một đội phát hành interface dùng IntoIterator thay vì nhận slice cố định, nhưng client muốn duyệt lại dữ liệu nhiều lần sau khi truyền; nhóm cần xác định việc iterator tiêu thụ nguồn.
Một hàm nhận một iterator generic và gọi collect nhưng compiler không biết collection đích, khiến lỗi suy luận kiểu trong client; nhóm cần kiểm tra hợp đồng kiểu đầu ra.
Một bộ lọc triển khai qua Iterator::filter nhận callback có quyền mượn phần tử, nhưng callback cố di chuyển trường String ra khỏi phần tử vay mượn; nhóm cần phân tích ownership trong closure.
Một pipeline dùng map tạo phép biến đổi có side effect rồi không tiêu thụ iterator, khiến thao tác ghi log không xảy ra; nhóm cần giải thích tính lazy trong thiết kế luồng dữ liệu.
Một thư viện dùng filter_map để loại record lỗi, nhưng báo cáo cuối mất khả năng biết bản ghi nào thất bại và tại sao; nhóm cần thiết kế chính sách xử lý Result trong iterator.
Một job dùng collect để gom hàng triệu phần tử vào Vec dù chỉ cần xử lý nối tiếp, khiến mức sử dụng RAM tăng; nhóm cần xác định chỗ cần materialize và chỗ nên giữ luồng iterator.
Một thư viện ghi một adapter iterator nhưng next không cập nhật trạng thái đúng ở nhánh lỗi, làm vòng lặp không kết thúc; nhóm cần xây quy tắc tiến trình và test biên.
Một adapter iterator tùy biến báo size_hint quá lạc quan so với dữ liệu còn lại, làm chương trình cấp phát bất thường; nhóm cần đối chiếu hợp đồng size_hint và ExactSizeIterator.
Một collection hỗ trợ duyệt từ hai đầu, nhưng adapter tự viết chỉ bảo đảm next và client gọi rev thất bại; nhóm cần phân tích điều kiện của DoubleEndedIterator.
Một pipeline dùng peekable để xem trước phần tử nhưng xử lý thêm trạng thái bên trong peek, khiến lần đọc thực tế khác với dự đoán; nhóm cần thiết kế ownership và tác dụng phụ.
Một hàm cần duyệt hai nguồn dữ liệu cùng vị trí, nhưng zip âm thầm dừng khi nguồn ngắn hết khiến vài bản ghi bị bỏ qua; nhóm cần xác định chính sách kiểm tra độ dài.
Một bộ thống kê dùng fold để gom dữ liệu lớn nhưng closure ghi vào trạng thái bên ngoài và ném lỗi khó phục hồi; nhóm cần cân nhắc try_fold cùng cấu trúc Result rõ ràng.
Một công cụ sinh các phần tử từ state bằng successors hoặc from_fn, nhưng điều kiện dừng không đúng khiến pipeline kéo dài vô hạn; nhóm cần thiết kế invariant dừng và kiểm thử.
Một thư viện cung cấp public iterator type quá cụ thể, sau khi thêm một tầng filter nhỏ phải đổi chữ ký gây hỏng client; nhóm cần đánh giá chiến lược giấu kiểu thực thi.
Một parser trả iterator có lifetime gắn với buffer được tạo trong hàm, nhưng caller muốn lưu iterator vào struct dài hạn; nhóm cần xem thiết kế sở hữu input hoặc vật liệu hóa kết quả.
Một ứng dụng lưu callback vào Box<dyn Fn()>, nhưng callback cần thay đổi biến đếm được capture trực tiếp và chỉ đáp ứng FnMut; nhóm cần xác định loại trait closure cần dùng.
Một callback được gọi đúng một lần để chuyển tài nguyên lớn sang tác vụ mới, nhưng giao diện yêu cầu Fn nên compiler không cho phép di chuyển giá trị capture; nhóm cần thiết kế bound FnOnce.
Một closure sử dụng move khi đưa qua thread nhưng các giá trị capture vẫn là tham chiếu có lifetime ngắn, dẫn đến lỗi 'static; nhóm cần phân tích move và đối tượng thực sự được capture.
Một bộ xử lý truyền closure vào hàm generic, nhưng cùng closure được tạo lại ở các vị trí mã khác nhau không thể lưu chung mảng dù body giống; nhóm cần đánh giá định danh kiểu closure.
Một middleware lưu nhiều closure khác kiểu bằng Box<dyn Fn(Request) -> Response>, nhưng việc đóng gói thay đổi đặc tính clone của handler; nhóm cần xác định ownership và chi phí dispatch.
Một bộ test dùng một closure để mock bộ tạo ID, nhưng closure mượn biến đếm mutably và đồng thời test muốn đọc biến; nhóm cần xử lý phạm vi mượn và thời điểm gọi callback.
Một hệ thống định ghi lại callback để chạy lại khi lỗi, nhưng callback đã được gọi theo FnOnce và tiêu thụ dữ liệu capture; nhóm cần thiết kế cơ chế tạo lại hành động cho retry.
Một API trả về closure dùng impl Fn, nhưng refactor làm closure mới capture tham chiếu tới biến local bị hủy trước caller sử dụng; nhóm cần phân tích lifetime của capture trong giá trị trả.
Một ứng dụng phân luồng yêu cầu closure Send + 'static, nhưng capture Rc và RefCell từ UI khiến compile thất bại; nhóm cần chọn mô hình chia sẻ trạng thái thích hợp.
Một bộ xử lý nhận function pointer làm callback nhưng caller muốn dùng closure capture cấu hình riêng, khiến chữ ký không tương thích; nhóm cần xác định thời điểm sử dụng fn pointer và trait closure.
Một nhóm chuyển thao tác từ vòng lặp for sang iterator chain để giảm code, nhưng thứ tự thực thi side effect đổi do các adapter được tiêu thụ muộn; nhóm cần kiểm thử thứ tự đánh giá.
Một parser muốn tìm phần tử đầu tiên đạt điều kiện nhưng dùng collect rồi mới kiểm tra, khiến toàn bộ đầu vào bị đọc dù không cần; nhóm cần đánh giá short-circuit trong iterator.
Một hệ thống dùng Box<T> cho cấu trúc cây đệ quy, nhưng đổi node sang lưu trực tiếp chính nó khiến kiểu có kích thước vô hạn và compiler từ chối; nhóm cần thiết kế indirection.
Một thư viện chuyển từ Box<Record> sang Record theo giá trị để giảm cấp phát, nhưng nhiều client đang dựa vào tính ổn định địa chỉ của node; nhóm cần đánh giá thay đổi layout và ownership.
Một ứng dụng dùng Box<dyn Handler> để chứa nhiều implementer, nhưng gọi phương thức generic của Handler qua trait object không được phép; nhóm cần xác định bề mặt dyn-compatible.
Một container dùng Rc để chia sẻ cây dữ liệu giữa nhiều thành phần một thread, nhưng một service cố chuyển nó sang worker thread và bị từ chối; nhóm cần phân biệt Rc với Arc.
Một cấu trúc cây dùng Rc cho cả liên kết cha và con, sau khi bỏ root vẫn không Drop vì các strong reference tạo chu trình; nhóm cần xác định vai trò của Weak trong mô hình liên kết.
Một cache giữ Weak tới dữ liệu được quản lý bằng Rc, nhưng khi đọc lại upgrade có thể trả None và code hiện unwrap gây panic; nhóm cần thiết kế ứng xử khi đối tượng đã thu hồi.
Một service dùng Arc để chia sẻ map giữa thread rồi sửa trực tiếp như thể Arc tự bảo đảm đồng bộ mọi field, khiến compiler không cho mutable borrow; nhóm cần thiết kế interior mutability an toàn.
Một thư viện dùng Arc<Mutex<State>> cho cấu hình đọc thường xuyên, nhưng benchmark cho thấy tranh chấp khóa lớn; nhóm cần đánh giá mẫu đọc ghi và sự phù hợp của RwLock.
Một worker giữ MutexGuard trong lúc gọi callback của người dùng, callback lại truy cập cùng state và deadlock; nhóm cần xác định phạm vi khóa và hợp đồng tái nhập.
Một cấu trúc dùng RefCell để cho phép cập nhật qua &self, nhưng callback lồng nhau tạo hai mutable borrow tại runtime và panic; nhóm cần kiểm tra giao thức mượn động.
Một API dùng Rc<RefCell<T>> công khai giúp tích hợp nhanh, nhưng người dùng kỳ vọng thao tác cập nhật thread-safe và gặp giới hạn; nhóm cần đánh giá cách lộ chi tiết thực thi vào public API.
Một bộ đếm trạng thái một thread sử dụng Cell cho kiểu Copy, nhưng nhóm muốn lưu cả String bằng cùng cách gọi get; nhóm cần phân biệt phương thức và mô hình ownership của Cell.
Một wrapper dùng Deref để cho phép gọi method của kiểu bên trong, nhưng API công khai vô tình lộ thêm hàng loạt method không dự định hỗ trợ; nhóm cần đánh giá rủi ro deref coercion.
Một kiểu smart pointer tùy biến implement DerefMut nhưng cho phép hai phần sử dụng giữ mutable view cùng lúc qua logic unsafe bên trong; nhóm cần xác định invariant aliasing bắt buộc.
Một hàm trả về Box<dyn Error + Send + Sync> từ nhiều nguồn lỗi, nhưng một nhánh chứa error với tham chiếu ngắn hạn và không thỏa bound; nhóm cần xác định lifetime của đối tượng lỗi.
Một ứng dụng dùng Mutex có thể bị poison sau khi thread panic, nhưng các lệnh gọi sau unwrap mọi kết quả và gây panic dây chuyền; nhóm cần thiết kế chính sách xử lý state lỗi.
Một thư viện muốn dùng OnceLock để khởi tạo resource lười, nhưng bước init có thể thất bại và cần retry; nhóm cần xác định hợp đồng khởi tạo và quản lý lỗi dài hạn.
Một registry sử dụng thread_local để giữ trạng thái riêng cho mỗi thread, nhưng nhóm tưởng mọi callback sẽ đọc cùng giá trị toàn ứng dụng; nhóm cần phân tích phạm vi của dữ liệu thread-local.
Một pipeline hiệu năng cao dùng Cow để chia sẻ chuỗi không đổi, nhưng mỗi lượt xử lý đều gọi to_mut rồi ghi dù nội dung không đổi, khiến copy-on-write không còn lợi ích; nhóm cần kiểm tra điểm phát sinh clone.
Một cấu trúc self-referential lưu con trỏ tới một field của chính nó rồi bị move trong Vec, khiến giả định địa chỉ ổn định không còn đúng; nhóm cần đánh giá Pin và invariant của kiểu.
Một future được thiết kế tự tham chiếu, nhưng adapter tùy biến gọi poll sau khi dịch chuyển giá trị mà không tôn trọng Pin; nhóm cần kiểm tra hợp đồng pinning và khả năng Unpin.
Một library expose Pin<Box<T>> trong API dù T là kiểu có thể di chuyển bình thường, khiến caller gánh thêm phức tạp; nhóm cần xác định trường hợp thật sự cần pinning.
Một wrapper giữ giá trị trong Box và lập luận rằng Box một mình ngăn mọi lần move của T, nhưng code vẫn cho phép đổi nội dung theo cách phá invariant; nhóm cần phân tích bảo đảm thực của Pin.
Một ứng dụng dùng drop thủ công qua std::mem::forget để giữ handle lâu hơn, nhưng resource không bao giờ được giải phóng và tăng dần; nhóm cần xem hợp đồng Drop và lựa chọn ownership.
Một dữ liệu được lưu trong ManuallyDrop để điều khiển thứ tự hủy, nhưng nhánh lỗi vẫn truy cập dữ liệu sau khi đã drop; nhóm cần thiết kế invariant bộ nhớ khi dùng công cụ nâng cao.
Một thư viện dùng PhantomPinned trong struct để ngăn di chuyển sau khi pin, nhưng constructor trả về giá trị chưa được pin mà đã thiết lập tham chiếu nội bộ; nhóm cần rà toàn bộ chu trình khởi tạo.
Một wrapper có Drop để đóng kết nối, nhưng client muốn di chuyển field tài nguyên ra ngoài khi đóng khiến compiler ngăn thao tác; nhóm cần thiết kế cách trích giá trị an toàn.
Một bộ quản lý trạng thái sử dụng Weak để tránh vòng tham chiếu, nhưng parent bị drop trước child nên callback cuối cùng không còn nâng cấp được tham chiếu; nhóm cần xác định chính sách vòng đời.
Một cấu trúc dữ liệu dùng Vec<Box<Node>> để giữ địa chỉ node, nhưng nhóm coi các reference vào node an toàn dù chủ sở hữu có thể drop Box bất kỳ lúc nào; nhóm cần phân tích lifetime của phần tử.
Một macro_rules! tạo nhiều hàm public từ danh sách tên, nhưng khi thêm tham số tùy chọn cú pháp matching trở nên mơ hồ với nhánh cũ; nhóm cần thiết kế grammar và kiểm thử lời gọi.
Một declarative macro lặp các cặp key-value nhưng người dùng đặt dấu phẩy cuối và macro không match, khiến API kém thân thiện; nhóm cần rà quy tắc repetition và token separator.
Một macro sinh tên biến tạm trùng với tên của caller và tạo lỗi khó hiểu trong một số macro expansion, khiến nhóm cần kiểm tra tính hygiene và cách đặt định danh.
Một macro gọi tên helper không có đường dẫn đầy đủ nên chạy trong crate gốc nhưng lỗi khi được import từ crate khác; nhóm cần thiết kế tham chiếu đường dẫn ổn định trong macro xuất bản.
Một macro sử dụng stringify! để lấy tên biểu thức rồi xử lý như giá trị tính toán, khiến báo cáo cho kết quả khác dự kiến; nhóm cần phân biệt token source và đánh giá biểu thức.
Một macro lặp lại biểu thức đầu vào hai lần trong mã được mở rộng, nhưng biểu thức có side effect khiến caller quan sát hai lần thực thi; nhóm cần xác định hợp đồng đánh giá argument.
Một macro khai báo nhiều nhánh pattern bắt đầu giống nhau, gây lỗi matching khó hiểu với cú pháp người dùng mở rộng; nhóm cần đánh giá thứ tự và độ rõ của macro_rules pattern.
Một crate công khai macro tạo builder nhưng đầu ra lỗi biên dịch không chỉ vị trí người dùng gọi macro, khiến trải nghiệm phát triển kém; nhóm cần cải thiện cách báo lỗi và vị trí span.
Một đội chuyển từ macro_rules sang procedural macro derive để sinh code cho struct, nhưng build pipeline quên phân tách crate proc-macro; nhóm cần tổ chức phụ thuộc và vai trò crate.
Một derive macro đọc field attributes riêng nhưng không xử lý generic type parameters, khiến struct generic của client bị tạo impl sai; nhóm cần xây kiểm thử ma trận input.
Một procedural macro hỗ trợ dữ liệu có lifetime nhưng chỉ sinh impl cho kiểu không tham số, khiến compiler báo lifetime bị bỏ sót; nhóm cần thiết kế logic duy trì generics và where clause.
Một attribute macro thay chữ ký method của người dùng, làm mã client đang gọi method cũ không compile dù bản macro mới được coi là cập nhật nhỏ; nhóm cần xem ảnh hưởng tương thích.
Một derive macro tạo impl cho trait ngoài với kiểu không thuộc crate, gặp orphan rule trong mã mở rộng; nhóm cần xét coherence từ góc nhìn crate sử dụng macro.
Một procedural macro tạo tên helper cố định cho mỗi kiểu, khiến hai lần dùng macro trong một module định nghĩa trùng tên; nhóm cần xác định phạm vi sinh mã và cách tránh xung đột.
Một macro công khai phụ thuộc vào một crate hỗ trợ nội bộ nhưng người dùng không thêm dependency đó vào Cargo.toml, khiến expansion lỗi; nhóm cần thiết kế đường dẫn crate và re-export.
Một nhóm phát hành macro có option mới nhưng thay quy tắc parse khiến cú pháp cũ hợp lệ nay lỗi, gây ảnh hưởng cho nhiều project; nhóm cần xây bộ test compatibility cho cú pháp.
Một thư viện dùng macro sinh code cho nhiều enum, nhưng thông báo khi gặp biến thể không hỗ trợ lại trở thành panic ở compile time; nhóm cần thiết kế diagnostic có ích cho người dùng.
Một dự án dùng rustdoc test cho ví dụ macro, nhưng ví dụ chỉ chạy khi feature tùy chọn bật và trên CI mặc định lại fail; nhóm cần thiết kế điều kiện test và khả năng truy cập API.
Một proc-macro làm nhiều công việc đọc filesystem trong quá trình expand, khiến build không tái lập giữa developer và CI; nhóm cần xác định đầu vào hợp lệ và ảnh hưởng của môi trường build.
Một thư viện muốn cho người dùng viết macro nhận biểu thức async, nhưng output sinh ra có phạm vi lifetime khác với cú pháp thủ công; nhóm cần kiểm tra mã mở rộng trong các context khác nhau.
Một tác giả đánh dấu struct public với field public cho người dùng khởi tạo nhanh, rồi bản sau cần thêm field bắt buộc khiến mọi struct literal cũ lỗi; nhóm cần thiết kế khả năng mở rộng dữ liệu.
Một enum public được mở rộng thêm biến thể mới và downstream code có match bao phủ toàn bộ biến thể cũ, dẫn đến lỗi khi cập nhật crate; nhóm cần xem tác động semver và mô hình non_exhaustive.
Một crate công khai một trait cho user tự implement, nhưng về sau muốn thêm associated type không có mặc định và làm toàn bộ impl bên ngoài lỗi; nhóm cần lập chính sách phát triển trait.
Một thư viện thêm blanket impl cho nhiều T để giảm boilerplate nhưng downstream có impl thủ công chồng lấp, khiến cập nhật nhỏ gây lỗi; nhóm cần kiểm tra coherence ở hệ sinh thái.
Một API thay kiểu trả về cụ thể bằng impl Trait, khiến client không còn gọi được phương thức riêng của kiểu cũ dù hành vi chính không đổi; nhóm cần đánh giá tương thích source.
Một crate dùng pub use để tái xuất kiểu từ dependency, nhưng nâng dependency thay đổi module path và người dùng phụ thuộc tên public bị hỏng; nhóm cần xác định ranh giới tái xuất và semver.
Một tác giả đổi tên module Rust nhưng cho rằng mọi import cũ được compiler tự cập nhật, khiến nhiều downstream báo unresolved import; nhóm cần thiết kế đường dẫn deprecation và re-export.
Một public struct thay thứ tự field hoặc representation để tối ưu kích thước, nhưng crate dùng FFI và phụ thuộc layout cũ bị lỗi; nhóm cần xem cam kết ABI và repr khi thiết kế API.
Một thư viện muốn đánh dấu trait là sealed để cho phép thêm method sau này, nhưng hiện đã có client tự impl trait trong production; nhóm cần thiết kế migration không làm gãy mã.
Một API từng nhận Box<dyn Read> nhưng bản mới thêm Send + Sync để xử lý nền, khiến các client dùng dữ liệu một thread không compile; nhóm cần phân loại thay đổi trait bound.
Một crate đã dùng generic với mặc định kiểu cho cấu hình, nhưng thay mặc định trong bản minor làm suy luận kiểu ở callsite trở nên mơ hồ; nhóm cần rà hành vi inference và tương thích.
Một thư viện đánh dấu trait impl cho &T và T theo những tổ hợp khác nhau, nhưng client tự viết adapter gặp lỗi conflicting implementations; nhóm cần xem quy tắc overlap và blanket impl.
Một bộ API dùng trait object để ổn định binary size, nhưng nhà phát triển thay bằng generic trên public function và khiến thời gian compile cùng output thay đổi; nhóm cần đánh giá chi phí người dùng.
Một thư viện cung cấp kiểu lỗi công khai dưới enum và thêm biến thể mới, khiến code client dùng match toàn diện bị từ chối; nhóm cần thiết kế cam kết mở rộng lỗi trong API.
Một crate mở tùy chọn serde integration qua feature flag nhưng khi bật cùng feature khác sinh impl trùng hoặc dependency cycle; nhóm cần thiết kế ma trận feature và kiểm thử tổ hợp.
Một thư viện dùng cfg(feature) để thay kiểu trả về của phương thức public giữa các cấu hình, khiến client compile khác nhau trên CI; nhóm cần đánh giá tính nhất quán bề mặt API.
Một maintainer quyết định tăng MSRV khi dùng tính năng ngôn ngữ mới, nhưng chỉ thử trên toolchain mới nhất nên người dùng Rust cũ gặp lỗi; nhóm cần thiết kế kiểm thử mức phiên bản tối thiểu.
Một thư viện nâng Rust edition và vô tình thay hành vi macro hoặc cách suy luận trong ví dụ công khai, dù Cargo vẫn giữ cùng major version; nhóm cần lập ma trận kiểm thử tương thích.
Một API tạo iterator giữ mượn vào self, nhưng bản phát hành mới đổi sang iterator sở hữu dữ liệu để đơn giản hóa, khiến client dựa vào lifetime và hiệu năng bị ảnh hưởng; nhóm cần đánh giá thay đổi hợp đồng.
Một crate muốn dùng dyn Trait làm ranh giới plugin và dự định thêm async method vào trait, nhưng các client đã tạo trait object; nhóm cần xem tương thích dyn và kế hoạch sửa giao diện.
Một nhóm đổi tên associated type trong trait để dễ đọc nhưng hàng chục crate downstream tham chiếu trực tiếp tên cũ; nhóm cần đánh giá khả năng giữ alias và lộ trình nâng cấp.
Một thư viện dùng feature mặc định để bật backend, nhưng tắt default-features khiến method public không còn tồn tại và test của client thất bại; nhóm cần làm rõ hợp đồng theo feature.
Một maintainer muốn công bố macro mới thay cho constructor, nhưng cú pháp của macro được dùng rộng trong tài liệu và dễ thay đổi; nhóm cần xác định phiên bản hóa cú pháp macro công khai.
Một package cho phép dùng trait nội bộ qua đường module vô tình pub, rồi bản sau ẩn module lại khiến client đang import trực tiếp bị lỗi; nhóm cần rà phạm vi public API thật sự.
Một thư viện thay đổi thứ tự Drop của các field trong cấu trúc quản lý tài nguyên và thấy callback của người dùng truy cập resource đã đóng; nhóm cần thiết kế hợp đồng hủy ổn định.
Một nhóm kiểm thử API generic chỉ trên String và Vec, rồi một kiểu không có Clone hoặc Send của khách làm compile thất bại; nhóm cần thiết kế compile-fail và compile-pass tests.
Một bộ test tương thích sử dụng doctest nhưng ví dụ phụ thuộc tính năng nightly và pipeline stable không nhận cú pháp; nhóm cần xác định chính sách toolchain khi phát hành crate.
Một maintainer muốn tăng hiệu năng bằng unsafe trong smart pointer tùy biến, nhưng behavior public vẫn phải an toàn cho mọi caller; nhóm cần xác định invariant và chiến lược kiểm chứng.
Một thư viện dữ liệu muốn lộ iterator và smart pointer tùy biến cho nhiều phiên bản Rust, nhưng thời gian compile và khả năng tương thích khác trên các target; nhóm cần thiết kế benchmark và CI đa cấu hình.