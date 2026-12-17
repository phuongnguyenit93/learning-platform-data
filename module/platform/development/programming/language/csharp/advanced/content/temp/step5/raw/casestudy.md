Một hệ thống lưu trữ cần tái sử dụng Repository cho Customer có khóa Guid và Invoice có khóa int, nhưng API generic hiện ép mọi đối tượng dùng khóa string khiến truy vấn phải chuyển kiểu thủ công.
Một API cache generic nhận T nhưng chỉ dùng chuỗi ID làm khóa, nên hai kiểu bản ghi có cùng ID làm dữ liệu được truy xuất bằng sai kiểu tại thời điểm chạy.
Một thư viện xử lý đơn hàng muốn gọi Validate trên T nhưng chỉ có ràng buộc where T : class, nên trình biên dịch không xác nhận được phương thức của hợp đồng nghiệp vụ.
Một factory generic dùng where T : new() dù một số đối tượng miền chỉ có constructor yêu cầu tham số và kiểm tra bất biến, khiến thư viện không tạo được các kiểu cần hỗ trợ.
Một Dictionary dùng kiểu khóa generic có thể null và nhóm phát hiện cảnh báo khi khai báo; API chưa biểu đạt điều kiện notnull tương ứng với yêu cầu của collection.
Một bộ xử lý binary dùng where T : struct rồi sao chép trực tiếp byte, dù struct đầu vào vẫn có thể chứa trường kiểu tham chiếu khiến cách biểu diễn không an toàn.
Một module tương tác mã native muốn chỉ nhận kiểu dữ liệu không chứa tham chiếu được quản lý, nhưng ràng buộc struct hiện cho phép nhiều loại không đáp ứng mục tiêu.
Một hệ thống trạng thái có nhiều enum riêng và cần hàm generic đọc tên trạng thái, nhưng hàm chấp nhận mọi struct nên số decimal cũng được truyền vào.
Một API đăng ký callback chỉ muốn nhận kiểu delegate, nhưng đang nhận object rồi ép kiểu lúc thực thi khiến lỗi chữ ký xuất hiện muộn.
Một thư viện generic tự dùng toán tử lớn hơn để sắp xếp T, nhưng các class miền chỉ hỗ trợ IComparer<T> nên việc biên dịch thuật toán thất bại.
Một API sắp xếp cho người dùng truyền IComparer<T> nhưng triển khai vẫn dùng Comparer<T>.Default, làm thứ tự tên theo quy tắc ứng dụng bị bỏ qua.
Một phương thức generic lấy hai tham số thuộc các lớp con khác nhau của cùng interface, nhưng suy luận kiểu chỉ dựa trên chữ ký hiện tại dẫn tới lỗi gọi không mong đợi.
Hai overload generic của một API gần giống nhau khiến lời gọi truyền null literal không chọn được phương thức rõ ràng, gây lỗi biên dịch sau khi mở rộng thư viện.
Một màn báo cáo có IEnumerable<SpecialReport> và cần truyền tới hàm nhận IEnumerable<BaseReport>, trong khi đồng đội lại giả định List<T> cũng hiệp biến theo cùng cách.
Một service đăng ký Action<DerivedEvent> vào nơi yêu cầu Action<BaseEvent>, nhưng chiều phương sai ngược của delegate không cho phép thay thế thiếu an toàn này.
Một bộ sắp xếp dùng IComparer<BaseItem> cho dãy DerivedItem, còn nhóm lại tạo comparer phụ riêng do chưa nhận diện khả năng tương thích theo phương sai.
Một API nhận IList<BaseItem> nhưng đối số là List<SpecialItem>, và mã gọi dự định thêm BaseItem khác loại vào danh sách nếu ép kiểu thành công.
Một plugin truyền struct qua interface không generic trong vòng lặp tính toán lớn, khiến profiling cho thấy boxing phát sinh ở từng bản ghi.
Một factory buộc where T : new() nhưng đối tượng T có required member chưa được khởi tạo, khiến API xây dựng không thể đáp ứng hợp đồng của model.
Một bộ tạo đối tượng nhận Func<T> qua dependency injection thay vì ép constructor rỗng, nhưng callback đang trả về thực thể dùng chung sai vòng đời.
Một lớp GenericCache<T> lưu trạng thái trong static field, trong khi đội phát triển giả định cache đó được chia sẻ cho mọi kiểu đóng GenericCache<Customer> và GenericCache<Order>.
Một trình nạp plugin tạo kiểu generic qua MakeGenericType bằng reflection, nhưng đối số kiểu không đáp ứng constraint khiến thao tác tạo kiểu đóng ném ngoại lệ.
Một module tính toán trên int, decimal và double cần phép cộng của T, nhưng bản triển khai chỉ biết IComparable<T> và chưa có hợp đồng cho toán học generic.
Một hàm generic dùng default(T) để biểu diễn không tìm thấy kết quả, khiến giá trị int bằng 0 hợp lệ không thể phân biệt với bản ghi vắng mặt.
Một hàm generic trả T? khi không tìm thấy nhưng không có constraint, và người gọi đang hiểu dấu hỏi theo cùng cách cho cả reference type lẫn value type.
Một repository buộc where T : class trong khi người dùng muốn truyền Nullable<int>, khiến lỗi constraint không phù hợp với dữ liệu cần xử lý.
Một API sắp xếp yêu cầu IComparable<T> nhưng nhiều object cũ chỉ triển khai IComparable không generic, gây gián đoạn khi nâng cấp phương thức dùng chung.
Một bộ nạp dữ liệu dùng dynamic để gọi Add trên collection generic, nên lỗi thiếu hợp đồng chỉ xuất hiện khi import tệp thực tế trong production.
Một hàm generic nhận IEnumerable<T> từ nguồn chỉ cho phép duyệt một lần, nhưng gọi Count và ElementAt nhiều lần khiến kết quả sai hoặc nguồn bị đọc lại.
Một API dùng ràng buộc notnull cho TKey nhưng mã gọi bỏ qua nullable warnings, dẫn đến giá trị null đi vào Dictionary và phát sinh lỗi khi chạy.
Một lớp generic gọi tác vụ bất đồng bộ với CancellationToken nhưng bỏ token khi chuyển sang repository, khiến kết quả cũ vẫn cập nhật sau khi màn đã đóng.
Một thư viện có overload nhận object và overload generic nhận T, nên đổi kiểu tĩnh của biến trong code khách hàng làm thay đổi overload được chọn.
Một dự án định áp dụng generic math của .NET mới nhưng cần hỗ trợ runtime cũ, khiến việc chia sẻ thư viện và ràng buộc kiểu số không còn khả thi như dự kiến.
Một dashboard đăng ký nhiều callback trong multicast Action, nhưng callback đầu ném exception khiến các subscriber còn lại không nhận thông báo thay đổi.
Một service nối nhiều Func<Order, bool> để lấy ý kiến duyệt đơn, rồi coi giá trị trả về của delegate multicast là kết quả đồng thuận của mọi subscriber.
Một ứng dụng dùng Predicate<Product> để lọc nhưng predicate sửa giá sản phẩm; khi LINQ đánh giá lại, tập kết quả khác lần duyệt trước.
Một thư viện xử lý ảnh nhận Action thay vì Func<Image, Result>, khiến phía gọi cần kết quả phải viết biến trạng thái bên ngoài callback.
Một bộ xử lý nghiệp vụ cần callback mang cả CancellationToken và trạng thái phiên nhưng API chỉ công bố Action<object>, dẫn tới ép kiểu thủ công và thiếu kiểm tra.
Một plugin đăng ký lambda capture biến cấu hình có thể thay đổi, nên callback chạy sau vài phút sử dụng giá trị mới thay vì cấu hình tại thời điểm đăng ký.
Một danh sách nút được tạo trong vòng lặp với closure bắt biến chỉ số khai báo bên ngoài, khiến tất cả callback về sau cùng đọc giá trị chỉ số cuối.
Một màn hình thêm lambda handler mới mỗi lần mở nhưng khi đóng lại dùng lambda khác để unsubscribe, nên listener cũ vẫn còn trong event.
Một dịch vụ singleton phát event cho nhiều màn hình; mỗi lần điều hướng mở màn thì đăng ký thêm handler mà không gỡ khi đóng, khiến thông báo bị nhân đôi.
Một module cố raise event của lớp khác từ bên ngoài publisher, nhưng thiết kế event chỉ cho phép đăng ký và hủy đăng ký ở bên ngoài lớp sở hữu.
Một lớp khai báo EventHandler<OrderChangedEventArgs> nhưng cố phát event bằng EventArgs.Empty; compiler chặn lời gọi do payload không đúng kiểu mà subscriber mong đợi.
Một sự kiện có nhiều handler và một handler ném exception ngay lúc phát, khiến những handler sau trong invocation list không được thực thi.
Một publisher kiểm tra event khác null trước khi gọi trong môi trường đa luồng, nhưng không giữ snapshot delegate nên thao tác gỡ đăng ký đồng thời làm logic khó ổn định.
Một module phát DeviceDisconnected khi vẫn giữ khóa đồng bộ, còn handler gọi ngược vào service và cạnh tranh tài nguyên khiến luồng xử lý treo.
Một callback native chạy trên luồng nền phát event tới giao diện desktop, nhưng handler cập nhật trực tiếp UI mà không chuyển về dispatcher phù hợp.
Một service dùng async void cho handler của event nghiệp vụ và ném lỗi sau await, khiến mã gọi không thể chờ hoặc nhận Task lỗi để báo về hệ thống.
Một event OrderSaved kích hoạt subscriber gọi lại Save trên chính đơn hàng, nên thông báo tái nhập lặp vô hạn khi không kiểm soát reentrancy.
Một nguồn cảm biến cung cấp event theo biến đổi và phương thức đọc trạng thái hiện tại, nhưng ứng dụng mở màn muộn rồi hiểu nhầm không có event nghĩa là thiết bị không kết nối.
Một API đăng ký subscription trả IDisposable nhưng phía gọi không Dispose sau khi màn kết thúc, làm delegate và tài nguyên hệ thống tiếp tục được giữ.
Một publisher lâu sống giữ event handler capture tham chiếu đến màn hình đã đóng, nên bộ gom rác không thể giải phóng đối tượng UI như kỳ vọng.
Một service phát sự kiện cho nhiều handler async trả Task nhưng lớp gọi bỏ qua các Task, khiến thao tác lỗi không được theo dõi hoặc ghi nhận đầy đủ.
Một factory lưu Func<Request, Result> vào singleton, trong khi một số closure giữ dữ liệu phiên người dùng nên thông tin phiên cũ được sử dụng cho lần gọi sau.
Một hàng đợi giữ Action thực hiện sau khi người dùng đăng xuất; closure còn chứa token và dữ liệu nhạy cảm của phiên cũ.
Một API nhận Func<Customer, bool> dùng được với IEnumerable nhưng lại đưa thẳng vào truy vấn IQueryable, khiến provider không dịch được toàn bộ biểu thức sang SQL.
Một trình xây bộ lọc dùng expression tree nhưng gọi phương thức C# tùy ý trong biểu thức, khiến ORM từ chối dịch truy vấn ở lúc thực thi.
Một hệ thống gọi Compile cho cùng expression tree ở từng request dù cấu trúc bộ lọc không đổi, khiến chi phí biên dịch delegate tăng bất thường.
Một extension method NormalizePhone được viết bên trong lớp instance thay vì static class, nên cú pháp phương thức mở rộng không được nhận diện.
Một thư viện khai báo extension cho IEnumerable<T> trong namespace riêng nhưng mã gọi chưa import, khiến IntelliSense không hiển thị phương thức mới.
Một package khai báo extension method Save trùng tên phương thức instance của loại dữ liệu, nhưng nhóm mong extension có thể ghi đè cách xử lý của instance.
Hai thư viện cùng cung cấp extension ToDomain cho một DTO, khiến thêm một using mới làm những lời gọi trước đây trở nên mơ hồ.
Một extension method nhận this string được gọi khi receiver là null; bên trong thân hàm lại truy cập Length mà không kiểm tra null nên phát sinh lỗi.
Một extension method generic áp dụng cho thực thể có ID nhưng không ràng buộc T theo interface, khiến trình biên dịch không cho truy cập ID.
Một pipeline extension theo cú pháp fluent chỉnh sửa trực tiếp collection gốc, nên khi bước validation cuối báo lỗi thì những thay đổi trước vẫn tồn tại.
Một extension lọc IEnumerable<Order> trả kết quả đánh giá trễ; người dùng sửa trạng thái đơn giữa hai lần duyệt nên hai lần thu được kết quả khác nhau.
Một extension trên IQueryable<Customer> gọi AsEnumerable quá sớm, nên bộ lọc quyền truy cập tổ chức thực thi trên bộ nhớ thay vì tại cơ sở dữ liệu.
Một chuỗi extension gọi ToList ở mỗi bước lọc báo cáo, làm truy vấn và bộ nhớ tăng mạnh khi xử lý hàng trăm nghìn bản ghi.
Một extension tên ToUtc giả định mọi DateTime đầu vào đều ở múi giờ local, khiến thời điểm đã là UTC bị chuyển đổi thêm lần nữa.
Một extension method lấy dependency qua IServiceProvider toàn cục, khiến unit test không thể thay thế dịch vụ và hành vi phụ thuộc môi trường.
Một thư viện định nghĩa extension cho object và mong thay mọi cách serialization, nhưng lời gọi lại ưu tiên các overload instance cụ thể hơn.
Một extension trả record sau khi dùng with nhưng sửa list lồng bên trong, làm bản gốc bị thay đổi dù người gọi dự kiến bản sao độc lập.
Một extension method khai báo receiver this ref TrackingState để sửa struct tại chỗ, nhưng caller truyền property trả về struct nên không có biến hợp lệ cho ref receiver.
Một tiện ích phân tích số qua extension ném exception cho từng input không hợp lệ, khiến import tệp với nhiều lỗi định dạng tốn chi phí lớn.
Một thư viện cung cấp WhereActive cho cả IEnumerable và IQueryable, nhưng hai overload có điều kiện khác nhau làm kết quả và hiệu năng phụ thuộc kiểu tĩnh.
Một DTO đơn hàng chuyển sang record để so sánh theo giá trị, trong khi lớp ORM vẫn cần theo dõi định danh entity và trạng thái thay đổi riêng.
Một record có List<LineItem> được sao chép bằng with; thao tác thêm dòng vào danh sách của bản sao cũng thay đổi danh sách trong record gốc.
Một positional record chứa mã khách hàng và số điện thoại; khi hệ thống log object bằng ToString, thông tin nhạy cảm xuất hiện trong log.
Một record chỉ dùng init properties nhưng giữ một List có thể thay đổi, khiến bên ngoài vẫn thêm hoặc xóa phần tử sau khi khởi tạo.
Một record DTO có required member nhưng serializer nhận JSON thiếu trường và tạo object không hợp lệ, trong khi nhóm tin quy tắc compile-time đã đủ bảo vệ dữ liệu.
Một record nhận dữ liệu API và dùng with để sửa thuộc tính, nhưng các object lồng nhau vẫn chia sẻ tham chiếu khiến hai bản ghi không độc lập.
Một đội dùng record chứa List<T> làm khóa Dictionary rồi sửa nội dung list, trong khi nghiệp vụ mong so sánh từng phần tử nhưng equality mặc định của record chỉ xét tham chiếu list.
Một thư viện đổi class thành record và tiếp tục dùng == để kiểm tra cùng instance, nhưng hai object khác tham chiếu có nội dung giống nhau lại so sánh bằng nhau.
Một hệ thống có record base và record kế thừa cho thông báo, khiến so sánh giữa hai biến thể cùng dữ liệu phụ thuộc cả kiểu runtime của record.
Một module đổi record class sang record struct nhằm giảm cấp phát, nhưng một hàm nhận tham số theo giá trị chỉ thay đổi bản sao thay vì dữ liệu của caller.
Một record struct mutable được lấy qua property của một container, khiến mã sửa field không thể ghi trở lại đối tượng gốc như kỳ vọng.
Một API positional record dùng deconstruction trong nhiều package; khi thêm một thành phần mới, các đoạn hủy cấu trúc cũ không còn phù hợp với chữ ký sinh ra.
Một hệ thống tạo record mới bằng with và coi đây là thao tác hợp lệ hoàn toàn, trong khi ràng buộc liên quan giữa đơn giá và số lượng chưa được kiểm tra.
Hai record chứa hai mảng byte có dữ liệu giống hệt nhưng mảng khác tham chiếu, khiến equality mặc định không tương đương với so sánh từng byte.
Một ứng dụng chuyển entity theo dõi bởi ORM thành record cho thuận tiện serialization, nhưng cơ chế tracking trước đây phụ thuộc identity của thực thể.
Một API trả record struct với default value khi không có dữ liệu, mặc dù constructor chuẩn có kiểm tra ID không được rỗng và số tiền phải dương.
Một record có custom hash code dựa trên dữ liệu lồng nhau có thể thay đổi, khiến object không còn tìm thấy trong bộ hash sau khi dữ liệu bị sửa.
Một bộ xử lý trạng thái dùng nhiều if lồng nhau; khi thêm trạng thái Paused, nhánh mặc định cũ vô tình áp quy tắc của trạng thái Cancelled.
Một API nhận object từ plugin rồi dùng switch expression theo runtime type, nhưng đầu vào null bị đưa vào nhánh ngoại lệ thay vì phản hồi nghiệp vụ rõ ràng.
Một bộ phân loại điểm dùng relational pattern với các ngưỡng 0, 50 và 100, nhưng ranh giới các khoảng bị chồng lấp hoặc bỏ sót.
Một hệ thống điều kiện nghiệp vụ dùng and, or và not pattern không đặt ngoặc theo quy tắc mong muốn, khiến một số đơn không đủ quyền vẫn được xử lý.
Một property pattern kiểm tra Order.Customer.Tier nhưng một số đơn từ hệ thống cũ không có Customer, làm nhánh nghiệp vụ không khớp với dữ liệu dự kiến.
Một bộ xử lý thông báo dùng type pattern cho Email, SMS và Push, nhưng lớp thông báo mới được thêm mà switch không có nhánh phù hợp.
Một switch expression dựa trên enum trạng thái có nhánh mặc định im lặng, nên khi thêm enum mới chương trình trả mã mô tả sai mà không báo lỗi.
Một parser dùng list pattern để nhận đúng ba thành phần, nhưng một số đầu vào có thành phần phụ ở cuối cần được xử lý thay vì từ chối toàn bộ.
Một bộ lọc gói tin dùng slice pattern để chấp nhận phần còn lại của mảng mà không xác thực các byte bổ sung, khiến dữ liệu bất thường đi qua.
Một phương thức dùng var pattern rồi coi đó là kiểm tra khác null, nhưng var pattern vẫn có thể khớp với giá trị null.
Một hệ thống tạo nhãn giảm giá bằng recursive property pattern nhưng trường nested là optional, nên bản ghi hợp lệ không được phân loại theo ý muốn.
Một switch dùng when guard để kiểm tra quyền nhưng hàm kiểm tra lại thay đổi trạng thái phiên, khiến việc chọn nhánh có tác dụng phụ ngoài dự kiến.
Một quy tắc tính phí dùng switch với nhánh tổng quát đặt trước nhánh đặc biệt, khiến nhánh đặc biệt không bao giờ đạt tới.
Một đoạn mã dùng or pattern với hai kiểu thông báo nhưng cố dùng một biến chỉ được bind ở một nhánh, khiến trình biên dịch từ chối biểu thức.
Một pipeline dùng recursive pattern quá sâu trên object graph do ORM tải, khiến truy cập property có thể kéo thêm dữ liệu và làm điều tra lỗi khó khăn.
Một switch theo loại thanh toán đặt pattern của base class trước derived class, khiến compiler báo nhánh lớp con không thể truy cập thay vì chọn trường hợp cụ thể.
Một bộ phân loại dùng pattern matching trên chuỗi nhập chưa chuẩn hóa Unicode và hoa thường, khiến dữ liệu cùng ý nghĩa rơi vào các nhánh khác nhau.
Một bộ parser dùng list pattern trên dữ liệu có thể dài hàng nghìn phần tử, trong khi logic chỉ quan tâm phần đầu và chưa rõ giới hạn đầu vào.
Một ứng dụng dùng switch statement kết hợp goto case và state mutable, nên thêm trạng thái mới vô tình tái sử dụng logic case không phù hợp.
Một công cụ giải mã JSON về object rồi switch theo kiểu số runtime, khiến int, long, decimal và chuỗi số được xử lý không nhất quán.
Một dự án có API trả nullable reference nhưng chưa bật nullable context, khiến các call site không nhận cảnh báo khi truy cập kết quả có thể null.
Một module mới bật nullable reference types nhưng thư viện cũ trả string mà thực tế đôi khi null, dẫn đến lỗi bất chấp chữ ký không có dấu hỏi.
Một DTO khai báo string non-nullable nhưng JSON đầu vào thiếu property, khiến serializer tạo object có trường null mà không có validation runtime.
Một repository trả Customer? nếu không tìm thấy nhưng controller truy cập Name ngay, gây NullReferenceException khi bản ghi vừa bị xóa.
Một developer thêm toán tử null-forgiving ! cho tất cả dữ liệu từ API, khiến cảnh báo biến mất trong khi request thiếu trường vẫn gây lỗi ở runtime.
Một API nhận IEnumerable<string> nhưng thực tế collection có thể chứa phần tử null, và lớp gọi chỉ kiểm tra chính collection mà không kiểm tra phần tử.
Một chữ ký nhận IEnumerable<string>? được hiểu là danh sách có thể vắng mặt, nhưng nhóm nhầm nó với IEnumerable<string?> cho phép phần tử null.
Một biểu thức Profile.Address?.City trả string? nhưng được truyền sang phương thức yêu cầu string, khiến luồng xử lý thiếu địa chỉ không rõ ràng.
Một ứng dụng dùng ?? để thay mọi string? bằng chuỗi rỗng, làm mất khác biệt giữa không có số điện thoại và người dùng chủ động xóa số.
Một trường tên được khai báo string non-nullable nhưng có thể là chuỗi toàn khoảng trắng, trong khi nhóm tưởng nullable annotation thay thế validation nội dung.
Một phương thức generic dùng T? không kèm ràng buộc rồi giả định kết quả luôn có dạng Nullable<T>, khiến hợp đồng khác đi đối với reference type.
Một API dùng TryGetValue nhưng bỏ qua giá trị bool trả về, nên giá trị mặc định của TValue bị nhầm với khóa không tồn tại.
Một helper TryGetEmail trả bool và out string? nhưng compiler không biết email non-null khi trả true, gây lặp kiểm tra null tại mọi call site.
Một hàm IsValid(object?) đã kiểm tra khác null khi trả true nhưng không công bố hậu điều kiện qua annotation, khiến phân tích luồng null-state không được hỗ trợ.
Một lớp khởi tạo nhiều field trong Initialize nhưng compiler vẫn cảnh báo chưa có giá trị, vì hợp đồng phương thức không mô tả các field đã được gán.
Một API nhận string? và sau Validate bảo đảm không null, nhưng các caller vẫn phải kiểm tra lại do chữ ký không biểu đạt điều kiện đầu ra.
Một property non-nullable cần setter chấp nhận null từ model binding để chuyển thành giá trị mặc định, khiến hợp đồng đầu vào và trạng thái lưu không nhất quán.
Một service trả dữ liệu null khi nguồn ngoại tuyến nhưng giữ chữ ký Customer không nullable, làm nhiều caller giả định không có trạng thái thiếu dữ liệu.
Một lớp dùng required property để buộc khởi tạo model nhưng reflection và serializer cũ vẫn tạo object thiếu trường trong một số đường chạy.
Một trường DateTime? thể hiện ngày hoàn thành chưa có, nhưng tầng API thay null bằng DateTime.MinValue làm báo cáo diễn giải thành ngày rất xa trong quá khứ.
Một thư viện gọi API bên thứ ba không có nullable annotations nên kết quả được xem như non-null dù dịch vụ có thể gửi payload thiếu trường.
Một gói công khai đổi kiểu trả về string thành string?, khiến các ứng dụng tiêu thụ có cảnh báo mới và cần đánh giá đường thiếu dữ liệu trước khi nâng phiên bản.
Một dự án bật nullable warnings as errors trong CI nhưng code generated chưa có annotation, khiến nhóm dự định tắt toàn bộ phân tích null để build được.
Một publisher khai báo event nullable rồi gọi bằng null-conditional; nhóm nhầm việc không có subscriber với trường hợp handler đã tồn tại nhưng ném lỗi.
Một validation service dùng attribute để ánh xạ tên cột CSV nhưng không xử lý chính sách kế thừa, khiến trường của lớp con nhận sai tên cột.
Một custom attribute chỉ được phép gắn lên method nhưng lại được dùng trên class và property, khiến hợp đồng AttributeUsage chưa mô tả rõ phạm vi.
Một bộ đăng ký filter muốn gắn nhiều attribute cùng loại lên action nhưng AllowMultiple đang là false, khiến dự án lỗi biên dịch khi thêm rule.
Một thư viện đưa object cấu hình runtime phức tạp vào tham số constructor attribute, nhưng loại giá trị này không thuộc các kiểu hằng metadata cho phép.
Một serializer đọc custom attribute ánh xạ tên JSON từ property, nhưng khi đổi tên property hai trường cùng ánh xạ một tên và lỗi chỉ xuất hiện khi chạy.
Một endpoint bảo vệ bằng AuthorizeAttribute trong pipeline web, nhưng một đường gọi nội bộ trực tiếp bỏ qua pipeline mà nhóm không kiểm tra quyền lại.
Một service dùng reflection đọc DataAnnotations cho từng request dù kiểu model không đổi, gây chi phí lặp lớn có thể quan sát khi profiling.
Một module tra attribute của method override và giả định mọi API reflection đều kế thừa metadata giống nhau, nên một số handler không nhận cấu hình.
Một form dùng RequiredAttribute cho value type không nullable và tin rằng như vậy đã đủ chặn mọi giá trị số không hợp lệ theo nghiệp vụ.
Một ứng dụng đặt RangeAttribute tĩnh cho giới hạn điểm, nhưng giới hạn thực tế phụ thuộc loại khách hàng và thay đổi theo phiên đăng nhập.
Một package đánh dấu API cũ bằng ObsoleteAttribute nhưng không ghi thông điệp hướng dẫn thay thế, khiến người dùng thư viện không rõ kế hoạch migration.
Một bản release dùng ConditionalAttribute loại bỏ lời gọi log có đối số chứa side effect, làm hành vi nghiệp vụ khác giữa cấu hình debug và release.
Một logger nhận CallerMemberName nhưng lời gọi thông qua wrapper khiến bản ghi chỉ mang tên wrapper thay vì phương thức nghiệp vụ thực sự.
Một enum dùng FlagsAttribute nhưng một số giá trị thành viên không là bit độc lập, dẫn đến kết quả kết hợp cờ và HasFlag không như mong đợi.
Một thư viện đánh dấu dữ liệu bí mật bằng custom attribute để ẩn khỏi log, nhưng pipeline xuất JSON mới không đọc metadata nên vẫn ghi dữ liệu nhạy cảm.
Một hệ plugin dùng reflection quét attribute để phát hiện handler, nhưng khi bật trimming hoặc NativeAOT một số type bị loại bỏ khỏi artifact.
Một service tạo handler được gắn attribute bằng Activator, trong khi NativeAOT và trimming làm constructor không còn sẵn để reflection gọi ở runtime.
Một loader đọc attribute từ generic type definition rồi bỏ qua type argument cụ thể, khiến đăng ký plugin chấp nhận cả kiểu dữ liệu không được hỗ trợ.
Một source generator dùng custom attribute để tạo code khi biên dịch, nhưng một bài thử thêm metadata bằng reflection sau khi load rồi kỳ vọng mã sinh tự thay đổi.
Một hệ thống gắn attribute cấu hình route ở controller và method nhưng không định nghĩa thứ tự ưu tiên, khiến hai endpoint cùng nhận một đường dẫn.
Một API gắn attribute đánh dấu phiên bản dữ liệu nhưng handler vẫn nhận payload phiên bản cũ sai cấu trúc, làm metadata lệch quy tắc kiểm tra runtime.
Một bộ test dựa trên custom attribute để phát hiện test method ở lớp dẫn xuất, nhưng các overload reflection và quy tắc Inherited khác nhau làm mất bài test.
Một ứng dụng có assembly-level attribute cho version nhưng quy trình đóng gói lấy version từ nguồn khác, khiến thông tin crash không khớp artifact đã phát hành.
Một serializer dựa vào thứ tự reflection liệt kê property có attribute mà không xác định thứ tự tường minh, nên định dạng đầu ra đổi giữa các bản build.
Một module áp quyền từ attribute ở class và method nhưng chưa xác định method-level override, khiến endpoint nhạy cảm nhận chính sách yếu hơn mong đợi.
Một validator dùng attribute trên record DTO và generic wrapper nhưng không đi sâu vào property lồng nhau, khiến dữ liệu không hợp lệ bị bỏ sót.
Một thư viện phối hợp NotNullWhen và custom annotation nhưng client hiểu nhầm các annotation compile-time là bảo đảm validation tại runtime.
Một dịch vụ quét toàn bộ assembly khi startup chỉ để đọc vài attribute, khiến thời gian khởi động tăng sau khi ứng dụng tách thành nhiều module.
