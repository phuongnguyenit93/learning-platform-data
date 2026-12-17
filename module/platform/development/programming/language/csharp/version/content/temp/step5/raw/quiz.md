Câu 1: Thư viện nâng cấp lên C# 7.0 cần trả nhiều giá trị có tên mà không tạo DTO; tính năng phù hợp là gì?
A. Anonymous type kết hợp reflection
B. Tuple và phép deconstruction
C. Dictionary cùng dynamic binding
D. Record struct với init property
Đáp án đúng: B

Câu 2: Trong C# 7.0, cách viết nào giúp khai báo biến kết quả ngay tại lời gọi TryParse?
A. Khai báo biến bằng using var
B. Khai báo biến qua global using
C. Khai báo ngay trong đối số out
D. Khai báo biến bằng ref readonly
Đáp án đúng: C

Câu 3: C# 7.0 bổ sung cách nào để vừa kiểm tra kiểu vừa lấy biến đã ép kiểu?
A. Dùng generic math qua interface
B. Mẫu is kèm biến được gán
C. Dùng mẫu list cùng pattern and
D. Dùng switch expression với not
Đáp án đúng: B

Câu 4: Khi tách logic chỉ dùng bên trong một method ở C# 7.0, nên chọn tính năng nào?
A. Hàm static abstract của interface
B. Hàm extension bên trong namespace
C. Hàm module initializer toàn cục
D. Hàm local function trong method
Đáp án đúng: D

Câu 5: Một ứng dụng console cần async Task Main mà không viết wrapper đồng bộ; mốc ngôn ngữ nào hỗ trợ?
A. C# 7.2 thêm async entry point
B. C# 7.3 thêm async entry point
C. C# 7.1 thêm async entry point
D. C# 7.0 thêm async entry point
Đáp án đúng: C

Câu 6: Khi muốn viết default mà compiler suy ra kiểu từ ngữ cảnh, cú pháp đó xuất hiện ở mốc nào?
A. C# 7.3 hỗ trợ default literal
B. C# 7.1 hỗ trợ default literal
C. C# 7.0 hỗ trợ default literal
D. C# 7.2 hỗ trợ default literal
Đáp án đúng: B

Câu 7: Trong C# 7.2, tham số in biểu thị hợp đồng nào với một struct lớn?
A. Truyền readonly bằng tham chiếu
B. Truyền bản sao và cho phép sửa giá trị
C. Truyền con trỏ bắt buộc trong unsafe
D. Truyền giá trị cùng cấp phát trên heap
Đáp án đúng: A

Câu 8: Khi thiết kế kiểu không được thoát khỏi stack vì giữ Span, tính năng C# 7.2 nào phù hợp?
A. Định nghĩa kiểu với required
B. Định nghĩa kiểu với ref struct
C. Định nghĩa kiểu với partial event
D. Định nghĩa kiểu với record class
Đáp án đúng: B

Câu 9: Thư viện C# 7.3 muốn ràng buộc generic T phải là enum; lựa chọn nào đúng?
A. Dùng generic constraint Enum
B. Dùng generic constraint Delegate
C. Dùng generic constraint class
D. Dùng generic constraint new()
Đáp án đúng: A

Câu 10: Một nhóm đổi biến ref local sang tham chiếu vị trí khác sau khi khai báo; mốc đầu tiên hỗ trợ là gì?
A. C# 7.3 cho phép gán lại ref local
B. C# 7.2 cho phép gán lại ref local
C. C# 7.1 cho phép gán lại ref local
D. C# 7.0 cho phép gán lại ref local
Đáp án đúng: A

Câu 11: Khi bật nullable reference types từ C# 8.0, tác động chính là gì?
A. Thay mọi class bằng nullable value type
B. Phân tích trạng thái null lúc biên dịch
C. Tự thêm validation cho mọi API runtime
D. Thêm ngoại lệ tự động lúc chạy chương trình
Đáp án đúng: B

Câu 12: Một thư viện net48 thêm default implementation vào interface nhưng muốn tương thích CLR cũ; điểm cần kiểm là gì?
A. File dự án có bật primary constructors
B. Compiler có hỗ trợ raw string literals
C. CLR hỗ trợ default interface method
D. Package có cung cấp collection expressions
Đáp án đúng: C

Câu 13: Trong C# 8.0, biểu thức nào cho phép chọn giá trị bằng các nhánh pattern ngắn gọn?
A. Switch statement chỉ chạy label
B. Using declaration giải phóng scope
C. Top-level statement tạo entry
D. Switch expression trả giá trị
Đáp án đúng: D

Câu 14: Một người dùng viết array[^1] để lấy phần tử cuối; cặp tính năng được đưa vào từ C# 8.0 là gì?
A. Union type và closed hierarchy
B. Index từ cuối và range slicing
C. Primary constructor và inline array
D. Collection expression với spread
Đáp án đúng: B

Câu 15: Trong C# 8.0, using declaration thay đổi thời điểm Dispose thế nào?
A. Dispose sau khi toàn bộ process thoát
B. Dispose ngay sau lệnh khai báo
C. Dispose khi garbage collector chạy
D. Dispose tại cuối scope chứa biến
Đáp án đúng: D

Câu 16: Dịch vụ đọc dòng dữ liệu async theo từng phần bằng await foreach; đặc tính nền tảng là gì?
A. Synchronous iterators với IEnumerator
B. IAsyncEnumerable cùng await foreach
C. Collection expressions với spread
D. Generic attributes với type arguments
Đáp án đúng: B

Câu 17: C# 8.0 thêm toán tử nào để gán giá trị chỉ khi biến hiện đang null?
A. Toán tử so khớp null pattern is
B. Toán tử lựa chọn target-typed new
C. Toán tử gán null-coalescing ??=
D. Toán tử null-conditional assignment ?.=
Đáp án đúng: C

Câu 18: Khi cần đánh dấu member của struct không sửa trạng thái instance, C# 8.0 hỗ trợ gì?
A. Khai báo closed trên struct member
B. Khai báo required trên struct member
C. Khai báo scoped trên struct member
D. Khai báo readonly trên struct member
Đáp án đúng: D

Câu 19: C# 9.0 giới thiệu record class chủ yếu giúp mô hình dữ liệu với hành vi nào?
A. So sánh bằng cùng địa chỉ đối tượng
B. So sánh giá trị theo thành phần
C. So sánh bằng định danh cơ sở dữ liệu
D. So sánh bằng tên type lúc runtime
Đáp án đúng: B

Câu 20: Một property chỉ được gán lúc khởi tạo object với init; tính năng này có từ đâu?
A. C# 10 bổ sung init accessor
B. C# 11 bổ sung init accessor
C. C# 8.0 bổ sung init accessor
D. C# 9.0 bổ sung init accessor
Đáp án đúng: D

Câu 21: Với record của C# 9.0, biểu thức with thường được dùng nhằm mục đích nào?
A. Tạo bản sao rồi thay một số giá trị
B. Gọi constructor mặc định của class
C. Sửa tại chỗ mọi property readonly
D. Chuyển record class sang value type
Đáp án đúng: A

Câu 22: Một chương trình C# 9.0 muốn bỏ khai báo class Program và Main truyền thống; cách nào đúng?
A. Sử dụng global using cho entry
B. Sử dụng file-scoped namespace cho entry
C. Sử dụng top-level statements cho entry
D. Sử dụng inline arrays cho entry
Đáp án đúng: C

Câu 23: Biểu thức is >= 0 and < 100 dựa trên cải tiến pattern matching nào?
A. Tuple pattern kết hợp collection spread
B. Property pattern kết hợp union case
C. Relational và logical patterns
D. List pattern kết hợp positional pattern
Đáp án đúng: C

Câu 24: Khi biết kiểu từ biến đích, C# 9.0 cho phép rút gọn new Constructor() bằng gì?
A. Implicit lambda parameter types
B. Target-typed new expression
C. Primary constructor declaration
D. Collection expression arguments
Đáp án đúng: B

Câu 25: Lợi ích của static lambda trong C# 9.0 là gì khi dùng callback nhỏ?
A. Tự chạy lambda trên thread riêng
B. Cấm lambda bắt biến bên ngoài
C. Tự cache kết quả trả về của lambda
D. Cho phép lambda sửa ref struct ngoài
Đáp án đúng: B

Câu 26: Một ứng dụng nâng C# 10 muốn dùng namespace chung ở nhiều file; công cụ cú pháp nào phù hợp?
A. Global using directive ở cấp dự án
B. File-local type trong từng file
C. Extension member trong static class
D. Using declaration cho mỗi biến
Đáp án đúng: A

Câu 27: Khi muốn giảm mức lồng dấu ngoặc của namespace trong C# 10, nên dùng gì?
A. Global namespace inheritance
B. Assembly-level namespace binding
C. Nested namespace expression
D. Namespace kiểu file-scoped
Đáp án đúng: D

Câu 28: C# 10 giới thiệu record struct với đặc điểm quan trọng nào?
A. Record có ngữ nghĩa reference type
B. Record bắt buộc dùng interface
C. Record không được phép có property
D. Record có ngữ nghĩa value type
Đáp án đúng: D

Câu 29: Tối ưu ghi log khi level bị tắt trong C# 10 liên quan tính năng nào?
A. Collection expression với spread
B. Interpolated string handler
C. List pattern cho chuỗi nội suy
D. Raw string literal không escape
Đáp án đúng: B

Câu 30: C# 10 cho phép viết property pattern lồng nhau ngắn hơn nhờ điều gì?
A. Extended property pattern theo đường dẫn
B. Partial property không có implementation
C. Extension property trên mọi interface
D. Nullable property với required init
Đáp án đúng: A

Câu 31: Một lambda có thể suy luận delegate type từ chính biểu thức thay vì luôn cần kiểu đích; mốc nào?
A. C# 10 bổ sung natural type cho lambda
B. C# 9 bổ sung natural type cho lambda
C. C# 11 bổ sung natural type cho lambda
D. C# 12 bổ sung natural type cho lambda
Đáp án đúng: A

Câu 32: Thuộc tính CallerArgumentExpression giúp truyền thông tin gì vào API kiểm tra đầu vào?
A. Tên assembly của caller đang thực thi
B. Kiểu generic sau JIT của lời gọi
C. Giá trị IL của tham số ở thời gian chạy
D. Tên biểu thức nguồn của đối số
Đáp án đúng: D

Câu 33: Khi nhúng văn bản JSON nhiều dấu nháy vào C# 11, tính năng nào giúp giảm escape?
A. Verbatim interpolated string từ C# 6
B. Raw string literal bằng dấu nháy ba
C. UTF-8 literal kèm hậu tố u8
D. Collection expression dùng ngoặc vuông
Đáp án đúng: B

Câu 34: C# 11 dùng required member nhằm bảo đảm điều gì khi tạo object?
A. Runtime tự ghi default cho từng member
B. Buộc khởi tạo các required members
C. Compiler tự thêm validation từ data annotation
D. Object luôn bất biến sau khi tạo xong
Đáp án đúng: B

Câu 35: Để viết thuật toán cộng chung cho nhiều numeric type trong C# 11, cần nền tảng nào?
A. Static abstract interface cho generic math
B. Generic attributes để biểu diễn numeric
C. Dynamic binder thay mọi constraint
D. Default interface instance methods cho LINQ
Đáp án đúng: A

Câu 36: Với literal "hello"u8 của C# 11, loại dữ liệu nhận được theo ngữ cảnh là gì?
A. ArraySegment<char> chứa ký tự
B. StringBuilder chứa chuỗi Unicode
C. ReadOnlyMemory<char> chứa ký tự
D. ReadOnlySpan<byte> chứa byte UTF-8
Đáp án đúng: D

Câu 37: C# 11 dùng list patterns để kiểm tra dữ liệu theo cách nào?
A. Tạo dữ liệu collection theo target type
B. So khớp cấu trúc và phần tử dãy
C. Tạo immutable collection bằng with
D. Khai báo constructor theo tên tham số
Đáp án đúng: B

Câu 38: C# 11 cho phép kiểu file-local để giải quyết nhu cầu nào của source generator?
A. Cấm khai báo kiểu generic trong file
B. Tránh xung đột tên kiểu giữa các file
C. Thay namespace bằng tên file tự động
D. Tự public mọi type sang assembly khác
Đáp án đúng: B

Câu 39: Khi attribute có tham số type generic, C# 11 hỗ trợ cú pháp nào?
A. Khai báo generic attribute có type args
B. Khai báo required property có type args
C. Khai báo extension property có type args
D. Khai báo method group gắn type args
Đáp án đúng: A

Câu 40: Với C# 11, scoped trong chữ ký ref nhằm kiểm soát điều gì?
A. Giới hạn escape của tham chiếu hoặc span
B. Bật đồng bộ liên luồng cho tham chiếu
C. Cho phép tham chiếu luôn lưu lên heap
D. Ép tham chiếu thành object nullable
Đáp án đúng: A

Câu 41: C# 12 mở rộng primary constructor sang loại khai báo nào ngoài record?
A. Chỉ enum và các generic parameter
B. Chỉ static class và module program
C. Chỉ interface và delegate mới dùng được
D. Class và struct thông thường
Đáp án đúng: D

Câu 42: Với primary constructor trên class thường ở C# 12, tham số tự sinh public property không?
A. Tự sinh event để báo giá trị mới
B. Luôn sinh property public như record
C. Không tự sinh public property
D. Luôn sinh field readonly public
Đáp án đúng: C

Câu 43: C# 12 bổ sung cú pháp nào để khởi tạo collection có target type rõ ràng?
A. Union declaration chứa ba case
B. Extension indexer dùng this[int]
C. Collection initializer dùng with(capacity:)
D. Collection expression dạng [1, 2, 3]
Đáp án đúng: D

Câu 44: Khi muốn ghép phần tử một dãy vào collection expression C# 12, cần dùng gì?
A. Null-conditional assignment ?.
B. Labeled continue tới vòng ngoài
C. Range pattern với dấu chấm
D. Spread element với toán tử ..
Đáp án đúng: D

Câu 45: C# 12 cho phép lambda nhận tham số tùy chọn bằng cơ chế nào?
A. Default value trực tiếp cho lambda parameter
B. Generic attribute trên lambda return
C. Primary constructor cho lambda expression
D. Required member cho lambda parameter
Đáp án đúng: A

Câu 46: Khi API muốn nhận biến theo tham chiếu readonly nhưng báo ý định ở call site, C# 12 có gì?
A. Required readonly property trong class
B. Readonly struct member trong method
C. Static readonly delegate trong event
D. Ref readonly parameter trong chữ ký
Đáp án đúng: D

Câu 47: C# 12 hỗ trợ inline array với mục tiêu nào cho kiểu dữ liệu hiệu năng cao?
A. Inline array trong struct
B. Mảng byte tự phân trang trên network
C. Record class chứa từng field tự sinh
D. Danh sách động luôn cấp phát qua heap
Đáp án đúng: A

Câu 48: C# 12 mở rộng using alias cho những type nào so với trước?
A. Tuple và array type cũng có thể alias
B. Chỉ function pointer khi dùng unsafe
C. Chỉ namespace và named class type
D. Chỉ generic interface ở file khác
Đáp án đúng: A

Câu 49: Trong C# 13, khai báo params có thể mở rộng ngoài array sang đối tượng nào?
A. Chỉ ref struct không generic
B. Chỉ object initializer dạng map
C. Chỉ collection expression literal
D. Span<T> và collection hợp lệ
Đáp án đúng: D

Câu 50: Khi biểu thức lock sử dụng System.Threading.Lock trong C# 13, compiler có thể làm gì?
A. Tự tạo SemaphoreSlim cho từng lần
B. Tự biến lock thành async await
C. Dùng EnterScope với scope có Dispose
D. Luôn dùng Monitor.Enter trên mọi lock
Đáp án đúng: C

Câu 51: Escape sequence \e được bổ sung trong C# 13 để biểu diễn ký tự nào?
A. Ký tự ESC với mã Unicode U+001B
B. Ký tự null với mã Unicode U+0000
C. Ký tự newline với mã Unicode U+000A
D. Ký tự tab với mã Unicode U+0009
Đáp án đúng: A

Câu 52: C# 13 cho phép ref struct đáp ứng vai trò nào được mở rộng?
A. Kế thừa một class có virtual methods
B. Được boxing thành object bất cứ lúc nào
C. Trở thành field của class tùy ý
D. Triển khai interface với hạn chế thích hợp
Đáp án đúng: D

Câu 53: Generic code C# 13 muốn chấp nhận type là ref struct, cần khai báo gì?
A. Ràng buộc interface cộng kiểu dynamic
B. Ràng buộc record và nullable value
C. Anti-constraint allow ref struct
D. Ràng buộc class và constructor new()
Đáp án đúng: C

Câu 54: Trong partial type, C# 13 cho phép chia declaration/implementation của gì?
A. Generic aliases và namespaces
B. Partial properties và indexers
C. Partial constructors và events
D. Extension properties và indexers
Đáp án đúng: B

Câu 55: C# 13 nới hạn chế về ref local trong async method theo hướng nào?
A. Được giữ qua mọi await trong toàn bộ method
B. Được boxing vào state machine một cách mặc định
C. Được dùng khi không qua điểm await không hợp lệ
D. Được ghi vào heap thông qua ref field
Đáp án đúng: C

Câu 56: Khi thư viện có overload mới và cũ nhưng muốn ưu tiên một overload, C# 13 hỗ trợ gì?
A. ExperimentalAttribute cho interface
B. InlineArrayAttribute cho method
C. OverloadResolutionPriorityAttribute
D. CallerArgumentExpressionAttribute
Đáp án đúng: C

Câu 57: Trong C# 14, extension members mới bổ sung loại thành viên nào ngoài method truyền thống?
A. Extension properties và members tĩnh
B. Record aliases và constructor groups
C. Readonly fields và virtual constructor
D. Required attributes và sealed namespaces
Đáp án đúng: A

Câu 58: C# 14 thêm từ khóa field trong property accessor nhằm làm gì?
A. Tham chiếu backing field do compiler sinh
B. Bật reflection đến mọi field trong type
C. Tạo global field xuyên các partial class
D. Tự cấp phát field trong mọi instance
Đáp án đúng: A

Câu 59: Khi viết customer?.Order = value trong C# 14, điều gì xảy ra nếu customer là null?
A. Tự tạo customer rồi tiến hành gán
B. Không gán và không tính vế phải
C. Ném NullReferenceException trước khi gán
D. Vẫn tính value nhưng bỏ bước gán
Đáp án đúng: B

Câu 60: C# 14 cho phép nameof(List<>) xử lý điều gì?
A. Tên của unbound generic type
B. Tên generic argument tại thời gian chạy
C. Tên của instance runtime generic
D. Tên của namespace thông qua reflection
Đáp án đúng: A

Câu 61: C# 14 cải thiện chuyển đổi implicit cho kiểu dữ liệu nào?
A. Task<T> và ValueTask<T>
B. IEnumerable<T> và IEnumerator<T>
C. Dictionary<K,V> và HashSet<T>
D. Span<T> và ReadOnlySpan<T>
Đáp án đúng: D

Câu 62: C# 14 mở rộng partial member cho những loại nào?
A. Records và interfaces
B. Enums và local functions
C. Constructors và events
D. Indexers và properties
Đáp án đúng: C

Câu 63: Trong C# 14, cơ chế compound assignment do người dùng định nghĩa liên quan gì?
A. Buộc dùng operator implicit cho mọi phép
B. Tự tạo mọi phép gán từ toán tử ==
C. Định nghĩa toán tử gán ghép như +=
D. Tự thay đổi phương thức Dispose khi +=
Đáp án đúng: C

Câu 64: C# 14 cho phép simple lambda parameter có modifier ra sao?
A. Dùng required trước tên mà không khai kiểu
B. ref/out không cần kiểu tường minh
C. Dùng closed trước tên mà không khai kiểu
D. Dùng namespace trước tên mà không khai kiểu
Đáp án đúng: B

Câu 65: C# 15 giới thiệu union type để biểu đạt kiểu giá trị như thế nào?
A. Luôn cấp phát thành một record class chung
B. Luôn ép các case thành một enum số
C. Nhận mọi subtype của object mà không giới hạn
D. Giới hạn ở các case type đã khai báo
Đáp án đúng: D

Câu 66: Trong C# 15, closed hierarchy kiểm soát việc kế thừa trực tiếp ra sao?
A. Chỉ runtime reflection mới được dẫn xuất
B. Chỉ project khác mới được dẫn xuất
C. Chỉ dẫn xuất trong cùng assembly
D. Chỉ lớp sealed mới được dẫn xuất
Đáp án đúng: C

Câu 67: Với C# 15, phần tử with(...) ở đầu collection expression hỗ trợ điều gì?
A. Thêm điều kiện where vào LINQ query
B. Truyền đối số cho constructor hay factory
C. Sửa property của collection đã tạo
D. Thực hiện cập nhật field trong record
Đáp án đúng: B

Câu 68: C# 15 cho phép extension indexer trong cấu trúc khai báo nào?
A. Indexers bên trong namespace alias
B. Indexers bên trong tuple pattern
C. Indexers bên trong union case
D. Indexers bên trong extension block
Đáp án đúng: D

Câu 69: Trong hai vòng lặp lồng nhau, C# 15 cho phép break outer để làm gì?
A. Lặp lại ngay vòng trong tại outer
B. Chỉ thoát vòng lặp trong cùng nhất
C. Thoát vòng lặp có nhãn outer
D. Tạo biến mới tên outer trong scope
Đáp án đúng: C

Câu 70: Trong C# 15, non-virtual static interface members có gì mới với runtime cũ?
A. Tự cho phép static abstract trên mọi runtime
B. Tự cho phép static virtual trên mọi runtime
C. Tự bật default instance method trên mọi runtime
D. Hỗ trợ runtime chưa có default interface impl
Đáp án đúng: D

Câu 71: C# 15 có memory-safety preview; để dùng phần quy tắc cập nhật cần lưu ý gì?
A. Chỉ bật Optimize và runtime AOT
B. Chỉ đổi TargetFramework lên net10.0
C. Bật preview cùng feature flag phù hợp
D. Chỉ bật Nullable mà không đổi compiler
Đáp án đúng: C

Câu 72: Trong C# 15, điểm khác giữa khai báo con trỏ và dereference ở preview mới là gì?
A. Mọi địa chỉ tự được GC kiểm soát
B. Dereference luôn an toàn ngoài unsafe
C. Dereference vẫn cần unsafe context
D. Mọi pointer đều tự biến thành Span<T>
Đáp án đúng: C

Câu 73: Dự án net11.0 dùng SDK .NET 11 và không đặt LangVersion; phiên bản C# mặc định là gì?
A. C# 15 theo target framework net11.0
B. C# 14 theo target framework net11.0
C. C# 13 theo target framework net11.0
D. C# 12 theo target framework net11.0
Đáp án đúng: A

Câu 74: Dự án net10.0 dùng SDK hỗ trợ và không đặt LangVersion; mặc định là gì?
A. C# 13 vì target framework net10.0
B. C# 14 vì target framework net10.0
C. C# 12 vì target framework net10.0
D. C# 15 vì target framework net10.0
Đáp án đúng: B

Câu 75: Dự án net9.0 dùng SDK hỗ trợ và không đặt LangVersion; mặc định là gì?
A. C# 15 vì target framework net9.0
B. C# 12 vì target framework net9.0
C. C# 14 vì target framework net9.0
D. C# 13 vì target framework net9.0
Đáp án đúng: D

Câu 76: Dự án net8.0 dùng SDK hỗ trợ và không đặt LangVersion; mặc định là gì?
A. C# 12 vì target framework net8.0
B. C# 11 vì target framework net8.0
C. C# 13 vì target framework net8.0
D. C# 14 vì target framework net8.0
Đáp án đúng: A

Câu 77: Thư viện netstandard2.0 không ghi LangVersion; compiler hiện đại thường chọn mặc định gì?
A. C# 9.0 theo target netstandard2.0
B. C# 10 theo target netstandard2.0
C. C# 8.0 theo target netstandard2.0
D. C# 7.3 theo target netstandard2.0
Đáp án đúng: D

Câu 78: Thư viện nhắm .NET Framework 4.8 không chỉ định LangVersion; mặc định ngôn ngữ nào?
A. C# 10 theo target .NET Framework
B. C# 8.0 theo target .NET Framework
C. C# 7.3 theo target .NET Framework
D. C# 9.0 theo target .NET Framework
Đáp án đúng: C

Câu 79: Khi đặt LangVersion=15 trên project nhắm net8.0, nhận định nào đúng?
A. Đây là cách nâng runtime net8.0 lên net11.0
B. Đây là cách tự cài mọi BCL API của net11.0
C. Đây là cấu hình mới hơn TFM và không được hỗ trợ
D. Đây là cách đổi output tự động thành netstandard
Đáp án đúng: C

Câu 80: Vì sao chỉ nâng LangVersion không bảo đảm dùng được API chỉ có trong .NET 11?
A. Cú pháp compiler không tự bổ sung API runtime
B. Runtime tự tạo mọi type thiếu khi biên dịch
C. LangVersion tự cập nhật tất cả NuGet package
D. BCL luôn nằm trọn trong phiên bản ngôn ngữ
Đáp án đúng: A

Câu 81: Một dự án không đặt LangVersion và một dự án đặt LangVersion=default khác nhau ở đâu?
A. Default tường minh dùng bản compiler mới nhất
B. Omit luôn bỏ qua TargetFramework lúc build
C. Default tường minh luôn bắt buộc C# 7.3
D. Omit luôn bật toàn bộ tính năng preview
Đáp án đúng: A

Câu 82: Trong dự án multi-target net8.0;net10.0, vì sao feature C# mới cần kiểm tra từng target?
A. Mọi target đều tự nhận API của net11.0
B. Compiler bắt buộc tạo cùng một TFM
C. API và hợp đồng runtime có thể khác nhau
D. NuGet tự chuyển syntax về ngôn ngữ cũ
Đáp án đúng: C

Câu 83: Một đội nâng SDK trong global.json nhưng giữ nguyên TargetFramework; điều gì cần kiểm tra?
A. Mọi dependency tự nâng lên net11.0
B. LangVersion luôn bị đặt thành preview
C. Compiler có thể mới còn TFM và API vẫn cũ
D. TargetFramework tự chuyển theo SDK đã pin
Đáp án đúng: C

Câu 84: Thư viện phát hành cho nhiều khách hàng muốn dùng cú pháp mới mà không làm hỏng runtime cũ; chiến lược nào đúng?
A. Chỉ cần chạy unit test trên máy build
B. Kiểm API hỗ trợ từng TFM và test thực thi
C. Chỉ cần bật LangVersion cao nhất hiện có
D. Chỉ cần đổi README ghi C# mới hơn
Đáp án đúng: B
