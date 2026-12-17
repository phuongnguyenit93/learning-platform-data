Một thư viện Rust có ba hàm xử lý riêng cho i32, f64 và một kiểu số tự định nghĩa, nhưng thuật toán giống nhau; bạn sẽ thiết kế hàm generic và các trait bound để loại bỏ trùng lặp mà vẫn giữ kiểm tra kiểu lúc biên dịch như thế nào?
Khi một hàm generic được gọi với nhiều kiểu dữ liệu khác nhau, bạn sẽ giải thích cách monomorphization ảnh hưởng tới mã máy, thời gian biên dịch và kích thước binary trong bản phát hành ra sao?
Một hàm in thông tin sản phẩm cần vừa định dạng được bằng Display vừa sao chép dữ liệu bằng Clone; bạn sẽ biểu diễn nhiều trait bound và đánh giá khi nào các ràng buộc này là quá chặt như thế nào?
Một phương thức generic có chữ ký dài với nhiều điều kiện trên type parameter và lifetime, khiến người đọc khó thấy hợp đồng API; bạn sẽ dùng where clause để tổ chức ràng buộc ra sao?
Một hàm generic tạo collection rỗng mà compiler không suy luận được kiểu phần tử từ bối cảnh, bạn sẽ xác định điểm cần thêm type annotation hoặc turbofish mà không làm API khó sử dụng như thế nào?
Hai tham số của một hàm phải có cùng kiểu cụ thể dù đều thỏa một trait, nhưng người viết dùng hai vị trí impl Trait độc lập; bạn sẽ phân tích hợp đồng kiểu và cách bảo đảm chúng đồng nhất như thế nào?
Một factory trả về impl Trait từ hai nhánh nhưng mỗi nhánh tạo một struct khác nhau cùng triển khai trait đó; bạn sẽ giải thích giới hạn kiểu ẩn duy nhất và các hướng thiết kế kết quả ra sao?
Một API có nhiều loại nguồn dữ liệu chỉ biết ở runtime nhưng caller cần lưu chúng trong một Vec; bạn sẽ so sánh generic parameter, enum và Box<dyn Trait> theo tiêu chí nào?
Một generic struct Cache<K,V> có một phương thức chỉ hoạt động khi K triển khai Eq và Hash; bạn sẽ đặt trait bounds ở struct, impl block hay phương thức để tránh hạn chế những chức năng không cần thiết như thế nào?
Một phương thức trên kiểu generic chỉ cần Clone ở bước tạo bản sao nhưng các phương thức khác không cần Clone; bạn sẽ thiết kế ràng buộc cục bộ để giữ API dễ mở rộng như thế nào?
Một thư viện dùng const generics để biểu diễn vector có kích thước cố định và caller truyền kích thước khác nhau; bạn sẽ phân tích khả năng kiểm tra kích thước lúc biên dịch và lựa chọn thay thế runtime ra sao?
Một hàm chuyển đổi mảng kích thước N vào cấu trúc mới nhưng kiểm thử cần cả N bằng 0 và N lớn; bạn sẽ thiết kế const generic và hợp đồng lỗi để tránh giả định về kích thước như thế nào?
Khi một hàm trả tham chiếu tới dữ liệu đã vay mượn từ đầu vào, bạn sẽ giải thích lifetime annotation mô tả quan hệ giữa các borrow chứ không kéo dài vòng đời dữ liệu như thế nào?
Một hàm nhận hai tham chiếu có lifetime khác nhau rồi muốn trả về một trong hai, nhưng caller dự kiến giữ kết quả lâu hơn một đầu vào; bạn sẽ xác định quan hệ lifetime cần công bố ra sao?
Một phương thức trên struct chứa tham chiếu dùng lifetime elision nhưng hàm free-standing với nhiều tham số tham chiếu không suy luận được lifetime đầu ra; bạn sẽ phân tích quy tắc elision trong hai trường hợp như thế nào?
Một callback cần chấp nhận tham chiếu với mọi lifetime mà caller cấp ở từng lần gọi; bạn sẽ diễn đạt yêu cầu bằng higher-ranked trait bound for<'a> và phân biệt với một lifetime cố định ra sao?
Một API lưu tham chiếu trong struct rồi đưa struct sang một thread có thể sống lâu hơn request tạo ra nó; bạn sẽ giải thích vì sao lifetime ở kiểu không tự bảo đảm dữ liệu tồn tại đủ lâu như thế nào?
Một generic type giữ PhantomData<T> mà không trực tiếp lưu giá trị T nhưng liên quan logic tới quyền sở hữu của T; bạn sẽ phân tích ảnh hưởng tới variance, drop checking và trait tự động ra sao?
Một thiết kế dùng type alias UserId = String nhưng mong trình biên dịch ngăn dùng OrderId ở chỗ cần UserId; bạn sẽ so sánh alias với newtype theo mức an toàn kiểu như thế nào?
Một thư viện dùng generic marker type để phân biệt trạng thái chưa xác thực và đã xác thực của session; bạn sẽ xây dựng typestate API để ngăn gọi sai phương thức ngay lúc biên dịch như thế nào?
Một type parameter xuất hiện trong API nhưng chỉ cần là Send khi được đưa vào worker thread; bạn sẽ quyết định vị trí đặt Send bound sao cho không làm tất cả đối tượng đều phải thỏa điều kiện ra sao?
Một hàm nhận dữ liệu đầu vào generic rồi muốn lưu trong một callback có lifetime 'static; bạn sẽ phân biệt yêu cầu sở hữu dữ liệu với việc dùng ràng buộc 'static trên kiểu như thế nào?
Một API generic dùng Into<String> cho đầu vào nhưng một số caller phải cấp phát mỗi lần, bạn sẽ phân tích lúc nào chọn AsRef<str>, Borrow<str> hay Into<String> theo ý nghĩa ownership ra sao?
Một phương thức nhận iterator generic qua IntoIterator thay vì buộc caller truyền Vec; bạn sẽ cân nhắc tính linh hoạt của API và giới hạn yêu cầu trên kiểu Item như thế nào?
Khi một trait generic được triển khai cho nhiều kiểu nhưng hai impl có thể trùng nhau ở một trường hợp, bạn sẽ phân tích quy tắc coherence và cách tránh overlapping implementations ra sao?
Một thư viện muốn triển khai trait chuẩn cho kiểu chuẩn mà không sở hữu bên nào, bạn sẽ giải thích orphan rule và những mẫu wrapper hoặc newtype để thay đổi thiết kế như thế nào?
Một nhóm muốn dùng specialization để tạo impl nhanh cho kiểu cụ thể và impl mặc định cho mọi kiểu khác, bạn sẽ đánh giá ràng buộc ổn định của ngôn ngữ và phương án thiết kế library ra sao?
Một chương trình generic được đánh giá nhanh trong benchmark nhỏ nhưng binary tăng kích thước vì nhiều instantiation; bạn sẽ xác định điểm cân bằng giữa static dispatch, dynamic dispatch và hiệu năng thực như thế nào?
Một thư viện xử lý dữ liệu muốn trait Parser xác định kiểu Output riêng cho từng implementation; bạn sẽ chọn associated type thay vì type parameter trên trait dựa vào quan hệ giữa implementation và kết quả như thế nào?
Một trait Iterator của thư viện được thiết kế với Item là associated type, nhưng nhóm muốn một kiểu có hai cách duyệt ra các loại Item khác nhau; bạn sẽ phân tích giới hạn và cách tách implementation ra sao?
Một trait cho phép phương thức trả về iterator vay mượn dữ liệu từ self với kiểu kết quả phụ thuộc lifetime; bạn sẽ sử dụng generic associated types để biểu diễn quan hệ này như thế nào?
Một thư viện định nghĩa lending iterator mà mỗi lượt lặp trả tham chiếu tới bộ đệm nội bộ, bạn sẽ phân tích vì sao Iterator thông thường và GAT có khả năng diễn tả các hợp đồng mượn khác nhau ra sao?
Một trait có phương thức generic tự do chọn kiểu T ở từng lần gọi và nhóm muốn dùng Box<dyn Trait>; bạn sẽ giải thích rào cản dyn compatibility và lựa chọn tách giao diện như thế nào?
Một trait trả Self trực tiếp từ một phương thức không có ràng buộc Sized rồi được dùng dưới dạng trait object, bạn sẽ xác định phương thức nào gây vấn đề và cách giữ API đối tượng động ra sao?
Một API trait object cần chỉ rõ associated type Item, nhưng người dùng khai báo dyn Trait mà không xác định Item trong nơi sử dụng; bạn sẽ thiết kế kiểu giao diện để truyền thông tin đó như thế nào?
Một hệ thống có nhiều implementation của một trait, mỗi implementation có cấu hình riêng nhưng dùng chung thuật toán kiểm tra đầu vào; bạn sẽ xác định phần nào đặt trong default method và phần nào yêu cầu override ra sao?
Một lớp wrapper dùng trait Display để in cho người dùng và Debug để ghi log điều tra lỗi; bạn sẽ phân biệt ý nghĩa hợp đồng của hai trait và cách tránh lộ thông tin nhạy cảm như thế nào?
Một API công khai đổi từ kiểu lỗi cụ thể sang một trait object Error vì nhiều loại lỗi phát sinh; bạn sẽ đánh giá khả năng downcast, giữ nguồn lỗi và tương thích caller ra sao?
Một type implement cả hai trait có phương thức trùng tên, khiến lời gọi t.method không xác định được ý định; bạn sẽ dùng cú pháp fully qualified để gọi đúng implementation như thế nào?
Một trait kế thừa từ một trait khác qua supertrait bound nhưng kiểu triển khai chỉ viết các phương thức của trait con; bạn sẽ giải thích trách nhiệm thỏa hợp đồng trait cha như thế nào?
Một trait định nghĩa associated constant được nhiều implementation sử dụng, nhưng một thuật toán generic lại giả định giá trị hằng là giống nhau với mọi kiểu; bạn sẽ phân tích điểm phụ thuộc vào implementation như thế nào?
Một kiểu Result được tạo từ lỗi thư viện ngoài, nhưng nhóm tự triển khai From theo cách làm mất thông tin ngữ cảnh; bạn sẽ lựa chọn From hay TryFrom để diễn đạt chuyển đổi không thể thất bại như thế nào?
Một bộ giải mã có thể từ chối dữ liệu sai định dạng nhưng API đang dùng From thay vì TryFrom, bạn sẽ thiết kế kết quả và kiểu lỗi để caller phân biệt hợp lệ với thất bại như thế nào?
Một thư viện tự triển khai PartialEq cho đối tượng có nhiều trạng thái nhưng quên đồng bộ Hash, khiến HashSet hoạt động không nhất quán; bạn sẽ thiết kế bộ bất biến của các trait so sánh ra sao?
Một kiểu chứa số thực có giá trị NaN nhưng nhóm muốn triển khai Ord để sắp xếp toàn phần; bạn sẽ đánh giá điều kiện của Ord và chính sách xử lý NaN như thế nào?
Một container generic yêu cầu dữ liệu phải Send để chuyển quyền sở hữu giữa thread, trong khi dữ liệu khác chỉ dùng nội bộ; bạn sẽ quyết định nơi đặt Send bound theo mục đích của API như thế nào?
Một struct bọc Rc<T> được đưa vào shared state giữa các thread rồi compiler từ chối Send hoặc Sync; bạn sẽ giải thích vai trò auto traits và lý do việc bọc kiểu không tự tạo an toàn luồng như thế nào?
Một thư viện trait muốn ngăn crate bên ngoài tự tạo implementation nhưng vẫn cho họ sử dụng mọi phương thức, bạn sẽ áp dụng sealed trait pattern và cân nhắc tác động về khả năng mở rộng như thế nào?
Một crate công khai blanket implementation cho mọi T thỏa một trait chung, sau đó muốn thêm implementation đặc biệt cho một kiểu cụ thể; bạn sẽ phân tích giới hạn coherence và rủi ro semver ra sao?
Một trait method sử dụng impl Trait cho giá trị trả về và người dùng muốn lưu kết quả từ nhiều implementation vào cùng một collection động; bạn sẽ làm rõ giới hạn của các kiểu ẩn và kiểu xóa như thế nào?
Một thư viện cung cấp cả &dyn Trait và Box<dyn Trait> trong API; bạn sẽ phân biệt hợp đồng mượn, sở hữu và cấp phát để chọn dạng tham số hoặc kết quả thích hợp như thế nào?
Một phép dispatch qua dyn Trait diễn ra trong vòng lặp hiệu năng cao nhưng nhóm đoán vtable luôn là nút thắt; bạn sẽ thiết kế cách đo để tách chi phí dispatch và công việc thực của method ra sao?
Một API trait nhận self theo giá trị trong một phương thức tiêu thụ object, nhưng caller đang giữ &dyn Trait; bạn sẽ giải thích vì sao hợp đồng receiver và Sized ảnh hưởng cách gọi ra sao?
Một type có inherent method và trait method cùng tên; bạn sẽ giải thích quy tắc chọn lời gọi khi dùng cú pháp method thông thường và khi cần chọn rõ trait ra sao?
Một thư viện muốn cung cấp cách tạo giá trị mặc định cho nhiều cấu trúc nhưng một số cấu trúc cần kiểm tra điều kiện bắt buộc; bạn sẽ phân biệt Default với constructor có thể thất bại như thế nào?
Một trait của hệ thống được gắn thêm yêu cầu Clone để tiện sao chép implementation, nhưng API đang dùng dyn Trait; bạn sẽ đánh giá vì sao ràng buộc đó ảnh hưởng khả năng tạo trait object và cách thiết kế clone động ra sao?
Một closure chỉ đọc một giá trị cấu hình từ scope ngoài nhưng nhóm khai báo nó trong API chỉ nhận FnOnce; bạn sẽ phân biệt mức cam kết của Fn, FnMut và FnOnce theo cách capture và số lần gọi như thế nào?
Một callback phải tăng bộ đếm cục bộ sau mỗi sự kiện, nhưng hàm đăng ký chỉ nhận Fn thay vì FnMut; bạn sẽ thiết kế hợp đồng callback và quyền truy cập trạng thái để đáp ứng nhu cầu ra sao?
Một closure di chuyển String ra khỏi môi trường khi được gọi nên chỉ có thể tiêu thụ một lần, nhưng hệ thống event muốn gọi nó lặp lại; bạn sẽ phân tích trait FnOnce và cách tổ chức lại dữ liệu như thế nào?
Một closure dùng move để đưa dữ liệu vào worker thread, nhưng người viết nghĩ move luôn làm mọi giá trị được copy; bạn sẽ giải thích ownership, clone tường minh và chi phí giữ dữ liệu như thế nào?
Một API lưu callback sau khi hàm thiết lập đã return nhưng closure đang mượn biến cục bộ của hàm thiết lập; bạn sẽ phân tích lifetime của capture và các phương án chuyển quyền sở hữu ra sao?
Một closure được truyền vào thread::spawn có generic bound Send + 'static nhưng chứa Rc<RefCell<T>>; bạn sẽ giải thích tại sao những ràng buộc của callback không được thỏa như thế nào?
Một bộ xử lý callback cần lưu nhiều closure có môi trường capture khác nhau trong cùng một vector; bạn sẽ so sánh generic type parameter và Box<dyn Fn()> về kiểu dữ liệu và quyền sở hữu ra sao?
Một thư viện cung cấp hàm nhận impl Fn(&str) -> bool, nhưng caller muốn giữ lại callback để dùng trong thời gian dài; bạn sẽ làm rõ lifetime và yêu cầu sở hữu trong chữ ký API như thế nào?
Một builder nhận nhiều closure để tùy chỉnh pipeline, nhưng cần bảo đảm callback được gọi đúng một lần khi build hoàn tất; bạn sẽ đánh giá nhận FnOnce thay vì Fn hay FnMut ra sao?
Một iterator được tạo bằng map nhưng không có tác vụ nào xảy ra cho tới khi được consume, khiến lập trình viên không thấy log trong callback; bạn sẽ giải thích tính lazy và cách thiết kế điểm tiêu thụ dữ liệu như thế nào?
Một API nhận Vec<Record> rồi gọi into_iter khiến vector không thể được sử dụng tiếp, nhưng caller vẫn cần dữ liệu gốc; bạn sẽ phân biệt iter, iter_mut và into_iter theo ownership như thế nào?
Một chuỗi iterator dùng filter rồi map và nhóm dự kiến filter được áp dụng sau phép biến đổi; bạn sẽ phân tích thứ tự adapter và kiểu Item ở từng bước như thế nào?
Một hàm generic gọi collect nhưng trình biên dịch không biết kết quả là Vec, HashSet hay collection khác; bạn sẽ giải thích cách chỉ định kiểu đích và vai trò FromIterator như thế nào?
Một pipeline chuyển String sang số, dừng ở giá trị không parse được và cần trả lỗi có ngữ cảnh; bạn sẽ chọn collect vào Result hay try_fold để xử lý dừng sớm ra sao?
Một phép tính tổng có thể tràn số và cần kết thúc ngay ở phần tử gây lỗi thay vì bỏ qua, bạn sẽ thiết kế Iterator::try_fold với phép tính có kiểm tra như thế nào?
Một iterator lồng chứa nhiều tập dữ liệu con và nhóm muốn tạo một chuỗi phẳng, bạn sẽ phân biệt flat_map với flatten và đánh giá các kiểu đầu ra được phép như thế nào?
Một tác vụ nối các phần tử của hai iterator có độ dài khác nhau bằng zip nhưng số phần tử kết quả ít hơn tổng mong đợi; bạn sẽ giải thích điều kiện dừng và cách tránh làm mất dữ liệu ra sao?
Một người dùng gọi enumerate sau khi filter và tưởng chỉ số luôn là vị trí phần tử trong collection gốc; bạn sẽ phân tích sự khác biệt giữa chỉ số sau lọc và chỉ số ban đầu như thế nào?
Một hệ thống cần nhìn trước một phần tử để quyết định nhóm dữ liệu nhưng không được tiêu thụ nó vĩnh viễn; bạn sẽ dùng Peekable và xác định giới hạn của cách nhìn trước ra sao?
Một hàm vừa cần đọc vài phần tử đầu iterator vừa trả phần còn lại cho caller; bạn sẽ áp dụng by_ref và giải thích vì sao borrow iterator ảnh hưởng quyền sử dụng sau đó như thế nào?
Một thư viện tự triển khai Iterator cho cấu trúc cây nhưng method next có thể trả None tạm thời rồi tiếp tục có dữ liệu, khiến caller hiểu sai ý nghĩa kết thúc; bạn sẽ thiết kế contract ra sao?
Một bộ lặp hỗ trợ cả next và next_back nhưng khi dùng lẫn hai hướng lại trả trùng phần tử; bạn sẽ thiết kế trạng thái cho DoubleEndedIterator để mỗi phần tử chỉ được lấy một lần như thế nào?
Một custom iterator được gắn FusedIterator dù sau khi trả None có thể tạo dữ liệu mới, bạn sẽ giải thích tính đúng đắn của marker trait và hậu quả đối với adapter dựa trên nó ra sao?
Một iterator nắm tham chiếu tới bộ nhớ của owner nhưng owner có thể bị hủy trước khi iterator được sử dụng, bạn sẽ thiết kế lifetime của iterator để compiler bảo vệ quan hệ này như thế nào?
Một pipeline iterator dùng inspect để ghi log từng phần tử, nhưng chỉ lấy một phần nhỏ kết quả bằng take; bạn sẽ giải thích thời điểm chạy side effect và số phần tử thực sự được xử lý ra sao?
Một nhóm thay vòng lặp for bằng nhiều adapter iterator rồi khẳng định luôn chạy nhanh hơn và ít allocation hơn; bạn sẽ xây benchmark kiểm tra tác động của boxing, collect và tối ưu compiler như thế nào?
Một iterator tự sinh dữ liệu bằng std::iter::from_fn và giữ biến trạng thái trong closure; bạn sẽ kiểm tra lúc nào trả None, cách giới hạn số bước và khả năng gọi lại như thế nào?
Một hàm nhận nguồn dữ liệu có thể vô hạn nhưng dùng collect để gom tất cả vào bộ nhớ; bạn sẽ đề xuất hợp đồng iterator, giới hạn kết quả và cách tiêu thụ từng phần như thế nào?
Một enum danh sách liên kết có biến thể chứa chính enum đó và compiler báo kích thước đệ quy không xác định; bạn sẽ dùng Box<T> để tạo mức gián tiếp và giải thích đánh đổi về cấp phát như thế nào?
Một hàm trả Box<LargeObject> rồi caller hiểu nhầm rằng mọi lần truyền Box đều sao chép toàn bộ LargeObject; bạn sẽ phân tích chuyển ownership của con trỏ và thời điểm dữ liệu thật được sao chép ra sao?
Một thư viện nhận nhiều loại plugin qua Box<dyn Plugin> nhưng mỗi lần gọi API lại cấp phát một box mới; bạn sẽ xác định khi nào dùng tham chiếu trait object thay cho sở hữu heap ra sao?
Một hệ thống giao diện dùng Rc<Model> để chia sẻ cùng một object giữa nhiều thành phần, nhưng người viết nghĩ Rc::clone tự tạo bản sao dữ liệu; bạn sẽ giải thích tham chiếu mạnh và ảnh hưởng đến vòng đời object như thế nào?
Hai node của đồ thị dùng Rc để tham chiếu lẫn nhau, khiến không có node nào được drop sau khi bỏ danh sách gốc; bạn sẽ thiết kế quan hệ sở hữu bằng Rc và Weak để ngăn chu trình như thế nào?
Một observer lưu Weak<Session> rồi được gọi sau khi session đã kết thúc, bạn sẽ giải thích cách upgrade trả kết quả và chính sách xử lý khi đối tượng đích đã bị giải phóng như thế nào?
Một cache được chia sẻ giữa nhiều thread bằng Arc<T>, nhưng kiểu T bên trong không đáp ứng Send hoặc Sync; bạn sẽ phân tích vì sao atomic reference count không tự làm dữ liệu bên trong an toàn luồng như thế nào?
Một nhóm bọc RefCell<State> trong Arc rồi cố chuyển sang thread khác để chia sẻ trạng thái có thể thay đổi; bạn sẽ giải thích giới hạn thread-safety của RefCell và lựa chọn phù hợp ra sao?
Một dịch vụ dùng Arc<Mutex<State>> cho nhiều worker, nhưng giữ MutexGuard khi gọi một tác vụ có thể chờ lâu, khiến các request khác bị nghẽn; bạn sẽ tổ chức phạm vi khóa ra sao?
Một cấu hình dùng Arc<RwLock<Config>> có rất nhiều thao tác đọc và ít ghi, nhưng hệ thống vẫn chậm khi đồng thời tăng; bạn sẽ đánh giá chi phí khóa và tính phù hợp của RwLock so với snapshot bất biến như thế nào?
Một chương trình dùng Mutex để bảo vệ collection, nhưng một nhánh ném panic trong vùng giữ khóa; bạn sẽ phân tích trạng thái poison của std::sync::Mutex và cách xử lý lỗi có ý thức như thế nào?
Một hàm lấy hai MutexGuard để cập nhật hai tài khoản nhưng các thread khác khóa theo thứ tự ngược lại; bạn sẽ thiết kế quy ước lấy khóa để tránh deadlock như thế nào?
Một ứng dụng đơn luồng dùng RefCell để cập nhật object chia sẻ qua nhiều callback, nhưng một callback mượn mutable khi còn immutable borrow sống và gây panic; bạn sẽ thiết kế phạm vi borrow ra sao?
Một struct chứa bộ đếm nhỏ có kiểu Copy và được cập nhật từ các phương thức nhận &self; bạn sẽ cân nhắc Cell<T> với RefCell<T> dựa trên ngữ nghĩa giá trị và loại kiểm tra borrow như thế nào?
Một callback giữ RefMut<State> trong khi gọi một callback khác có thể mượn lại state, khiến runtime panic; bạn sẽ phân tích vấn đề tái nhập và điểm nên thả borrow trước khi gọi bên ngoài ra sao?
Một cây object chạy trên một thread cần nhiều owner cùng chỉnh một trạng thái chung, bạn sẽ đánh giá mẫu Rc<RefCell<T>> và những bất biến nghiệp vụ vẫn phải tự bảo vệ như thế nào?
Một parser nhận &str thường trả lại chính phần dữ liệu đầu vào nhưng đôi khi cần tạo chuỗi đã chuẩn hóa; bạn sẽ dùng Cow<str> để biểu diễn đường mượn và đường sở hữu như thế nào?
Một hàm nhận Cow<[u8]> và chỉ thực hiện sửa dữ liệu trong vài tình huống hiếm; bạn sẽ phân tích khi nào clone-on-write tạo bản sao và cách tránh cấp phát không cần thiết như thế nào?
Một ứng dụng muốn khởi tạo cấu hình global đúng một lần từ dữ liệu runtime, nhưng đang dùng mutable static không an toàn; bạn sẽ thiết kế cơ chế khởi tạo bằng OnceLock và quản lý lỗi như thế nào?
Một bộ nhớ đệm chỉ dùng trong một thread cần lazy initialization từ &self mà không muốn dùng Mutex; bạn sẽ phân biệt OnceCell với OnceLock theo điều kiện đồng thời như thế nào?
Một future có các trường tham chiếu tới vị trí bộ nhớ nội bộ và không được dịch chuyển sau khi được pin; bạn sẽ giải thích vai trò của Pin và điều gì vẫn cần bảo đảm trong thiết kế self-referential như thế nào?
Một generic API nhận Pin<&mut T> nhưng loại T triển khai Unpin, nhóm lại nghĩ mọi thao tác thay giá trị đều bị cấm; bạn sẽ phân tích quan hệ giữa Pin, Unpin và tính an toàn khi di chuyển như thế nào?
Một newtype smart pointer tự triển khai Deref tới kiểu bên trong, khiến nhiều phương thức của kiểu đích được gọi trực tiếp từ wrapper; bạn sẽ giải thích deref coercion và cân nhắc mức phơi bày API như thế nào?
Một object đóng file trong Drop nhưng nhóm dựa vào thời điểm garbage collector hoạt động để dự đoán tài nguyên được nhả; bạn sẽ giải thích thời điểm chạy destructor của Rust và các tình huống ngoại lệ như thế nào?
Một thư viện gọi std::mem::forget để giữ một giá trị không bị drop mà không giới hạn số lần thực hiện, khiến tài nguyên tăng dần; bạn sẽ phân tích hợp đồng sở hữu và hậu quả của việc cố ý quên destructor như thế nào?
Một wrapper dùng ManuallyDrop để điều khiển thời điểm giải phóng đối tượng native, nhưng sau đó vô tình làm drop hai lần qua một nhánh lỗi; bạn sẽ xác định các bất biến ownership cần duy trì như thế nào?
Một cache dùng Arc::clone rất nhiều lần rồi muốn sửa một cấu hình riêng cho từng request bằng Arc::make_mut, bạn sẽ giải thích cơ chế copy-on-write và ảnh hưởng khi có nhiều owner như thế nào?
Một thư viện muốn thu hồi dữ liệu từ Arc<T> sau khi các component kết thúc nhưng vẫn còn các clone ở nơi khác; bạn sẽ đánh giá phương án thử lấy ownership và cách chẩn đoán tham chiếu còn sống ra sao?
Một thư viện lặp lại nhiều đoạn khởi tạo trường cho các kiểu dữ liệu khác nhau và muốn sinh mã lúc biên dịch, bạn sẽ xác định trường hợp nên dùng macro_rules! thay vì hàm generic như thế nào?
Một macro_rules! nhận danh sách các biểu thức phân tách bằng dấu phẩy và phải hỗ trợ số phần tử thay đổi, bạn sẽ thiết kế matcher repetition và xử lý dấu phẩy cuối tùy chọn ra sao?
Một macro cần chấp nhận một identifier ở vị trí khai báo biến nhưng người dùng truyền một biểu thức phức tạp, bạn sẽ phân biệt các fragment specifier ident, expr và tt khi thiết kế cú pháp như thế nào?
Một macro ghi log nhận một biểu thức có side effect, nhưng đoạn expansion vô tình dùng biểu thức đó hai lần; bạn sẽ thiết kế mã sinh ra để chỉ đánh giá đối số một lần như thế nào?
Một macro được gọi bên trong một function đã có biến tên temp, và mã expansion cũng khai báo temp; bạn sẽ giải thích macro hygiene và cách tránh va chạm tên theo ngữ cảnh ra sao?
Một macro được export từ crate thư viện rồi dùng ở crate khác nhưng expansion tham chiếu helper bằng tên không có đường dẫn, bạn sẽ dùng $crate hoặc API công khai để tránh phụ thuộc scope của caller như thế nào?
Một macro_rules! sinh nhiều biểu thức nối tiếp nhưng người gọi sử dụng nó trong một biểu thức điều kiện, bạn sẽ thiết kế expansion thành block và bảo đảm kết quả cuối cùng có kiểu mong muốn ra sao?
Một macro nhận nhiều cặp key-value nhưng thông báo lỗi cú pháp khi người dùng truyền thiếu dấu phân tách rất khó hiểu, bạn sẽ cân nhắc quy tắc matcher và khả năng cung cấp diagnostics dễ đọc như thế nào?
Một nhóm viết macro nhằm kiểm tra quy tắc nghiệp vụ dựa trên kiểu dữ liệu sau khi type checking, bạn sẽ giải thích giới hạn thông tin tại thời điểm macro expansion và lựa chọn thay thế ra sao?
Một thư viện cần tự sinh implementation Serialize cho các struct của người dùng dựa trên tên trường, bạn sẽ xác định khi nào dùng derive procedural macro thay cho declarative macro như thế nào?
Một procedural macro derive cần đọc cấu trúc syntax của enum và struct, bạn sẽ tổ chức parsing TokenStream và sinh code sao cho không phụ thuộc tên biến của caller như thế nào?
Một attribute procedural macro được gắn lên phương thức để tạo mã đo thời gian, nhưng signature và các attribute khác của phương thức bị thay đổi ngoài ý muốn; bạn sẽ thiết kế việc bảo toàn bề mặt API như thế nào?
Một function-like procedural macro nhận token của một DSL cấu hình và sinh một biểu thức Rust, bạn sẽ thiết kế thông báo lỗi có vị trí nguồn hữu ích khi cú pháp DSL sai như thế nào?
Một procedural macro hiện được build trong cùng crate thư viện và nhóm muốn đưa nó vào hệ thống phát hành, bạn sẽ tổ chức crate proc-macro riêng và cơ chế re-export để caller dùng thuận tiện như thế nào?
Một procedural macro sinh mã gọi tên crate phụ thuộc bằng đường dẫn tuyệt đối cố định, nhưng downstream đổi tên dependency trong Cargo.toml; bạn sẽ đánh giá cách làm cho code generation tương thích như thế nào?
Một macro derive tự động thêm trait bound T: Default cho mọi generic parameter, dù một số trường không cần điều kiện đó; bạn sẽ xác định bound tối thiểu để không từ chối các kiểu hợp lệ như thế nào?
Một dự án upgrade phiên bản một macro crate và phát hiện mã được sinh có hành vi khác dù phần mã gọi macro giữ nguyên, bạn sẽ thiết kế test expansion và kiểm tra tương thích như thế nào?
Một thư viện công khai struct với các trường public để downstream khởi tạo bằng struct literal, rồi muốn thêm trường bắt buộc trong bản vá; bạn sẽ đánh giá thay đổi này theo semver và cách thiết kế API bền vững ra sao?
Một enum public được dùng trong match đầy đủ ở crate khách hàng, nhưng thư viện bổ sung một variant mới khiến mã khách hàng không biên dịch; bạn sẽ sử dụng non_exhaustive hoặc chiến lược versioning như thế nào?
Một trait public được các crate bên ngoài triển khai, sau đó thư viện thêm một phương thức bắt buộc; bạn sẽ giải thích vì sao thay đổi này ảnh hưởng khả năng biên dịch của downstream như thế nào?
Một thư viện muốn thêm default method cho một trait công khai để giữ tương thích, nhưng method mới trùng tên với một trait khác đang trong scope của khách hàng; bạn sẽ phân tích tác động lên resolution ra sao?
Một API generic trước đây chỉ cần T: Debug, nhưng bản mới thêm T: Clone để phục vụ logic bên trong; bạn sẽ đánh giá ảnh hưởng tới người dùng và lựa chọn thiết kế để tránh breaking change như thế nào?
Một thư viện thay tham số của hàm từ &str sang String nhằm đơn giản hóa implementation, khiến các caller đang truyền string slice phải sửa mã; bạn sẽ phân tích tương thích chữ ký và phương án giữ API ổn định như thế nào?
Một API trước đây trả struct cụ thể rồi được đổi thành impl Trait cùng hành vi, khiến downstream không còn gọi được các phương thức riêng của struct; bạn sẽ đánh giá bề mặt kiểu đã công bố như thế nào?
Một crate thêm blanket impl cho một tập kiểu rộng nhưng downstream có implementation giao thoa với quy tắc coherence, bạn sẽ phân tích rủi ro breaking change và phương án giới hạn extension points ra sao?
Một crate dùng cargo features cho các backend tùy chọn, nhưng hai tính năng kích hoạt cùng lúc làm đường biên dịch sai khác với chạy từng feature riêng; bạn sẽ thiết kế kiểm thử tổ hợp features ra sao?
Một thư viện tăng phiên bản MSRV vì đưa vào cú pháp và API chuẩn mới, nhưng nhiều downstream vẫn build bằng trình biên dịch cũ; bạn sẽ thiết lập chính sách MSRV và truyền thông khi phát hành như thế nào?
Một nhóm muốn phát hành bản nâng cấp lớn của thư viện nhưng thiếu tài liệu về lifetime, trait bounds và các macro đã export, bạn sẽ thiết kế kiểm thử biên dịch downstream và quy trình rà soát semver như thế nào?
