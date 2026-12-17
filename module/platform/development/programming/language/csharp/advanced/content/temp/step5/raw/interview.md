Bạn thiết kế một lớp generic lưu trữ dữ liệu như thế nào để tránh sao chép mã cho nhiều kiểu mà vẫn giữ kiểm tra kiểu ở thời điểm biên dịch?
Một API đang nhận object rồi ép kiểu trong từng nhánh xử lý, bạn phân tích lợi ích và giới hạn khi chuyển API đó sang generic ra sao?
Bạn phân biệt type parameter của lớp generic và type parameter của phương thức generic qua một ví dụ về bộ chuyển đổi dữ liệu như thế nào?
Một hàm generic được gọi mà không ghi rõ kiểu đối số, bạn giải thích quy tắc type inference và khi nào cần chỉ định kiểu tường minh ra sao?
Hai overload generic và non-generic cùng nhận được lời gọi, bạn phân tích cách trình biên dịch chọn overload và cách tránh API gây bất ngờ như thế nào?
Một phương thức generic khai báo nhiều tham số kiểu liên quan với nhau, bạn lựa chọn cách biểu đạt quan hệ đầu vào và đầu ra trong chữ ký ra sao?
Bạn giải thích sự khác biệt giữa List<object> và List<string> khi caller muốn truyền một danh sách chuỗi vào API nhận danh sách đối tượng như thế nào?
Một API generic dùng kiểu tham chiếu làm đầu vào, bạn quyết định ràng buộc class có cần thiết hay không dựa trên hành vi nào?
Bạn phân biệt các ràng buộc class, struct và notnull khi xây dựng API yêu cầu điều kiện khác nhau cho type parameter như thế nào?
Một bộ đệm generic chỉ lưu các struct không chứa tham chiếu quản lý, bạn đánh giá điều kiện dùng unmanaged constraint và giới hạn của nó ra sao?
Một lớp generic cần gọi constructor không tham số của T, bạn dùng ràng buộc new() và giải thích những kiểu T nào không được chấp nhận như thế nào?
Một lớp generic muốn gọi phương thức chung của mọi loại đối tượng nghiệp vụ, bạn thiết kế interface constraint để trình biên dịch xác nhận khả năng đó ra sao?
Một phương thức generic cần chấp nhận các lớp dẫn xuất từ BaseEntity, bạn chọn ràng buộc lớp cơ sở và kết hợp interface như thế nào?
Bạn giải thích thứ tự và khả năng kết hợp nhiều generic constraints trong một where clause sao cho khai báo hợp lệ ra sao?
Một thuật toán generic cần so sánh hai khóa để sắp xếp, bạn lựa chọn IComparable hoặc IComparer được truyền từ caller theo tiêu chí nào?
Khi generic method kiểm tra hai đối tượng cùng kiểu có bằng nhau, bạn dùng EqualityComparer<T>.Default và phân tích hợp đồng equality của T như thế nào?
Một kiểu domain cung cấp IEquatable<T> nhưng không đồng bộ với GetHashCode, bạn giải thích hệ quả khi dùng làm khóa trong Dictionary như thế nào?
Bạn thiết kế generic repository chỉ đọc và generic repository cho phép ghi với interface riêng để ngăn thao tác không hợp lệ ra sao?
Một API trả về IEnumerable<T> nhưng dữ liệu thực tế cần truy cập ngẫu nhiên, bạn phân biệt hợp đồng IEnumerable, IReadOnlyList và IList như thế nào?
Bạn phân tích việc truyền generic collection theo kiểu interface phù hợp làm giảm coupling với implementation cụ thể như thế nào?
Một generic helper cần biết kiểu T khi chạy để chọn serializer, bạn xác định khi nào dùng typeof(T) và khi nào cần truyền Type từ caller ra sao?
Bạn giải thích vì sao generic type vẫn có tham số kiểu khả dụng qua reflection trong .NET và cách kiểm tra type definition của một constructed generic type như thế nào?
Một plugin cần tạo instance của closed generic type từ metadata runtime, bạn đánh giá các bước kiểm tra ràng buộc kiểu và lỗi có thể xảy ra ra sao?
Một generic class chứa static field dùng làm cache, bạn giải thích phạm vi riêng theo từng closed generic type và nguy cơ giữ dữ liệu quá lâu như thế nào?
Bạn phân biệt default(T) với một giá trị được khởi tạo có ý nghĩa nghiệp vụ khi T có thể là kiểu tham chiếu hoặc giá trị như thế nào?
Một API generic chọn kiểu T chỉ để gọi ToString mà không cần ràng buộc, bạn đánh giá liệu generic có thật sự đem lại lợi ích thiết kế ra sao?
Bạn phân tích boxing và unboxing khi truyền struct qua object so với khi giữ type parameter trong generic collection như thế nào?
Một extension generic chuyển dữ liệu từ TSource sang TResult, bạn thiết kế tham số delegate sao cho caller được kiểm tra kiểu đầu vào và đầu ra ra sao?
Bạn xác định khi nào generic helper nên cung cấp overload nhận comparer tùy chỉnh thay vì áp đặt so sánh mặc định như thế nào?
Một lớp generic có nhiều tham số kiểu khiến lỗi biên dịch khó đọc, bạn tách interface hoặc mô hình kiểu để làm rõ trách nhiệm từng tham số ra sao?
Bạn mô tả covariance và contravariance trên generic interfaces bằng trường hợp chỉ sản xuất hoặc chỉ tiêu thụ giá trị như thế nào?
Một API dự kiến cho phép dùng IEnumerable<Derived> ở nơi cần IEnumerable<Base>, bạn giải thích điều kiện variance khiến phép gán đó hợp lệ ra sao?
Bạn phân tích vì sao IList<Derived> không thể được dùng tùy ý như IList<Base> dù Derived kế thừa Base như thế nào?
Bạn lựa chọn từ khóa out cho type parameter trong interface chỉ trả dữ liệu và xác định các vị trí sử dụng kiểu bị hạn chế ra sao?
Một interface chỉ nhận đối số kiểu T để xử lý, bạn lựa chọn từ khóa in và nêu ảnh hưởng đến khả năng chuyển kiểu của caller như thế nào?
Bạn giải thích vì sao variance của generic interface không biến đổi tùy ý giữa các kiểu giá trị dù có quan hệ boxing như thế nào?
Một thư viện dùng mảng đối tượng để nhận mảng chuỗi, bạn phân tích rủi ro runtime của array covariance so với invariant generic collection như thế nào?
Bạn áp dụng covariance của Func và contravariance của Action khi ghép các hàm xử lý Base và Derived như thế nào?
Một delegate generic vừa nhận vừa trả cùng kiểu T, bạn xác định khi nào type parameter phải invariant để bảo đảm an toàn kiểu ra sao?
Bạn thiết kế API dùng IReadOnlyCollection<T> cho người chỉ đọc dữ liệu và đánh giá ảnh hưởng đến việc thay thế kiểu dẫn xuất như thế nào?
Một phương thức generic có constraint interface nhưng caller truyền một kiểu dữ liệu dùng explicit interface implementation, bạn giải thích cách gọi hành vi qua ràng buộc ra sao?
Bạn phân biệt overload resolution và generic type inference khi lambda chưa có kiểu đích rõ ràng trong lời gọi một hàm như thế nào?
Một API có nhiều generic overload chỉ khác mức rộng của constraint, bạn phân tích giới hạn của việc dùng constraint để phân biệt chữ ký hàm như thế nào?
Bạn xác định khi nào nên đưa một generic type parameter lên lớp thay vì để ở từng phương thức để phản ánh quan hệ trạng thái chung như thế nào?
Một hệ thống muốn giới hạn T vào các enum hợp lệ, bạn đánh giá khả năng dùng Enum constraint và cách kiểm tra giá trị không được định nghĩa ra sao?
Bạn giải thích cách dùng delegate để truyền một hành vi như tham số, thay cho việc truyền nhiều cờ boolean điều khiển nhánh logic như thế nào?
Một API nhận Func<T, bool> để lọc dữ liệu, bạn xác định trách nhiệm giữa hàm gọi và delegate được truyền vào như thế nào?
Bạn so sánh Action, Func và delegate tự định nghĩa khi hợp đồng xử lý cần tên miền nghiệp vụ và tài liệu dễ hiểu như thế nào?
Một phương thức instance được gán cho delegate, bạn giải thích delegate giữ tham chiếu đến đối tượng đích và tác động đến lifetime như thế nào?
Bạn phân tích khác biệt giữa method group conversion và lambda expression khi xây dựng callback cho một API nhận delegate như thế nào?
Một lambda capture biến local sẽ chạy sau khi hàm tạo lambda kết thúc, bạn giải thích vì sao closure còn truy cập được biến và rủi ro giữ dữ liệu ra sao?
Một vòng lặp tạo nhiều callback dùng chung biến thay đổi, bạn phân tích giá trị biến bị capture và cách lưu snapshot riêng cho từng callback như thế nào?
Bạn lựa chọn lambda static khi callback không cần capture dữ liệu bên ngoài và phân tích tác dụng đối với allocation và hợp đồng code như thế nào?
Một callback được truyền vào API chạy bất đồng bộ và dùng object đã dispose, bạn xác định cơ chế ownership hoặc hủy đăng ký để tránh dangling reference managed ra sao?
Bạn phân biệt delegate invocation list với một phương thức gọi đơn và phân tích thứ tự thực thi khi một multicast delegate có nhiều handler như thế nào?
Một multicast delegate có nhiều handler trả giá trị, bạn giải thích vì sao chỉ dùng kết quả trả về trực tiếp có thể bỏ mất kết quả trung gian như thế nào?
Bạn phân tích điều gì xảy ra nếu một handler ném exception trong chuỗi invocation của multicast delegate và cách cô lập từng handler ra sao?
Một ứng dụng cần thêm và xóa cùng một handler, bạn xác định ý nghĩa của identity delegate và điều gì khác đi khi tạo lambda mới mỗi lần như thế nào?
Bạn mô tả cách Delegate.Combine và Delegate.Remove thay đổi invocation list mà không sửa instance delegate bất biến ban đầu như thế nào?
Bạn lựa chọn callback delegate đơn giản so với event công khai khi cần cho bên ngoài đăng ký lắng nghe nhưng không được chủ động phát tín hiệu như thế nào?
Một lớp công khai field kiểu delegate cho nhiều consumer, bạn phân tích rủi ro consumer ghi đè danh sách đăng ký và cách event giảm rủi ro đó ra sao?
Bạn thiết kế event theo mẫu EventHandler<TEventArgs> khi một đối tượng báo thay đổi trạng thái cho nhiều subscriber như thế nào?
Một event gửi dữ liệu trạng thái có thể bị caller sửa sau khi phát, bạn xác định cách tạo payload bất biến hoặc snapshot an toàn ra sao?
Một đối tượng publisher sống suốt ứng dụng nhưng subscriber chỉ sống một màn hình, bạn giải thích nguồn memory leak do đăng ký event mà không hủy như thế nào?
Bạn tổ chức vòng đời đăng ký và hủy event handler trong một component có phương thức Start, Stop và Dispose như thế nào?
Một API muốn trả IDisposable khi đăng ký subscription, bạn thiết kế token hủy đăng ký để caller dễ quản lý tài nguyên như thế nào?
Một publisher phát event từ thread nền trong ứng dụng UI, bạn phân tích trách nhiệm chuyển callback về synchronization context phù hợp như thế nào?
Bạn xác định cách lấy snapshot event handler trước khi invoke để giảm race với unsubscribe và những giới hạn còn lại của kỹ thuật này như thế nào?
Một handler đăng ký hoặc hủy handler khác ngay trong lúc event đang được phát, bạn giải thích invocation list hiện tại bị ảnh hưởng ra sao?
Bạn so sánh custom event accessors add/remove với event được trình biên dịch lưu backing delegate khi cần điều khiển subscription như thế nào?
Một API cung cấp event nhưng không cho phép người tiêu dùng biết thứ tự handler, bạn thiết kế hợp đồng không phụ thuộc vào thứ tự callback ra sao?
Một event handler cần thực hiện I/O bất đồng bộ, bạn phân tích nguy cơ của async void và cách thiết kế thông báo có thể chờ kết quả như thế nào?
Bạn xác định cách báo lỗi khi một subscriber của event thất bại mà không làm các subscriber khác bị bỏ qua ngoài ý muốn như thế nào?
Một hệ thống có nhiều sự kiện tần suất cao, bạn đánh giá chi phí phân phối event đồng bộ và cơ chế giới hạn hoặc gom thông báo như thế nào?
Bạn phân biệt event trong nội bộ một process với hàng đợi thông điệp bền vững khi nghiệp vụ yêu cầu không mất thông báo sau restart ra sao?
Bạn thiết kế cách ngăn subscribe trùng handler làm tác vụ thực thi hai lần khi một màn hình được kích hoạt nhiều lần như thế nào?
Một lớp kế thừa cần phát event định nghĩa ở lớp cơ sở, bạn tổ chức protected method để giữ quyền phát trong phạm vi sở hữu như thế nào?
Bạn xác định khi nào sự kiện cần mô tả trạng thái đã thay đổi thay vì một lệnh yêu cầu đối tượng khác thực hiện thao tác như thế nào?
Một producer cần hủy tác vụ đang chờ kết quả delegate từ consumer, bạn phân tích cách truyền CancellationToken qua hợp đồng callback như thế nào?
Bạn lựa chọn tên event, cấu trúc EventArgs và quy tắc thời điểm phát để API giữ ý nghĩa ổn định khi có thêm subscriber ra sao?
Bạn mô tả cú pháp và điều kiện khai báo extension method trong static class và cách tham số this xác định kiểu mở rộng như thế nào?
Một lớp đã có instance method cùng tên với extension method, bạn giải thích thứ tự phân giải lời gọi và hệ quả với phiên bản thư viện mới ra sao?
Một extension method được khai báo nhưng không xuất hiện tại vị trí gọi, bạn kiểm tra namespace import và phạm vi truy cập như thế nào?
Bạn phân biệt extension method với override hoặc virtual dispatch khi đối tượng chạy thực tế là lớp dẫn xuất như thế nào?
Một extension method được gọi trên biến có giá trị null, bạn phân tích việc nó là static method và trách nhiệm kiểm tra null bên trong như thế nào?
Bạn thiết kế extension method cho IEnumerable<T> có tính tổng quát mà không ép caller sang List<T> để sử dụng như thế nào?
Một extension method duyệt IEnumerable<T> nhiều lần để tính toán, bạn đánh giá nguy cơ deferred execution và nguồn dữ liệu một lần như thế nào?
Một thư viện cung cấp hai extension methods trùng tên và chữ ký từ hai namespace, bạn chẩn đoán sự mơ hồ và điều chỉnh cách gọi ra sao?
Bạn xác định khi nào chuyển một helper từ extension method sang instance method hoặc service tường minh để tránh che giấu dependency như thế nào?
Một extension method có side effect lưu dữ liệu nhưng tên giống thao tác đọc thuần, bạn điều chỉnh naming và tài liệu hợp đồng như thế nào?
Bạn phân tích cách generic constraints trên extension method giúp giới hạn những kiểu có thể gọi chức năng mở rộng ra sao?
Một extension method nhận receiver qua interface, bạn đánh giá những overload nào được chọn dựa vào kiểu tĩnh tại điểm gọi như thế nào?
Một API muốn mở rộng chức năng cho kiểu thuộc thư viện ngoài mà không được sửa mã nguồn của kiểu đó, bạn xác định lợi ích và hạn chế của extension method ra sao?
Bạn tổ chức các extension methods theo nhóm namespace nhỏ để tránh làm nhiễu IntelliSense và gây đụng độ tên trong dự án lớn như thế nào?
Một extension method trả IEnumerable<T> bằng yield return, bạn giải thích thời điểm chạy thực sự và hệ quả khi caller thay đổi collection trước khi enumerate như thế nào?
Bạn so sánh materialization bằng ToList với chuỗi thao tác LINQ deferred khi caller cần snapshot dữ liệu ổn định như thế nào?
Một extension method xây dựng pipeline xử lý có nhiều bước bất đồng bộ, bạn xác định ranh giới lỗi, hủy và tài nguyên được giữ qua await ra sao?
Bạn phân tích khả năng gọi extension method như một static method tường minh để xử lý trường hợp name resolution không như mong đợi như thế nào?
Một extension method không làm thay đổi được giá trị biến struct như caller kỳ vọng, bạn phân tích copy semantics và lựa chọn chữ ký phù hợp ra sao?
Bạn xác định những trường hợp nên trả về object mới thay vì chỉnh sửa receiver trong extension method để giữ tính dự đoán của API như thế nào?
Bạn so sánh record class, record struct và class thông thường theo tham chiếu/giá trị và hành vi equality sinh tự động như thế nào?
Một record dùng làm DTO với nhiều trường, bạn đánh giá lợi ích của positional record và những hạn chế khi mô hình phát triển thêm thuộc tính ra sao?
Bạn giải thích cách compiler sinh Equals và GetHashCode cho record và vì sao hai instance khác tham chiếu vẫn có thể bằng nhau ra sao?
Một record có member là List<string>, bạn phân tích giới hạn của value equality sinh tự động khi collection bên trong có cùng nội dung nhưng khác tham chiếu như thế nào?
Bạn sử dụng with expression để tạo bản sao record đã sửa một thuộc tính và xác định phần dữ liệu nào chỉ được sao chép nông như thế nào?
Một record chứa đối tượng lồng nhau có thể thay đổi, bạn thiết kế chiến lược copy sâu hoặc bất biến để không làm biến đổi trạng thái bản gốc ra sao?
Bạn so sánh init-only property và setter thông thường khi cần cho phép cấu hình object lúc khởi tạo nhưng hạn chế sửa sau đó như thế nào?
Một API dùng required members, bạn đánh giá trách nhiệm khởi tạo của caller và giới hạn khi dữ liệu đến từ deserializer như thế nào?
Bạn phân biệt record class bất biến theo quy ước với record có các property mutable và các rủi ro về equality/hash code khi mutation ra sao?
Một record được dùng làm key trong Dictionary rồi một thuộc tính liên quan hash code bị thay đổi, bạn giải thích lỗi truy tìm có thể xảy ra như thế nào?
Bạn phân biệt equality của record struct với boxing và các overload Equals trong tình huống lưu dữ liệu dạng giá trị như thế nào?
Một thư viện muốn biểu diễn dữ liệu nhỏ không cần allocation trên heap, bạn cân nhắc readonly record struct thay cho record class theo tiêu chí nào?
Bạn giải thích vai trò của deconstruct và positional parameters trong record khi caller muốn lấy nhiều thành phần như thế nào?
Một record kế thừa từ record khác, bạn đánh giá tương quan giữa kiểu runtime và equality khi hai đối tượng có cùng giá trị trường nhưng khác kiểu như thế nào?
Bạn so sánh sealed record với record có thể kế thừa khi cần kiểm soát các biến thể dữ liệu nghiệp vụ như thế nào?
Một ứng dụng cần trả kết quả có nhiều trạng thái phân biệt thành công và thất bại, bạn đánh giá record biểu diễn dữ liệu so với exception làm luồng điều khiển như thế nào?
Bạn lựa chọn record cho message bất biến giữa các tầng và class cho entity có identity ổn định dựa trên tiêu chí nghiệp vụ ra sao?
Một record có tham số positional được gắn attribute cho serialization, bạn giải thích cách chọn attribute target phù hợp như thế nào?
Bạn phân tích ảnh hưởng của việc thêm một property vào record đối với equality và tính tương thích của hợp đồng dữ liệu như thế nào?
Một record được sử dụng trong hệ thống cache, bạn tổ chức version và điều kiện so sánh để bản thay đổi hợp đồng không gây lỗi khó chẩn đoán ra sao?
Bạn phân biệt type pattern và declaration pattern trong biểu thức is để kiểm tra kiểu runtime và nhận biến cùng lúc như thế nào?
Một API nhận object từ bên ngoài, bạn dùng pattern matching để phân nhánh theo kiểu thực tế mà tránh ép kiểu thủ công như thế nào?
Bạn so sánh switch statement và switch expression khi chuyển một bộ trạng thái thành giá trị đầu ra duy nhất như thế nào?
Một switch expression trên enum được mở rộng thêm giá trị mới, bạn thiết kế xử lý case chưa biết và cảnh báo về tính đầy đủ như thế nào?
Bạn sử dụng property pattern để xác nhận trạng thái của đối tượng lồng nhau mà không tạo chuỗi điều kiện null thủ công như thế nào?
Một đối tượng có thể null và có thuộc tính con cũng có thể null, bạn xây dựng pattern an toàn không gây NullReferenceException như thế nào?
Bạn mô tả positional pattern và cách Deconstruct cung cấp các thành phần để pattern matching hoạt động ra sao?
Một record positional có nhiều thành phần, bạn xác định khi nào property pattern dễ đọc hơn positional pattern để tránh phụ thuộc vị trí như thế nào?
Bạn kết hợp relational patterns với and, or và not để diễn đạt miền giá trị số mà không lặp biểu thức như thế nào?
Một điều kiện dùng cả and và or patterns, bạn giải thích thứ tự kết hợp và khi nào nên thêm ngoặc để giữ ý nghĩa rõ ràng ra sao?
Bạn sử dụng list patterns để kiểm tra các phần tử đầu và cuối của dãy trong trường hợp dữ liệu có chiều dài thay đổi như thế nào?
Một list pattern có slice pattern nhưng caller cần giữ đoạn dữ liệu ở giữa, bạn đánh giá kiểu input và hành vi thu nhận phần còn lại như thế nào?
Bạn phân biệt constant pattern với relational pattern khi so sánh mã lỗi, giá trị enum và giới hạn số như thế nào?
Một switch có nhiều nhánh gần giống nhau, bạn tổ chức when guard để tránh nhân đôi điều kiện mà vẫn giữ case đặc biệt dễ hiểu như thế nào?
Một pattern variable được khai báo trong nhánh điều kiện, bạn xác định phạm vi và trạng thái definite assignment khi sử dụng ở các nhánh khác như thế nào?
Bạn phân tích vì sao thứ tự các case trong switch expression có thể làm nhánh cụ thể không bao giờ được chọn nếu nhánh rộng đặt trước như thế nào?
Một nghiệp vụ có nhiều trạng thái chồng lấn trong pattern matching, bạn viết test ở các ranh giới để phát hiện unreachable hoặc nhầm precedence ra sao?
Bạn chọn pattern matching thay cho chuỗi if/cast khi đầu vào có nhiều biến thể kiểu dữ liệu như thế nào?
Một property pattern truy cập getter có side effect, bạn xác định rủi ro khi thay điều kiện thủ công bằng pattern và cách thiết kế getter ổn định ra sao?
Một giá trị kiểu generic T cần được phân loại theo runtime type, bạn đánh giá khả năng và giới hạn của pattern matching so với generic constraints như thế nào?
Bạn phân biệt nullable reference type annotations với việc bảo đảm runtime không bao giờ có null trong một API C# như thế nào?
Một dự án bật nullable reference types ở một số file nhưng thư viện cũ chưa bật, bạn mô tả vùng mã oblivious và chiến lược chuyển đổi từng bước như thế nào?
Bạn thiết kế constructor cho lớp chứa non-nullable fields sao cho compiler nhận biết tất cả trường đã được khởi tạo hợp lệ như thế nào?
Một property non-nullable chỉ được gán qua dependency injection sau khi constructor chạy, bạn đánh giá các cách biểu đạt hợp đồng mà không lạm dụng null-forgiving ra sao?
Bạn giải thích vai trò của nullable flow analysis khi một tham số có thể null được kiểm tra rồi sử dụng trong nhánh an toàn như thế nào?
Một giá trị đã được kiểm tra không null nhưng thay đổi qua callback hoặc luồng khác, bạn đánh giá giới hạn của chứng minh bằng flow analysis tại compile time như thế nào?
Bạn sử dụng toán tử null-coalescing khi cần giá trị dự phòng và phân biệt với việc thay đổi hợp đồng non-nullable của dữ liệu đầu vào như thế nào?
Một API dùng null-forgiving operator để xóa cảnh báo compiler, bạn phân tích những giả định cần được chứng minh bằng runtime validation hoặc invariant như thế nào?
Một phương thức tìm kiếm trả về null khi không tìm thấy, bạn thiết kế nullable return annotation để caller buộc xem xét nhánh thiếu dữ liệu ra sao?
Một hàm TryParse nhận out parameter chỉ hợp lệ khi trả true, bạn sử dụng thuộc tính NotNullWhen để mô tả quan hệ kết quả với null-state như thế nào?
Một hàm xác thực chuỗi trả boolean nhưng cần giúp compiler suy ra non-null cho tham số được truyền, bạn lựa chọn annotation hợp đồng phù hợp như thế nào?
Bạn phân biệt AllowNull và DisallowNull khi getter và setter của một property có yêu cầu null khác nhau như thế nào?
Một phương thức khởi tạo các member có thể null nằm ngoài constructor, bạn sử dụng MemberNotNull để giúp compiler hiểu hậu điều kiện như thế nào?
Một phương thức có thể trả null dù generic type parameter được khai báo rộng, bạn đánh giá MaybeNull annotation và tác động lên caller như thế nào?
Bạn thiết kế API generic với notnull constraint khi T được dùng làm khóa dictionary và phân tích cảnh báo mà caller có thể gặp như thế nào?
Một dự án chuyển từ nullable warnings thành lỗi build, bạn phân loại những cảnh báo do hợp đồng thực sự sai với cảnh báo từ thư viện chưa được annotate như thế nào?
Bạn so sánh nullable reference type với Nullable<T> của value type ở cả biểu diễn runtime và kiểm tra của trình biên dịch như thế nào?
Một API chấp nhận dữ liệu JSON hoặc database có thể chứa null trái với khai báo non-nullable, bạn tổ chức kiểm tra ở ranh giới dữ liệu như thế nào?
Một async method trả tham chiếu không null theo chữ ký nhưng có nhánh lỗi trả null, bạn xây dựng test và hợp đồng để ngăn lỗi bị che bởi warning suppression ra sao?
Bạn sử dụng ArgumentNullException.ThrowIfNull trong public API và giải thích sự khác biệt giữa runtime guard với nullable annotation như thế nào?
Một thư viện có callback có thể gọi với tham số null nhưng delegate annotation nói non-nullable, bạn thiết kế lại kiểu callback để phản ánh dữ liệu thực như thế nào?
Bạn đánh giá khi nào nên dùng Optional hoặc một result type tường minh thay cho null như một tín hiệu không có dữ liệu như thế nào?
Một interface non-nullable được triển khai bởi lớp có annotation nullable khác, bạn phân tích các cảnh báo override và cách giữ substitutability ra sao?
Một phương thức có thể gán giá trị null vào tham số ref trong một nhánh thất bại, bạn mô tả postcondition bằng nullable attributes ra sao?
Bạn phân tích mục tiêu của attribute trong C# là cung cấp metadata hay làm thay đổi hành vi thực thi và cách xác định thành phần thực sự đọc metadata như thế nào?
Một nhóm muốn tạo attribute đánh dấu các handler cần kiểm tra quyền, bạn thiết kế AttributeUsage và điểm thực thi bước kiểm tra quyền ra sao?
Bạn phân biệt các target class, method, property, field, parameter và return khi áp dụng attribute vào hợp đồng API như thế nào?
Một attribute được phép gắn nhiều lần lên cùng phần tử, bạn sử dụng AllowMultiple và xác định cách xử lý thứ tự metadata trong ứng dụng như thế nào?
Một attribute được gắn vào base class, bạn giải thích tùy chọn Inherited và cách reflection đọc thông tin này trên lớp dẫn xuất như thế nào?
Bạn thiết kế constructor và named properties cho custom attribute sao cho các giá trị đối số phù hợp giới hạn compile-time của attribute arguments như thế nào?
Một developer muốn truyền đối tượng service runtime vào constructor của attribute, bạn phân tích giới hạn kiểu dữ liệu và thời điểm tạo metadata như thế nào?
Bạn dùng reflection để đọc custom attributes của method và xây dựng cache metadata nhằm tránh lặp chi phí cho mỗi request như thế nào?
Một ứng dụng publish với trimming hoặc Native AOT sử dụng reflection để tìm plugin bằng attribute, bạn phân tích nguy cơ metadata hoặc member bị loại bỏ như thế nào?
Bạn sử dụng ObsoleteAttribute để khuyến cáo caller chuyển API cũ sang API mới và xác định khi nào nên nâng warning thành error ra sao?
Một phương thức dùng ConditionalAttribute để quyết định có emit lời gọi hay không, bạn phân tích tác động khác biệt với một if kiểm tra điều kiện lúc chạy như thế nào?
Bạn giải thích vì sao FlagsAttribute giúp diễn đạt enum cờ nhưng không tự chứng minh mọi tổ hợp bit là hợp lệ như thế nào?
Một enum có giá trị bit flag không phải lũy thừa của hai, bạn xây dựng kiểm tra và test để tránh các cờ bị chồng lên nhau ra sao?
Bạn dùng CallerMemberName và các caller info attributes để ghi log nguồn lời gọi mà không yêu cầu caller tự truyền tên method như thế nào?
Một API xử lý dữ liệu có attribute đánh dấu bắt buộc nhưng không tích hợp validation framework, bạn giải thích vì sao dữ liệu vẫn có thể đi qua nếu không có runtime validator ra sao?
Bạn thiết kế attribute mô tả trường dùng cho serializer và xác định phần nào phải được thư viện serializer hỗ trợ thì metadata mới có hiệu lực như thế nào?
Một bộ phân tích source code dùng attributes để đánh dấu class cần sinh mã, bạn phân biệt cách tiếp cận source generator với reflection lúc runtime như thế nào?
Bạn lựa chọn attribute, interface hay generic constraint để mô tả một capability mà trình biên dịch cần kiểm tra và giải thích lý do như thế nào?
Một custom attribute lưu tên quyền truy cập bằng string, bạn đánh giá cách tránh lỗi chính tả và giữ hợp đồng ổn định khi đổi tên quyền như thế nào?
Bạn xây dựng unit test xác nhận attribute được đặt đúng target và công cụ đọc metadata thực sự áp dụng rule vào thời điểm mong muốn như thế nào?
Bạn phân tích sự khác biệt giữa attributes có tính tài liệu, attributes được compiler phân tích và attributes chỉ hoạt động khi framework chủ động phản ánh chúng như thế nào?
Một API public kết hợp generic constraints, nullable annotations và custom attributes, bạn lập thứ tự review để phân biệt quy tắc compile-time với validation lúc chạy như thế nào?
Một thư viện cung cấp event cho record chứa dữ liệu cập nhật, bạn thiết kế payload bất biến và vòng đời subscription để tránh cả race condition lẫn memory leak như thế nào?
Một extension method generic xử lý dữ liệu nullable và phát event khi hoàn thành, bạn xác định hợp đồng exception, cancellation và null-state của kết quả ra sao?
Một hệ thống sử dụng pattern matching trên records từ nhiều phiên bản client, bạn thiết kế case mặc định và kế hoạch tương thích khi xuất hiện subtype mới như thế nào?
Một public delegate được dùng đồng thời cho xử lý đồng bộ và bất đồng bộ, bạn thiết kế API tách trách nhiệm và cách phản hồi lỗi của handler như thế nào?
Một model record chứa property nhạy cảm được log tự động qua ToString, bạn đánh giá cách giảm nguy cơ lộ thông tin mà vẫn giữ lợi ích chẩn đoán ra sao?
Một generic cache lưu object mutable được chia sẻ cho nhiều caller, bạn phân tích vai trò của equality, ownership và thread safety trong hợp đồng như thế nào?
Một API dùng attributes để kiểm tra input nhưng nullable warnings bị tắt trong project, bạn tổ chức hàng rào runtime validation và test dữ liệu xấu như thế nào?
Một nhóm thêm extension method cho kiểu từ thư viện ngoài rồi bản cập nhật thư viện xuất hiện instance method cùng tên, bạn đánh giá rủi ro thay đổi binding khi biên dịch lại như thế nào?
Một hệ thống chọn handler dựa trên pattern matching và generic metadata, bạn thiết kế tiêu chí xử lý khi có hai handler cùng phù hợp để tránh quy tắc ngầm như thế nào?
Khi review một API C# nâng cao, bạn xác minh type constraints, variance, event ownership, value equality, null-state và attribute behavior theo checklist nào để tránh phá hợp đồng caller?
