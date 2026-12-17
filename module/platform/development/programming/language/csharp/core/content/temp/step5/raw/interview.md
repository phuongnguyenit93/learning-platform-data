Trong một ứng dụng quản lý kho, hai biến kiểu int được gán bằng nhau rồi một biến thay đổi; bạn sẽ giải thích kết quả của biến còn lại dựa trên cơ chế lưu trữ kiểu giá trị như thế nào?
Hai biến cùng trỏ tới một đối tượng Customer rồi một biến sửa thuộc tính Name; bạn sẽ phân tích sự thay đổi quan sát được từ biến kia và lý do của hành vi đó như thế nào?
Một phương thức nhận struct có trường Quantity rồi thay đổi trường trên bản sao tham số; bạn sẽ giải thích vì sao đối tượng ở nơi gọi không đổi và những cách thiết kế khác ra sao?
Một danh sách lưu các đối tượng lớp Product được sao chép bằng cách tạo list mới từ list cũ; bạn sẽ đánh giá phần nào được sao chép và tác động khi sửa thuộc tính từng sản phẩm như thế nào?
Bạn sẽ phân biệt biến kiểu nullable int? với biến int thông thường khi dữ liệu tuổi chưa được nhập, và mô tả cách kiểm tra trước khi thực hiện phép tính như thế nào?
Một API trả tên người dùng có thể null nhưng code dùng toán tử ! để tắt cảnh báo, sau đó phát sinh NullReferenceException; bạn sẽ giải thích giới hạn của toán tử đó như thế nào?
Trong màn thống kê, biến số lượng có giá trị mặc định 0 còn dữ liệu thực sự chưa được tải; bạn sẽ thiết kế kiểu và trạng thái để phân biệt hai tình huống này như thế nào?
Khi một phép cộng số nguyên gần giá trị tối đa bị tràn trong bản build có cấu hình kiểm tra số học khác nhau, bạn sẽ giải thích checked và unchecked ảnh hưởng kết quả ra sao?
Một hệ thống tính điểm dùng phép chia giữa hai số int nhưng mong nhận phần thập phân; bạn sẽ phân tích kiểu của toán hạng và cách ép kiểu để có kết quả đúng như thế nào?
Một phép chuyển đổi số tiền nhập từ chuỗi thất bại khi gặp ký tự không hợp lệ; bạn sẽ cân nhắc TryParse và Parse theo yêu cầu kiểm soát lỗi của màn nhập liệu như thế nào?
Một ứng dụng hiển thị giá thành số có dấu phân cách theo khu vực, nhưng các máy chạy locale khác nhau cho chuỗi khác nhau; bạn sẽ xử lý định dạng và CultureInfo như thế nào?
Bạn sẽ phân biệt const với readonly khi khai báo giá trị không được thay đổi sau khi khởi tạo, nhất là trường hợp giá trị chỉ biết tại thời điểm tạo object như thế nào?
Một đoạn xử lý địa chỉ dùng chuỗi bất biến nhưng liên tục nối ký tự trong vòng lặp hàng nghìn lần; bạn sẽ giải thích chi phí cấp phát và tiêu chí dùng StringBuilder như thế nào?
Khi hai chuỗi có cùng nội dung được tạo từ hai nguồn khác nhau, bạn sẽ phân biệt so sánh giá trị chuỗi với so sánh tham chiếu và chọn chính sách so sánh nào như thế nào?
Một biến object chứa giá trị int nhưng được ép sang long bằng cast trực tiếp và gây lỗi; bạn sẽ giải thích boxing, unboxing và bước chuyển đổi số cần thực hiện như thế nào?
Ứng dụng xử lý một biến object có thể chứa số, chuỗi hoặc null; bạn sẽ dùng pattern matching để phân nhánh an toàn mà không dựa vào ép kiểu mù như thế nào?
Một điều kiện kiểm tra user khác null rồi kiểm tra IsActive nhưng dùng toán tử không phù hợp và vẫn truy cập user khi null; bạn sẽ phân tích short-circuit của && và & như thế nào?
Trong biểu thức kiểm tra quyền có cả && và ||, code cho kết quả khác với ý định nghiệp vụ; bạn sẽ giải thích độ ưu tiên toán tử và cách đặt ngoặc để tránh nhập nhằng như thế nào?
Một màn hiển thị giá ưu đãi dùng toán tử ?? nhưng không phân biệt giá trị 0 hợp lệ với không có giá; bạn sẽ giải thích quy tắc chọn nhánh và thiết kế kiểu dữ liệu ra sao?
Bạn sẽ phân biệt toán tử ?. với truy cập trực tiếp khi một chuỗi thuộc tính lồng nhau có thể null, và xử lý kết quả nullable cuối cùng như thế nào?
Một vòng for duyệt danh sách rồi xóa phần tử tại vị trí hiện tại khiến một số phần tử bị bỏ qua; bạn sẽ phân tích sự thay đổi chỉ số và cách duyệt phù hợp như thế nào?
Một vòng foreach duyệt List và thêm phần tử vào chính danh sách trong lúc chạy gây exception; bạn sẽ giải thích cơ chế phát hiện thay đổi collection và cách tổ chức xử lý như thế nào?
Một chương trình dùng switch expression để ánh xạ trạng thái đơn hàng sang nhãn hiển thị nhưng server bổ sung trạng thái mới; bạn sẽ thiết kế nhánh mặc định và cách phát hiện trường hợp chưa xử lý ra sao?
Một thao tác tìm kiếm kết thúc sớm khi tìm được sản phẩm đầu tiên, nhưng nhóm sử dụng continue thay vì break; bạn sẽ giải thích sự khác nhau trong luồng điều khiển và hậu quả như thế nào?
Một biểu mẫu có nhiều điều kiện xác thực lồng if sâu khó đọc; bạn sẽ cân nhắc guard clause, phương thức nhỏ và cách giữ thứ tự thông báo lỗi ra sao?
Khi phương thức tính chiết khấu chứa biểu thức điều kiện nhiều tầng, bạn sẽ xác định lúc nào nên dùng toán tử ?: và lúc nào cần chuyển sang if hoặc switch để dễ bảo trì như thế nào?
Một phương thức trả về giá trị bool từ thao tác cập nhật nhưng caller không kiểm tra, khiến lỗi nghiệp vụ bị bỏ qua; bạn sẽ thiết kế hợp đồng giá trị trả về và tên phương thức ra sao?
Bạn sẽ giải thích khác biệt giữa phạm vi biến khai báo trong block if, trong vòng lặp và trường của lớp, cũng như tác động của việc đặt tên trùng khi đọc code như thế nào?
Một phương thức nhận danh sách sản phẩm rồi gán biến tham số sang danh sách mới, nhưng caller vẫn thấy danh sách cũ; bạn sẽ phân biệt truyền tham chiếu object theo giá trị với truyền biến bằng ref như thế nào?
Một phương thức cần đổi chỗ hai số nguyên trong caller; bạn sẽ giải thích lúc nào tham số ref là cần thiết và các ràng buộc với biến truyền vào như thế nào?
Một hàm phân tích chuỗi phải trả trạng thái thành công và số đã chuyển đổi qua tham số; bạn sẽ cân nhắc out so với tuple hay kiểu kết quả riêng theo tiêu chí nào?
Một phương thức xử lý struct lớn chỉ cần đọc dữ liệu; bạn sẽ phân tích lợi ích và ràng buộc của tham số in so với truyền giá trị thông thường như thế nào?
Hai overload cùng tên nhận lần lượt int và double, nhưng caller truyền một literal số nguyên; bạn sẽ giải thích quá trình chọn overload và nguy cơ chuyển kiểu ngầm như thế nào?
Một API có phương thức ghi log với tham số tùy chọn, rồi nhóm thêm overload mới có giá trị mặc định tương tự; bạn sẽ đánh giá khả năng lời gọi cũ trở nên nhập nhằng ra sao?
Một phương thức có nhiều tham số kiểu bool làm nơi gọi khó hiểu; bạn sẽ dùng named arguments, enum hoặc object cấu hình để cải thiện hợp đồng sử dụng như thế nào?
Hàm gửi thông báo nhận số lượng người nhận thay đổi theo từng lần gọi; bạn sẽ giải thích cơ chế params, các trường hợp truyền mảng và chi phí cấp phát có thể xảy ra như thế nào?
Một hàm đệ quy duyệt cây danh mục hoạt động trên dữ liệu nhỏ nhưng tràn stack khi gặp cây rất sâu; bạn sẽ phân tích điều kiện dừng và phương án duyệt khác ra sao?
Một lập trình viên khai báo local function bên trong hàm tính tổng và cần dùng biến cục bộ của hàm ngoài; bạn sẽ mô tả phạm vi biến và chi phí hoặc rủi ro capture như thế nào?
Hai delegate được đăng ký vào một callback sự kiện nhưng một handler ném exception; bạn sẽ phân tích thứ tự gọi và điều gì xảy ra với các handler phía sau như thế nào?
Một đối tượng phát event khi trạng thái thay đổi nhưng subscriber không hủy đăng ký sau khi màn hình đóng; bạn sẽ phân tích tham chiếu giữ trong bộ nhớ và cách xử lý ra sao?
Khi một lambda trong vòng for được đưa vào danh sách callback và chạy sau khi vòng lặp kết thúc, bạn sẽ giải thích hiện tượng capture biến và cách bảo đảm mỗi callback giữ đúng chỉ số như thế nào?
Một service nhận Func<Product, bool> để lọc sản phẩm và muốn tái sử dụng các điều kiện; bạn sẽ mô tả cách delegate tách hành vi khỏi dữ liệu và những giới hạn của thiết kế này ra sao?
Một lớp có cả phương thức static và instance cùng phục vụ xử lý đơn hàng; bạn sẽ xác định hành vi nào phụ thuộc trạng thái object và hành vi nào nên độc lập với instance như thế nào?
Một phương thức generic muốn hoán đổi hai phần tử mà không biết trước kiểu dữ liệu; bạn sẽ giải thích cách tham số kiểu và ràng buộc ảnh hưởng tới thiết kế phương thức đó như thế nào?
Một hàm generic chỉ hợp lệ với kiểu triển khai giao diện IComparable<T>; bạn sẽ thiết kế type constraint để bảo đảm khả năng so sánh ngay lúc biên dịch như thế nào?
Một phương thức xử lý chuỗi nhận string? nhưng bên trong có nhánh kiểm tra null; bạn sẽ tổ chức nullable annotations và điều kiện bảo đảm giá trị trước khi truy cập ra sao?
Một hàm nhận IEnumerable<int> rồi duyệt hai lần, nhưng caller truyền iterator chỉ nên được tiêu thụ một lượt; bạn sẽ đánh giá hợp đồng đầu vào và cách tránh duyệt lại như thế nào?
Một phương thức có nhiều đường return và cần bảo đảm ghi log ở cuối thao tác; bạn sẽ phân biệt finally với việc đặt mã sau return và tổ chức luồng thoát ra sao?
Một nhóm dùng tuple để trả ba giá trị từ hàm tìm kiếm; khi yêu cầu mở rộng thêm trường, bạn sẽ đánh giá sự rõ ràng của tên phần tử và thời điểm chuyển sang kiểu kết quả riêng như thế nào?
Trong một API công khai có các overload cùng tên nhận các kiểu nullable khác nhau, lời gọi truyền null literal gây nhập nhằng; bạn sẽ phân tích cách trình biên dịch chọn hàm và sửa API ra sao?
Một phương thức extension cho kiểu string hoạt động như cú pháp instance method, khiến thành viên mới được thêm vào lớp thật che mất extension; bạn sẽ giải thích cách phân giải lời gọi như thế nào?
Khi mã điều khiển sử dụng biểu thức lambda nhiều tầng để lọc và biến đổi dữ liệu, bạn sẽ cân nhắc tách thành phương thức có tên nhằm hỗ trợ debug và kiểm thử ra sao?
Một hàm xử lý batch trả IEnumerable kết quả bằng yield return, nhưng lỗi chỉ phát sinh khi caller bắt đầu duyệt; bạn sẽ giải thích thời điểm thực thi và phạm vi xử lý ngoại lệ như thế nào?
Một caller cần truyền phương thức bất đồng bộ cho callback nhận Action, nhưng lỗi từ async void không được quan sát như Task; bạn sẽ phân biệt chữ ký callback phù hợp và cách quản lý lỗi ra sao?
Một phương thức được gọi từ nhiều nơi với thứ tự tham số dễ nhầm vì cùng kiểu string; bạn sẽ thiết kế kiểu tham số, tên phương thức và kiểm thử để giảm lỗi truyền đảo vị trí như thế nào?
Một hàm đếm số phần tử trong collection trả về int nhưng người dùng kỳ vọng biến đầu ra được cập nhật bằng cách gán trong hàm; bạn sẽ giải thích cách trả giá trị và khi nào cần ref hoặc out như thế nào?
Một lớp Account có trường Balance public và bất kỳ nơi nào cũng gán số âm được; bạn sẽ thiết kế lại property và hành vi rút tiền để bảo vệ invariant của tài khoản như thế nào?
Một lớp Customer có property Email với setter private nhưng yêu cầu bắt buộc cung cấp email khi tạo; bạn sẽ cân nhắc constructor, init accessor và phương thức cập nhật có kiểm tra ra sao?
Trong một lớp Product, getter của property TotalPrice vừa tính tổng vừa ghi cơ sở dữ liệu; bạn sẽ phân tích tác dụng phụ của property và đề xuất ranh giới trách nhiệm như thế nào?
Bạn sẽ phân biệt auto-implemented property với trường public khi thiết kế một thư viện C# cần thay đổi cách kiểm tra giá trị mà vẫn giữ giao diện sử dụng như thế nào?
Một lớp Order nhận nhiều tham số bắt buộc khi tạo, nhưng các đối tượng đôi khi xuất hiện ở trạng thái chưa đủ dữ liệu; bạn sẽ dùng constructor và validation để bảo đảm tính hợp lệ ra sao?
Trong chuỗi kế thừa các constructor, constructor lớp con cần bảo đảm lớp cha được khởi tạo với mã định danh hợp lệ; bạn sẽ mô tả thứ tự gọi base và this như thế nào?
Một lớp có static field giữ bộ đếm số object và nhiều nơi tạo instance; bạn sẽ phân biệt dữ liệu chung của lớp với dữ liệu riêng của từng đối tượng và các vấn đề đồng thời ra sao?
Một lớp tiện ích chỉ chứa hàm xử lý chuỗi và không cần khởi tạo instance; bạn sẽ đánh giá thời điểm dùng static class thay vì lớp thường được tạo bằng new như thế nào?
Một nhóm dùng readonly field để giữ List<Product> và cho rằng danh sách không thể thay đổi nội dung; bạn sẽ phân biệt bất biến của tham chiếu với bất biến của đối tượng ra sao?
Một struct chứa các trường có thể sửa được rồi được trả về từ một property; code sửa trường trên giá trị nhận về không làm thay đổi đối tượng gốc, bạn sẽ phân tích cơ chế sao chép như thế nào?
Một hệ thống truyền các tọa độ nhỏ và bất biến giữa nhiều phương thức; bạn sẽ cân nhắc readonly struct so với class dựa trên chi phí sao chép và semantics như thế nào?
Khi một lớp đại diện cấu hình được khởi tạo với property init, nhóm muốn thay giá trị sau khi object đã tạo; bạn sẽ giải thích giới hạn của init accessor và lựa chọn khác ra sao?
Một DTO dùng required property nhưng client tạo object bằng deserialization từ dữ liệu cũ thiếu trường; bạn sẽ phân biệt kiểm tra lúc biên dịch với xác thực dữ liệu runtime như thế nào?
Một model nghiệp vụ có property trả về collection đang chứa bên trong, caller thêm phần tử bypass kiểm tra nghiệp vụ; bạn sẽ thiết kế bề mặt chỉ đọc và phương thức thay đổi danh sách ra sao?
Trong mô hình thư viện, nhóm đặt tất cả thành viên public cho nhanh, sau đó không thể thay đổi cấu trúc mà không phá client; bạn sẽ chọn mức truy cập private, internal và public như thế nào?
Một lớp có nhiều file partial được sinh bởi công cụ và viết tay, nhưng property cùng tên xuất hiện ở cả hai phần gây lỗi; bạn sẽ giải thích cách trình biên dịch kết hợp partial class như thế nào?
Một object có property được tính từ các trường khác, nhưng nhóm lưu riêng giá trị đã tính và quên cập nhật khi các trường đổi; bạn sẽ cân nhắc computed property với cache như thế nào?
Một lớp Money cần so sánh hai giá trị có cùng tiền tệ và số lượng, nhưng == mặc định trên hai instance class khác tham chiếu trả false; bạn sẽ thiết kế value equality như thế nào?
Ứng dụng dùng record cho dữ liệu cấu hình và cú pháp with để tạo biến thể, nhưng property chứa List có thể sửa được; bạn sẽ giải thích sao chép nông và rủi ro chia sẻ dữ liệu ra sao?
Một object với constructor nhiều tham số ngày càng khó sử dụng sau khi thêm tùy chọn, bạn sẽ cân nhắc object initializer hoặc builder mà không làm mất tính hợp lệ lúc tạo như thế nào?
Một lớp chứa tài nguyên không quản lý và có finalizer nhưng không giải phóng đúng thời điểm; bạn sẽ phân biệt vòng đời object do GC quản lý với vòng đời tài nguyên bên ngoài như thế nào?
Một property của lớp Order cho phép gán trực tiếp trạng thái từ Paid về Draft dù nghiệp vụ cấm; bạn sẽ chuyển quy tắc thay đổi trạng thái vào method hay accessor có validation như thế nào?
Hai lớp khác nhau cùng cần giữ địa chỉ giao hàng nhưng nhóm copy-paste nhiều trường và logic kiểm tra; bạn sẽ phân tích thời điểm tách đối tượng Address làm thành phần như thế nào?
Một API trả về IEnumerable từ property nhưng bên dưới mỗi lần getter lại thực hiện truy vấn tốn kém; bạn sẽ làm rõ chi phí cho caller và hợp đồng truy cập dữ liệu ra sao?
Một indexer được dùng để truy cập trạng thái sản phẩm theo mã, nhưng mã không tồn tại gây exception ngoài dự kiến; bạn sẽ thiết kế hành vi truy cập và API thử lấy giá trị như thế nào?
Trong một model, kiểu enum trạng thái được lưu từ dữ liệu ngoài có thể chứa giá trị số không được định nghĩa; bạn sẽ xác thực và giữ invariant khi khởi tạo object như thế nào?
Một team thay field bằng property mà giữ cùng tên public nhưng đổi từ trả về giá trị sang trả về object mutable; bạn sẽ đánh giá ảnh hưởng tới tính đóng gói và hợp đồng API như thế nào?
Một lớp có constructor gọi phương thức virtual được override ở lớp con, nhưng các trường lớp con chưa được khởi tạo khi phương thức chạy; bạn sẽ giải thích nguy cơ và cải tiến thiết kế ra sao?
Một lớp Animal khai báo phương thức Speak không virtual và lớp Dog khai báo phương thức cùng tên; khi gọi qua biến Animal kết quả không như mong muốn, bạn sẽ phân biệt che khuất và đa hình như thế nào?
Một hệ thống tính phí vận chuyển có các lớp con override phương thức CalculateFee; bạn sẽ giải thích vai trò của virtual, override và lời gọi qua tham chiếu lớp cơ sở như thế nào?
Một lớp con sử dụng new để định nghĩa lại tên phương thức của lớp cha, nhưng code gọi qua interface hoặc lớp cơ sở ra hành vi khác; bạn sẽ giải thích quy tắc binding trong tình huống này như thế nào?
Trong một thư viện có lớp gốc không nên cho lớp con ghi đè thuật toán kiểm tra bảo mật, bạn sẽ cân nhắc sealed class hoặc sealed override để bảo vệ hành vi nào như thế nào?
Bạn sẽ phân biệt abstract class và interface khi thiết kế hợp đồng cho các phương thức thanh toán vừa có khả năng dùng chung logic vừa có nhiều cách triển khai như thế nào?
Một lớp PaymentProcessor kế thừa lớp cơ sở nhưng không triển khai đủ abstract members, khiến trình biên dịch từ chối tạo instance; bạn sẽ giải thích yêu cầu của lớp dẫn xuất như thế nào?
Một hệ thống xuất báo cáo có các định dạng PDF và CSV, nhưng logic chọn định dạng nằm trong nhiều câu if kiểm tra kiểu cụ thể; bạn sẽ dùng đa hình để tổ chức lại trách nhiệm ra sao?
Một class triển khai hai interface cùng có phương thức Execute nhưng mỗi hợp đồng yêu cầu hành vi khác nhau; bạn sẽ thiết kế explicit interface implementation để tránh nhập nhằng như thế nào?
Một interface IRepository ngày càng chứa cả đọc, ghi, xuất file và gửi email, làm các lớp triển khai phải có phương thức trống; bạn sẽ phân tích việc chia nhỏ hợp đồng theo trách nhiệm như thế nào?
Một thư viện công khai interface INotifier và muốn thêm phương thức mới mà không phá mọi class đang triển khai; bạn sẽ cân nhắc tương thích API và các lựa chọn mở rộng hợp đồng ra sao?
Một class Worker triển khai IDisposable nhưng được truyền dưới dạng interface IWorker không có Dispose; bạn sẽ tổ chức quyền sở hữu và trách nhiệm giải phóng object ra sao?
Lớp Rectangle cung cấp setter chiều rộng và chiều cao, rồi Square kế thừa nhưng thay đổi quy tắc setter khiến code dùng Rectangle bị sai; bạn sẽ đánh giá nguyên tắc thay thế Liskov như thế nào?
Một API trả danh sách object nhưng caller giả định tất cả đều là Derived và ép kiểu trực tiếp, dẫn tới InvalidCastException; bạn sẽ dùng is, as hoặc pattern matching an toàn như thế nào?
Một nhóm dùng base constructor để khởi tạo thuộc tính chung của các loại tài khoản, nhưng constructor lớp con bỏ sót invariant riêng; bạn sẽ tổ chức trách nhiệm kiểm tra ở từng cấp như thế nào?
Một lớp cơ sở có phương thức ảo gọi từ constructor và lớp dẫn xuất override dùng trường chưa khởi tạo; bạn sẽ giải thích thứ tự khởi tạo và lý do tránh gọi virtual method trong constructor ra sao?
Bạn sẽ phân biệt composition với inheritance khi một lớp Report cần tính năng xuất file, ghi log và kiểm soát quyền nhưng không thực sự là một dạng con của các lớp đó như thế nào?
Một mô hình có các lớp Manager, Employee và Contractor nhưng nhiều hành vi dùng chung bị dồn vào Employee; bạn sẽ xác định các quan hệ is-a và has-a để tránh cây kế thừa sai ra sao?
Một nhóm tạo interface IShape với phương thức Area và nhiều lớp triển khai; bạn sẽ thiết kế code tính tổng diện tích không cần biết trước kiểu cụ thể của từng shape như thế nào?
Một class generic Repository<T> muốn giới hạn T là loại có tham số khởi tạo cụ thể, nhưng ràng buộc new() chỉ hỗ trợ constructor không tham số; bạn sẽ phân tích giới hạn và cách thiết kế API như thế nào?
Một dịch vụ tạo notification cho nhiều kênh bằng switch theo loại, mỗi lần thêm kênh đều phải sửa service cũ; bạn sẽ dùng interface và factory để giảm mức phụ thuộc như thế nào?
Khi một lớp con ghi đè Equals nhưng không đồng bộ GetHashCode, đối tượng hoạt động sai trong HashSet; bạn sẽ thiết kế hợp đồng bằng nhau giữa các đối tượng kế thừa như thế nào?
Một method trong lớp cơ sở có protected set để lớp con sửa trạng thái, nhưng các lớp dẫn xuất tùy ý đưa object vào trạng thái không hợp lệ; bạn sẽ cải tiến encapsulation trong hierarchy ra sao?
Một lớp con muốn thay đổi quy tắc xử lý nhưng vẫn gọi một phần logic của phương thức base; bạn sẽ tổ chức override và base.Method sao cho không chạy kiểm tra hai lần như thế nào?
Bạn sẽ xác định khi nào nên đánh dấu phương thức là virtual trong API công khai thay vì mặc định cho phép ghi đè mọi hành vi, xét rủi ro tương thích của lớp kế thừa như thế nào?
Một ứng dụng truyền các handler qua interface nhưng hai handler khác nhau có tuổi thọ và trạng thái riêng, bạn sẽ phân biệt interface contract với nơi khởi tạo và quản lý instance như thế nào?
Một interface kế thừa hai interface khác có member trùng tên nhưng yêu cầu kiểu trả về khác nhau, bạn sẽ phân tích khả năng triển khai và cách thiết kế lại các hợp đồng như thế nào?
Một class dùng một lớp cha rất lớn để chia sẻ ba phương thức tiện ích, nhưng các class con phải mang theo những trạng thái không liên quan; bạn sẽ cân nhắc tách service hoặc helper thay thế như thế nào?
Một class dẫn xuất cần xử lý dữ liệu khác với lớp cơ sở nhưng không được làm sai tiền điều kiện và hậu điều kiện đã công bố; bạn sẽ kiểm tra tính đúng đắn của override từ góc nhìn caller như thế nào?
Một phương thức đọc cấu hình có thể ném IOException hoặc FormatException, nhưng code bắt Exception chung rồi hiển thị thông báo mơ hồ; bạn sẽ thiết kế các nhánh catch theo khả năng phục hồi như thế nào?
Trong một phương thức xử lý đơn hàng, nhóm dùng throw ex sau khi ghi log và thấy stack trace bắt đầu từ vị trí bắt lỗi; bạn sẽ giải thích khác biệt với throw và hậu quả cho việc debug như thế nào?
Một khối try tạo tài nguyên rồi return sớm khi tìm thấy dữ liệu, bạn sẽ giải thích khi nào finally được thực thi và cách bảo đảm việc dọn tài nguyên trong các nhánh ra sao?
Một chương trình xử lý tệp quên đóng StreamReader khi có ngoại lệ giữa lúc đọc; bạn sẽ áp dụng using hoặc using declaration để bảo đảm giải phóng tài nguyên như thế nào?
Một object triển khai IDisposable được đăng ký trong nhiều nơi nhưng đôi khi bị Dispose hai lần; bạn sẽ thiết kế tính idempotent và quy tắc sở hữu vòng đời tài nguyên ra sao?
Một phương thức thực hiện thao tác bất đồng bộ với tài nguyên triển khai IAsyncDisposable; bạn sẽ phân biệt using và await using trong quá trình giải phóng như thế nào?
Một codebase bắt mọi exception rồi trả null như không có dữ liệu, khiến caller không biết lỗi mạng hay không tìm thấy bản ghi; bạn sẽ thiết kế hợp đồng lỗi và giá trị trả về ra sao?
Khi cùng một hàm kiểm tra đầu vào và đọc file, nhóm bắt mọi ngoại lệ rồi thử lại nhiều lần kể cả dữ liệu sai định dạng; bạn sẽ phân biệt lỗi có thể retry với lỗi cần sửa đầu vào như thế nào?
Một API nhận tham số limit âm nhưng chỉ phát sinh IndexOutOfRangeException sâu trong thuật toán; bạn sẽ chọn cách kiểm tra điều kiện đầu vào và loại exception thích hợp ra sao?
Bạn sẽ xác định lúc nào nên tự tạo exception type nghiệp vụ thay vì dùng InvalidOperationException hoặc ArgumentException, đặc biệt khi caller cần phân nhánh xử lý như thế nào?
Một lệnh rút tiền thất bại vì không đủ số dư; bạn sẽ cân nhắc sử dụng exception hay kết quả nghiệp vụ có kiểu rõ ràng dựa trên tính dự kiến của tình huống như thế nào?
Một lập trình viên bắt NullReferenceException để bỏ qua lỗi thay vì xác định nguồn null, khiến dữ liệu sai âm thầm đi tiếp; bạn sẽ thiết kế nullable validation và thông điệp lỗi ra sao?
Một khối finally ném exception mới trong lúc khối try đang ném một exception khác, khiến lỗi gốc bị che; bạn sẽ tổ chức logic cleanup và ghi nhận lỗi để giữ thông tin chẩn đoán như thế nào?
Bạn sẽ giải thích thứ tự các catch khi có lớp exception dẫn xuất và lớp cơ sở, và vì sao đặt catch quá tổng quát trước có thể làm một nhánh không bao giờ chạy như thế nào?
Một ứng dụng chỉ muốn xử lý IOException có mã lỗi cụ thể rồi để các lỗi khác đi lên caller; bạn sẽ dùng exception filter với when và xác định phạm vi xử lý như thế nào?
Một task thực hiện việc lưu dữ liệu bị hủy, nhưng code coi OperationCanceledException là lỗi hệ thống và gửi cảnh báo nghiêm trọng; bạn sẽ phân biệt hủy có chủ đích với lỗi thất bại ra sao?
Một phương thức async trả Task và ném lỗi sau một await, nhưng caller không await nên chương trình tiếp tục như đã thành công; bạn sẽ giải thích vòng đời exception của Task như thế nào?
Một event handler async void ném exception ngoài callback giao diện và không có nơi await; bạn sẽ xác định điểm xử lý lỗi và trách nhiệm bắt ngoại lệ trong handler như thế nào?
Một lỗi do chuỗi nhập không phải số gây FormatException, nhưng màn nhập liệu chỉ cần thông báo để nhập lại; bạn sẽ thiết kế xác thực theo mô hình TryParse trước khi gọi nghiệp vụ ra sao?
Một ứng dụng mở tệp do người dùng chọn rồi nhận UnauthorizedAccessException, nhưng UI hiện thông báo không tìm thấy tệp; bạn sẽ phân biệt loại lỗi và đề xuất phản hồi phù hợp như thế nào?
Nhóm dùng Debug.Assert để bảo vệ dữ liệu đầu vào từ API ngoài trong bản Release, nhưng dữ liệu sai vẫn đi vào thuật toán; bạn sẽ phân biệt assertion với kiểm tra hợp lệ ở runtime như thế nào?
Một bài kiểm thử khởi tạo Order với giá trị không hợp lệ và mong constructor từ chối; bạn sẽ xác định các test cho invariant, thông báo lỗi và trạng thái object chưa hoàn chỉnh ra sao?
Một bộ test cho các implementation của IDiscountCalculator cho kết quả đúng ở hai lớp nhưng lớp thứ ba vi phạm cùng hợp đồng; bạn sẽ xây dựng bộ kiểm thử dùng chung cho các triển khai như thế nào?
Một bài kiểm thử đa hình gọi phương thức qua biến kiểu lớp dẫn xuất nên chưa phát hiện lớp con che khuất method bằng new; bạn sẽ thiết kế test gọi qua interface hoặc lớp cơ sở ra sao?
Một thư viện thay đổi từ class sang struct cho đối tượng trạng thái và sau đó test phát hiện thay đổi trên bản sao không được lưu; bạn sẽ kiểm tra hành vi copy và tham chiếu trong API như thế nào?
Một phương thức generic nhận collection và thực hiện Select có side effect nhưng caller chỉ tạo IEnumerable mà không duyệt; bạn sẽ phân tích thực thi trì hoãn và thời điểm side effect xảy ra như thế nào?
Một hàm xử lý chuỗi chứa dữ liệu người dùng cần báo vị trí ký tự sai thay vì ném lỗi tổng quát; bạn sẽ thiết kế giá trị trả về có trạng thái, thông tin lỗi và khả năng kiểm thử ra sao?
Một đội muốn giảm các khối try-catch lặp trong từng phương thức nhưng lại che mọi lỗi ở lớp tiện ích chung; bạn sẽ xác định ranh giới xử lý, ghi log và lan truyền exception như thế nào?
