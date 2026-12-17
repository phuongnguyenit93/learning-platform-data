Một local variable kiểu int được khai báo mà chưa gán giá trị; có thể đọc ngay không?
A. Không, phải được gán trước khi đọc.
B. Có, compiler tự gán số 0 cho local.
C. Có, vì int luôn tự nhận giá trị -1.
D. Có, nếu phương thức được khai báo static.
Đáp án đúng: A

Một biến bool? có thể nhận tập giá trị nào trong C#?
A. Chỉ true hoặc false hợp lệ.
B. Chỉ true hoặc null hợp lệ.
C. true, false hoặc null hợp lệ.
D. Chỉ false hoặc null hợp lệ.
Đáp án đúng: C

Cần lưu giá tiền thập phân với yêu cầu tránh sai số nhị phân thường gặp; chọn kiểu nào?
A. Dùng float cho giá trị tiền tệ.
B. Dùng decimal cho giá trị tiền tệ.
C. Dùng double cho giá trị tiền tệ.
D. Dùng byte cho giá trị tiền tệ.
Đáp án đúng: B

Một literal số 1.5m trong C# được gán kiểu gì?
A. Được coi là double nhờ hậu tố m.
B. Được coi là float nhờ hậu tố m.
C. Được coi là long nhờ hậu tố m.
D. Được coi là decimal nhờ hậu tố m.
Đáp án đúng: D

Một enum không khai báo underlying type sẽ mặc định dùng kiểu nguyên nào?
A. Kiểu byte làm kiểu cơ sở mặc định.
B. Kiểu long làm kiểu cơ sở mặc định.
C. Kiểu int làm kiểu cơ sở mặc định.
D. Kiểu short làm kiểu cơ sở mặc định.
Đáp án đúng: C

Một struct có trường int và được gán sang biến struct khác; dữ liệu thường được xử lý thế nào?
A. Hai biến luôn trỏ cùng một instance trên heap.
B. Struct tự đổi thành class trong lần gán đó.
C. Struct bắt buộc phải có copy constructor.
D. Giá trị các field được sao chép sang biến mới.
Đáp án đúng: D

Một string sau khi gọi Replace mà không gán kết quả; chuỗi ban đầu thay đổi ra sao?
A. Được chỉnh sửa ký tự trong chính instance.
B. Bị chuyển thành mảng char có thể sửa.
C. Không đổi vì string là immutable.
D. Bị giải phóng và trở thành null ngay.
Đáp án đúng: C

Trong C#, var x = 3; kiểu biến x được quyết định khi nào?
A. Được quyết định lại ở mỗi phép gán.
B. Được suy luận khi phương thức kết thúc.
C. Được suy luận tại thời điểm biên dịch.
D. Được quyết định khi tạo AppDomain.
Đáp án đúng: C

Một biến dynamic được dùng để gọi method không tồn tại trên đối tượng; lỗi thường xuất hiện ở đâu?
A. Ở compile time trước khi chạy mã.
B. Ở bước preprocessor trước compiler.
C. Ở bước garbage collection khi thu hồi.
D. Ở runtime khi binder xử lý lời gọi.
Đáp án đúng: D

Gán object chứa int vào biến object gây thao tác gì với int?
A. Unboxing giá trị int khỏi một object.
B. Chuyển int thành một con trỏ native.
C. Boxing giá trị int vào một object.
D. Gán object thành enum có tên int.
Đáp án đúng: C

Muốn lấy int từ object thực sự chứa boxed int, dùng phép toán nào?
A. Gọi ToString để tự unbox thành int.
B. Dùng toán tử is để tự trả về int.
C. Gọi GetType để tự unbox thành int.
D. Ép kiểu tường minh sang int để unbox.
Đáp án đúng: D

Một field trong class được khai báo readonly; nó được phép gán vào thời điểm nào?
A. Trong bất kỳ method nào của class.
B. Khi khai báo hoặc trong constructor hợp lệ.
C. Chỉ sau khi object đã tạo xong.
D. Chỉ trong getter của một property.
Đáp án đúng: B

Giữa const và readonly field, đặc điểm nào thuộc const?
A. Giá trị được biết tại thời điểm biên dịch.
B. Giá trị được nạp từ runtime configuration.
C. Giá trị được gán riêng cho từng object.
D. Giá trị được cập nhật trong constructor.
Đáp án đúng: A

Khi so sánh hai biến cùng tham chiếu một object class bằng ReferenceEquals, nhận gì?
A. false vì class không so sánh bằng tham chiếu.
B. null vì class chưa có equality operator.
C. true vì hai biến tham chiếu cùng object.
D. Lỗi compiler vì class không hỗ trợ so sánh.
Đáp án đúng: C

Trong một phương thức, string? name được khai báo khi bật nullable reference types; dấu ? chủ yếu biểu đạt gì?
A. Cho phép biểu đạt ý định có thể null.
B. Tạo một kiểu value type mới trên stack.
C. Tự tạo kiểm tra null ở mọi lời gọi.
D. Ép compiler biến string thành Nullable<T>.
Đáp án đúng: A

Với int? x=null, biểu thức x ?? 10 cho kết quả gì?
A. Kết quả là một giá trị null.
B. Kết quả là số nguyên 0.
C. Kết quả là số nguyên 10.
D. Kết quả là ngoại lệ khi chạy.
Đáp án đúng: C

Biểu thức customer?.Name có tác dụng gì khi customer bằng null?
A. Trả null thay vì truy cập Name.
B. Khởi tạo customer trước khi lấy Name.
C. Trả chuỗi trống thay cho Name.
D. Ném NullReferenceException ngay.
Đáp án đúng: A

Một biến string? s đã được kiểm tra if (s is not null); trong nhánh if compiler thường suy luận gì?
A. s luôn null trong nhánh đã kiểm tra.
B. s trở thành kiểu object sau kiểm tra.
C. s bị chuyển thành chuỗi rỗng.
D. s không null trong nhánh đã kiểm tra.
Đáp án đúng: D

Với int? n=5, phép truy cập n.Value có kết quả gì?
A. Trả về null vì kiểu là nullable.
B. Trả về số 5 chứa trong nullable.
C. Trả về true vì đã có một giá trị.
D. Trả về độ dài byte của kiểu int.
Đáp án đúng: B

Với int? n=null, truy cập n.Value gây kết quả gì?
A. Trả 0 vì int có mặc định bằng 0.
B. Ném InvalidOperationException khi chạy.
C. Trả null mà không phát sinh ngoại lệ.
D. Ném OverflowException trong phép gán.
Đáp án đúng: B

Một biến nullable cần lấy giá trị hoặc 0 nếu null; API instance nào phù hợp?
A. Dùng GetHashCode() trên nullable.
B. Dùng GetTypeCode() trên nullable.
C. Dùng GetValueOrDefault() trên nullable.
D. Dùng ToString() trên nullable.
Đáp án đúng: C

Một property nullable user.Name có thể null; dùng user.Name! có tác dụng gì?
A. Tự kiểm tra và ném nếu Name null.
B. Tắt cảnh báo phân tích null tại biểu thức.
C. Tự tạo giá trị mặc định cho Name.
D. Ép kiểu Name thành value type.
Đáp án đúng: B

Với string? s=null; s ??= "default"; sau đó s chứa gì?
A. Chứa chuỗi "default" sau phép gán.
B. Vẫn null vì toán tử chỉ dùng để đọc.
C. Chứa chuỗi rỗng thay vì "default".
D. Bị lỗi vì phép ??= không hỗ trợ string.
Đáp án đúng: A

Muốn dùng giá trị a nếu khác null, nếu không dùng b; toán tử nào hợp lý?
A. Dùng a ?. b để chọn fallback.
B. Dùng a => b để chọn fallback.
C. Dùng a ?? b để chọn fallback.
D. Dùng a == b để chọn fallback.
Đáp án đúng: C

Một biểu thức int a=7; int b=2; a/b cho ra gì?
A. Kết quả 3.5 từ phép chia nguyên.
B. Kết quả 4 từ phép chia làm tròn.
C. Kết quả 3 từ phép chia nguyên.
D. Kết quả 0 từ phép chia số nguyên.
Đáp án đúng: C

Muốn phép chia 7/2 trả giá trị thực khi hai literal ban đầu là int; cách nào phù hợp?
A. Chuyển cả hai toán hạng sang int.
B. Đổi kết quả sang double sau phép chia.
C. Dùng toán tử % thay cho phép chia.
D. Chuyển một toán hạng thành double.
Đáp án đúng: D

Với int x=5; int y=x++; giá trị y là gì?
A. y bằng 6 sau khi x tăng.
B. y bằng 0 do chưa gán x.
C. y bằng null do x có hậu tố.
D. y bằng 5 trước khi x tăng.
Đáp án đúng: D

Với int x=5; int y=++x; giá trị y là gì?
A. y bằng 5 trước khi x tăng.
B. y bằng 0 do chưa gán x.
C. y bằng 6 sau khi x tăng.
D. y bằng null do x có tiền tố.
Đáp án đúng: C

Một phép cộng số nguyên int vượt miền giá trị trong checked context; chuyện gì xảy ra?
A. Tự đổi toán hạng sang kiểu decimal.
B. Ném OverflowException cho phép cộng đó.
C. Trả int.MaxValue cho phép cộng đó.
D. Luôn cho kết quả modulo mà không báo.
Đáp án đúng: B

Muốn kiểm tra một biến object thực sự chứa string và nhận giá trị đã ép kiểu; dùng cú pháp nào?
A. Dùng as int text để pattern matching.
B. Dùng typeof string text để pattern.
C. Dùng new string text để pattern matching.
D. Dùng is string text để pattern matching.
Đáp án đúng: D

Biểu thức switch trong C# có các arm dùng pattern và =>; giá trị trả về được xác định thế nào?
A. Theo arm cuối cùng bất kể pattern.
B. Theo mọi arm rồi nối kết quả lại.
C. Theo arm khớp pattern đầu tiên thích hợp.
D. Theo arm có chuỗi điều kiện dài nhất.
Đáp án đúng: C

Một switch expression không có arm phù hợp và không có discard arm; điều gì có thể xảy ra?
A. Ném SwitchExpressionException tại runtime.
B. Trả default của kiểu kết quả tự động.
C. Luôn chọn arm đầu tiên trong switch.
D. Tự chuyển sang câu lệnh if-else.
Đáp án đúng: A

Trong biểu thức điều kiện condition ? x : y, nhánh nào được đánh giá khi condition đúng?
A. Đánh giá nhánh y và bỏ nhánh x.
B. Đánh giá cả x và y rồi chọn.
C. Không đánh giá nhánh nào của phép.
D. Đánh giá nhánh x và bỏ nhánh y.
Đáp án đúng: D

Một phép so sánh string bằng == trong C# thông thường so điều gì?
A. Nội dung hai chuỗi theo equality của string.
B. Địa chỉ tham chiếu trong mọi trường hợp.
C. Độ dài của chuỗi mà không xét ký tự.
D. Tên biến đã khai báo trong source.
Đáp án đúng: A

Khi dùng double cho giá trị số thực, cách so sánh kết quả phép tính gần nhau thường cần gì?
A. Dùng == cho mọi kết quả tính toán.
B. Ngưỡng sai số phù hợp với bài toán.
C. Đổi mọi số thực thành byte trước so.
D. Dùng ReferenceEquals để so số thực.
Đáp án đúng: B

Một vòng for phải duyệt i từ 0 tới trước n; điều kiện phổ biến nào phù hợp?
A. Dùng i < n khi tăng i từng bước.
B. Dùng i <= n khi tăng i từng bước.
C. Dùng i > n khi tăng i từng bước.
D. Dùng i == n khi tăng i từng bước.
Đáp án đúng: A

Khi một vòng while có điều kiện false ngay từ đầu, thân vòng lặp chạy bao nhiêu lần?
A. Chạy một lần rồi mới kiểm tra.
B. Không chạy lần nào khi bắt đầu.
C. Chạy ít nhất hai lần cho an toàn.
D. Chạy tới khi gặp lệnh break.
Đáp án đúng: B

Một do-while có điều kiện false sau thân vòng lặp; thân được thực thi mấy lần?
A. Không thực thi lần nào trong mọi trường hợp.
B. Thực thi hai lần trước khi kiểm tra.
C. Thực thi một lần trước khi kiểm tra.
D. Thực thi cho đến khi có return.
Đáp án đúng: C

Trong một vòng lặp lồng nhau, break đặt trong vòng trong thoát khỏi phần nào?
A. Chỉ thoát vòng trong đang chạy.
B. Thoát mọi vòng lặp cùng phương thức.
C. Kết thúc luôn chương trình Console.
D. Chuyển sang đầu vòng ngoài bất kể.
Đáp án đúng: A

Một phương thức có return trong if; sau lệnh return điều gì xảy ra?
A. Vòng lặp ngoài phương thức được chạy lại.
B. Mọi lệnh còn lại trong block vẫn chạy.
C. Một exception mới được ném tự động.
D. Phương thức kết thúc với giá trị trả về.
Đáp án đúng: D

Một switch statement có case chứa break; break đưa luồng xử lý đến đâu?
A. Ra khỏi phương thức chứa switch ngay.
B. Sang case kế bất kể điều kiện nào.
C. Ra khỏi switch statement hiện tại.
D. Về đầu switch để xét lại biểu thức.
Đáp án đúng: C

Trong foreach (var item in list), mục đích chính là gì?
A. Duyệt lần lượt các phần tử của list.
B. Tạo một bản copy list ở mỗi lần lặp.
C. Sắp xếp list trước khi vào vòng lặp.
D. Đảm bảo list tự động không bị sửa.
Đáp án đúng: A

Muốn dừng một lần lặp và tiếp tục lần kế của vòng while, dùng gì?
A. Dùng return trong thân vòng while.
B. Dùng continue trong thân vòng while.
C. Dùng throw trong thân vòng while.
D. Dùng break trong thân vòng while.
Đáp án đúng: B

Khi dùng foreach trên List<T> và thêm phần tử vào list trong quá trình duyệt, thường dẫn đến gì?
A. Enumerator tự duyệt an toàn các mục mới.
B. Enumerator có thể báo collection đã đổi.
C. Enumerator tự sao chép list trước khi duyệt.
D. Enumerator luôn bỏ qua thay đổi mà không báo.
Đáp án đúng: B

Muốn thực hiện hành động chỉ khi cả điều kiện A lẫn B đúng, dùng phép toán nào?
A. Dùng A && B cho kết hợp ngắn mạch.
B. Dùng A || B cho kết hợp ngắn mạch.
C. Dùng A ?? B cho kết hợp ngắn mạch.
D. Dùng A == B cho kết hợp ngắn mạch.
Đáp án đúng: A

Một phương thức nhận int x theo tham số thông thường rồi tăng x; biến int phía caller thay đổi ra sao?
A. Không đổi do truyền bản sao giá trị.
B. Đổi cùng x trong phương thức được gọi.
C. Bị chuyển thành một boxed reference.
D. Bị đặt về 0 sau khi method kết thúc.
Đáp án đúng: A

Một phương thức cần sửa trực tiếp biến int phía caller; dạng tham số nào phù hợp?
A. Dùng in int với đối số đã khởi tạo.
B. Dùng params int với đối số khởi tạo.
C. Dùng ref int với đối số đã khởi tạo.
D. Dùng int? với đối số đã khởi tạo.
Đáp án đúng: C

Một phương thức dùng out int result; cam kết nào cần có khi trả về bình thường?
A. Phải đọc giá trị result trước khi gọi method.
B. Phải tạo mới result với từ khóa new.
C. Phải gán result trước khi method kết thúc.
D. Phải khai báo result là trường của class.
Đáp án đúng: C

Một phương thức khai báo params int[] values cho phép caller làm gì?
A. Truyền một đối số bất kỳ không kiểm tra kiểu.
B. Truyền danh sách số lượng đối số linh hoạt.
C. Bỏ qua việc tạo array ở mọi lời gọi.
D. Thay đổi kiểu trả về theo từng đối số.
Đáp án đúng: B

Hai phương thức cùng tên khác kiểu hoặc số tham số được gọi là gì?
A. Overloading khi có chữ ký khác nhau.
B. Overriding khi có chữ ký khác nhau.
C. Hiding khi có chữ ký khác nhau.
D. Boxing khi có chữ ký khác nhau.
Đáp án đúng: A

Hai phương thức chỉ khác kiểu trả về nhưng có cùng tên và parameter list; overload được không?
A. Có, compiler chọn theo biến nhận kết quả.
B. Có, runtime chọn theo object tạo trước.
C. Không, kiểu trả về không đủ phân biệt.
D. Có, miễn tên parameter được đổi.
Đáp án đúng: C

Một method có tham số mặc định int count=10; caller không truyền count thì sao?
A. Trả lỗi vì mọi tham số luôn bắt buộc.
B. Dùng giá trị mặc định 10 của tham số.
C. Dùng giá trị mặc định 0 của int.
D. Lấy count từ field có cùng tên trong class.
Đáp án đúng: B

Khi gọi Calculate(price: 20, tax: 5), hai phần sau dấu hai chấm biểu thị gì?
A. Generic constraints gắn tên với type.
B. Object initializers khởi tạo field.
C. Named arguments gắn tên với giá trị.
D. Lambda parameters khai báo method.
Đáp án đúng: C

Một phương thức async trả Task<int> khi cần kết quả; caller thường lấy bằng cách nào?
A. Dùng new để nhận kết quả bất đồng bộ.
B. Dùng yield để nhận kết quả bất đồng bộ.
C. Dùng lock để nhận kết quả bất đồng bộ.
D. Dùng await để nhận kết quả bất đồng bộ.
Đáp án đúng: D

Trong C#, yield return trong iterator method thường dùng để làm gì?
A. Phát lần lượt giá trị khi được duyệt.
B. Trả ngay toàn bộ array đã cấp phát.
C. Ném ngoại lệ để hủy phép duyệt.
D. Buộc phương thức chạy trong thread mới.
Đáp án đúng: A

Một lambda (x) => x * 2 được gán vào Func<int,int>; ý nghĩa nào đúng?
A. Nhận hai int và không trả về kết quả.
B. Nhận một bool và trả một string.
C. Nhận một object và trả một Task.
D. Nhận một int và trả một int kết quả.
Đáp án đúng: D

Một Action<string> khác Func<string,int> ở điểm nào?
A. Action luôn trả về kiểu string.
B. Action chỉ gọi được với async.
C. Action không biểu thị giá trị trả về.
D. Action chỉ dùng được trong class abstract.
Đáp án đúng: C

Một method generic T Identity<T>(T input) thể hiện gì?
A. Kiểu T luôn cố định thành object.
B. Kiểu T chỉ nhận kiểu class cụ thể.
C. Kiểu T phải là numeric value type.
D. Kiểu T được xác định khi dùng method.
Đáp án đúng: D

Một generic method có where T : class; giới hạn nào được nêu?
A. T phải là kiểu giá trị phù hợp.
B. T bắt buộc là struct không nullable.
C. T bắt buộc là enum hoặc delegate.
D. T phải là kiểu tham chiếu phù hợp.
Đáp án đúng: D

Một extension method cho string thường cần điều kiện cú pháp nào ở tham số đầu?
A. Dùng ref trước tham số nhận mở rộng.
B. Dùng this trước tham số nhận mở rộng.
C. Dùng out trước tham số nhận mở rộng.
D. Dùng params trước tham số nhận mở rộng.
Đáp án đúng: B

Một instance constructor trong class có tác dụng chính gì khi new object?
A. Được gọi lại mỗi lần gọi method.
B. Khởi tạo trạng thái của instance mới.
C. Tự cấp thêm mọi tham số của object.
D. Thay thế garbage collector của runtime.
Đáp án đúng: B

Một field private được truy cập qua property public với get/set; lợi ích chính nào?
A. Buộc mọi field trở thành hằng compile.
B. Buộc mọi object dùng cùng dữ liệu static.
C. Kiểm soát hợp đồng truy cập trạng thái.
D. Ngăn class tham gia inheritance.
Đáp án đúng: C

Một auto-property public int Age { get; set; } có cơ chế lưu trạng thái nào?
A. Property tự ghi vào một file của app.
B. Compiler tạo backing field cho property.
C. Property không thể giữ trạng thái giữa lời gọi.
D. Property luôn dùng một biến static chung.
Đáp án đúng: B

Một property chỉ có get với giá trị tính từ field khác được dùng nhằm điều gì?
A. Cung cấp dữ liệu đọc không có public setter.
B. Buộc compiler cấp lại object mỗi lần đọc.
C. Cho phép caller gán trực tiếp property.
D. Bỏ qua các kiểm tra trong getter.
Đáp án đúng: A

Một property có private set thì code nào thường sửa được qua setter?
A. Mọi code bất kỳ có reference tới object.
B. Chỉ các method static của kiểu khác.
C. Mọi lớp ở assembly khác đều sửa được.
D. Thành viên bên trong kiểu khai báo property.
Đáp án đúng: D

Một class khai báo static method; cách gọi thông thường nào phù hợp?
A. Gọi qua tên kiểu thay vì instance.
B. Chỉ gọi qua object được new trước.
C. Chỉ gọi từ một constructor instance.
D. Chỉ gọi trong vòng lặp foreach.
Đáp án đúng: A

Một sealed class có ràng buộc nào?
A. Không thể khai báo method bên trong class.
B. Không thể khai báo interface được implement.
C. Không thể new instance của class đó.
D. Không thể dùng nó làm base class để kế thừa.
Đáp án đúng: D

Một abstract class có abstract method chưa triển khai; có thể new trực tiếp không?
A. Có thể new nếu gọi constructor public.
B. Có thể new nếu method abstract là public.
C. Có thể new nếu dùng type inference var.
D. Không thể tạo instance abstract class trực tiếp.
Đáp án đúng: D

Một constructor của derived class cần gọi constructor base có tham số; cú pháp nào hỗ trợ?
A. Dùng : this(args) để gọi constructor base.
B. Dùng : base(args) sau khai báo constructor.
C. Dùng override base(args) ở thân class.
D. Dùng new base(args) trong property setter.
Đáp án đúng: B

Một constructor gọi constructor khác cùng class để tái sử dụng logic; cú pháp nào phù hợp?
A. Dùng : this(args) trong constructor initializer.
B. Dùng : base(args) để gọi constructor cùng class.
C. Dùng : new(args) trong constructor initializer.
D. Dùng : static(args) trong constructor initializer.
Đáp án đúng: A

Muốn một class chỉ hiển thị cho code trong cùng assembly theo access modifier; chọn gì?
A. Khai báo internal cho class cấp namespace.
B. Khai báo protected cho class cấp namespace.
C. Khai báo private cho class cấp namespace.
D. Khai báo sealed cho class cấp namespace.
Đáp án đúng: A

Một thành viên protected trong base class được phép truy cập điển hình ở đâu?
A. Mọi class trong assembly không cần kế thừa.
B. Mọi method static trong mọi namespace.
C. Bên trong base và những derived class hợp lệ.
D. Chỉ trong constructor không tham số của base.
Đáp án đúng: C

Một property có init accessor thay set; caller thường được gán ở lúc nào?
A. Trong giai đoạn khởi tạo object hợp lệ.
B. Trong mọi lần gọi method sau khi new.
C. Chỉ khi object đã bị garbage collect.
D. Chỉ khi phương thức Dispose đã chạy.
Đáp án đúng: A

Một class dùng required string Name trong C# hiện đại; mục đích nào?
A. Buộc member luôn có giá trị bằng null.
B. Buộc caller khởi tạo member theo hợp đồng.
C. Buộc compiler tạo constructor không tham số.
D. Buộc member trở thành readonly tại runtime.
Đáp án đúng: B

Một field nên không cho code ngoài class truy cập trực tiếp; modifier nào dùng?
A. Dùng public trên field của class.
B. Dùng private trên field của class.
C. Dùng protected internal trên mọi field.
D. Dùng static trên field của class.
Đáp án đúng: B

Class Dog : Animal trong C# biểu thị quan hệ nào?
A. Animal kế thừa từ class con Dog.
B. Dog chỉ khai báo một property Animal.
C. Dog tự động là interface của Animal.
D. Dog kế thừa từ base class Animal.
Đáp án đúng: D

Một class C# muốn kế thừa hai class khác nhau trực tiếp; điều gì đúng?
A. Được nếu hai base class cùng public.
B. Không hỗ trợ đa kế thừa class trực tiếp.
C. Được nếu cả hai đều sealed class.
D. Được nếu dùng từ khóa multiple.
Đáp án đúng: B

Một base reference trỏ tới instance Derived; gọi virtual method đã override sẽ chạy gì?
A. Đoạn override trên runtime type Derived.
B. Luôn đoạn base theo kiểu biến khai báo.
C. Đoạn constructor của base ngay lúc gọi.
D. Đoạn method static trùng tên của Derived.
Đáp án đúng: A

Trong derived method đã override, muốn gọi triển khai method ở base; dùng gì?
A. Dùng base.Method() để gọi phương thức base.
B. Dùng this.base() để gọi phương thức base.
C. Dùng new.Method() để gọi phương thức base.
D. Dùng parent.Method() để gọi phương thức base.
Đáp án đúng: A

Dùng new để khai báo method trùng chữ ký với base không virtual; cơ chế nào xảy ra?
A. Ghi đè method base bằng dynamic dispatch.
B. Xóa method base khỏi metadata assembly.
C. Ẩn method base, không phải polymorphic override.
D. Thay base method thành abstract tự động.
Đáp án đúng: C

Một base virtual method bị sealed override trong class giữa; class con tiếp theo làm gì?
A. Có thể override nếu thêm virtual mới.
B. Có thể override chỉ khi method private.
C. Buộc phải override method đó lần nữa.
D. Không thể override lại method đó.
Đáp án đúng: D

Một abstract method trong abstract class có ràng buộc nào cho lớp con cụ thể?
A. Lớp con concrete phải cung cấp triển khai.
B. Lớp con concrete không được triển khai method.
C. Method tự có body rỗng được kế thừa.
D. Method chỉ có thể được gọi từ destructor.
Đáp án đúng: A

Trong C#, object obj trỏ tới Derived; kiểm tra obj is Base cho kết quả gì khi Derived kế thừa Base?
A. true vì Derived tương thích Base.
B. false vì obj không đúng tên Base.
C. null vì obj có runtime type Derived.
D. Lỗi compile vì Base là một class.
Đáp án đúng: A

Một instance Derived được gán sang biến Base mà không ép kiểu tường minh; thao tác gọi là gì?
A. Downcast sang kiểu derived hợp lệ.
B. Upcast sang kiểu base hợp lệ.
C. Boxing sang boxed value type.
D. Unboxing từ một object reference.
Đáp án đúng: B

Cần downcast nhưng muốn nhận null khi không tương thích thay vì ném; toán tử nào hữu ích?
A. Dùng is với kiểu reference đích.
B. Dùng as với kiểu reference đích.
C. Dùng typeof với kiểu reference đích.
D. Dùng checked với kiểu reference đích.
Đáp án đúng: B

Một object cần thiết kế ToString riêng để in mô tả có nghĩa; cách nào phù hợp?
A. Hide ToString() bằng static method.
B. Override GetType() để trả chuỗi mô tả.
C. Hide Equals() để trả chuỗi mô tả.
D. Override ToString() trên class tương ứng.
Đáp án đúng: D

Hai đối tượng được định nghĩa bằng nhau theo nội dung; khi override Equals nên xem xét điều gì?
A. Giữ hợp đồng nhất quán với GetHashCode.
B. Giữ ToString trả cùng địa chỉ bộ nhớ.
C. Giữ GetType tự thay đổi runtime type.
D. Giữ constructor chỉ cho một instance.
Đáp án đúng: A

Một sealed override method trong derived class cho biết điều gì?
A. Dừng mọi lời gọi method từ base reference.
B. Dừng việc override method ở lớp kế tiếp.
C. Dừng việc implements mọi interface khác.
D. Dừng việc tạo instance của derived class.
Đáp án đúng: B

Một derived constructor muốn kiểm tra dữ liệu base trước khi dùng field riêng; cơ chế khởi tạo nào cần hiểu?
A. Derived constructor chạy xong trước khi vào base.
B. Mọi field của base khởi tạo sau property con.
C. Base constructor chạy trước thân derived constructor.
D. Mọi constructor chạy song song theo runtime.
Đáp án đúng: C

Một class khai báo : IDisposable thì cần làm gì để thỏa interface?
A. Cung cấp triển khai ToString() phù hợp.
B. Cung cấp triển khai Dispose() phù hợp.
C. Cung cấp constructor nhận IDisposable.
D. Cung cấp một static field tên Dispose.
Đáp án đúng: B

Một interface khai báo void Save(); class implement public void Save() có thể dùng cách nào?
A. Chỉ cần khai báo private void Save().
B. Chỉ cần khai báo static void Save().
C. Implement công khai member interface đó.
D. Chỉ cần khai báo protected void Save().
Đáp án đúng: C

Hai interface có member trùng tên nhưng cần hành vi khác nhau trong một class; dùng gì?
A. Hai public method có chữ ký hoàn toàn giống.
B. Một private field có tên giống cả hai member.
C. Explicit interface implementation cho từng interface.
D. Một static constructor được gọi theo interface.
Đáp án đúng: C

Một object được giữ trong biến kiểu interface; caller truy cập những member nào qua biến này?
A. Những member khả dụng theo kiểu interface.
B. Mọi private field của class runtime.
C. Mọi method của class dù không thuộc interface.
D. Mọi protected method từ base class.
Đáp án đúng: A

Một interface là hợp đồng lưu dữ liệu; lợi ích khi test service phụ thuộc interface là gì?
A. Có thể dùng interface để tạo object với new.
B. Có thể thay implementation bằng fake trong test.
C. Có thể bỏ mọi điều kiện kiểm tra trong service.
D. Có thể tránh mọi lỗi runtime bằng interface.
Đáp án đúng: B

Một abstract class khác interface ở khả năng nào của class?
A. Có thể kế thừa trực tiếp nhiều base class.
B. Có thể định nghĩa field instance trong interface.
C. Có thể được khởi tạo dù còn abstract member.
D. Có thể giữ instance state và constructor.
Đáp án đúng: D

Một class implement IComparer<T> dùng thành phần nào để quyết định thứ tự?
A. Phương thức Equals(T x,T y) của comparer.
B. Phương thức Compare(T x,T y) của comparer.
C. Phương thức GetHashCode(T value) của comparer.
D. Phương thức ToString(T value) của comparer.
Đáp án đúng: B

Khi một interface generic có type parameter, mục đích chính của T là gì?
A. Luôn buộc mọi implementation trả object.
B. Luôn cấp phát một instance mới cho T.
C. Diễn tả kiểu dùng trong hợp đồng có kiểm tra.
D. Luôn ngăn interface được sử dụng ở runtime.
Đáp án đúng: C

Một derived class kế thừa base đã implement interface; điều gì thường đúng?
A. Derived phải luôn implement lại toàn bộ interface.
B. Derived không thể gán sang biến interface.
C. Derived tự tách khỏi mọi interface của base.
D. Derived cũng tương thích với interface đó.
Đáp án đúng: D

Một đoạn mã có try/catch bắt DivideByZeroException; trường hợp nào sẽ vào catch đó?
A. Phép chia nguyên cho 0 phát sinh exception.
B. Phép chia nguyên cho 1 phát sinh exception.
C. Phép so sánh số nguyên với 0 phát sinh exception.
D. Phép cộng số nguyên với 0 phát sinh exception.
Đáp án đúng: A

Một catch muốn ném lại cùng exception và giữ stack trace; cú pháp nào phù hợp?
A. Dùng throw ex; bên trong catch block.
B. Dùng return ex; bên trong catch block.
C. Dùng throw; bên trong catch block.
D. Dùng new ex; bên trong catch block.
Đáp án đúng: C

Một catch dùng throw ex; thay cho throw; có hệ quả quan trọng nào?
A. Có thể làm thay đổi thông tin stack trace.
B. Bảo đảm giữ nguyên toàn bộ stack trace.
C. Tự chuyển exception thành InnerException.
D. Luôn bỏ qua tất cả stack trace trước đó.
Đáp án đúng: A

Một finally đi kèm try/catch thông thường có mục đích gì?
A. Chỉ chạy khi không có exception phát sinh.
B. Chạy logic cleanup khi rời khối xử lý.
C. Chỉ chạy sau khi catch cùng kiểu chạy.
D. Chỉ chạy khi method không có return.
Đáp án đúng: B

Một async resource implement IAsyncDisposable; cú pháp nào phù hợp để giải phóng?
A. Dùng await catch với resource.
B. Dùng async finally với resource.
C. Dùng yield using với resource.
D. Dùng await using với resource.
Đáp án đúng: D

Một phương thức nhận count âm và không thể chấp nhận theo contract; exception nào hợp lý?
A. Ném NullReferenceException với count.
B. Ném ArgumentOutOfRangeException với count.
C. Ném StackOverflowException với count.
D. Ném FileNotFoundException với count.
Đáp án đúng: B

Một property getter phát hiện object ở trạng thái không cho phép thao tác; exception nào thích hợp?
A. Ném ArgumentNullException cho trạng thái đó.
B. Ném IndexOutOfRangeException cho trạng thái.
C. Ném FormatException cho trạng thái.
D. Ném InvalidOperationException cho trạng thái đó.
Đáp án đúng: D

Một method ParseInt tự viết muốn báo lỗi định dạng dữ liệu chuỗi; exception nào hợp lý?
A. Ném IOException khi chuỗi không hợp lệ.
B. Ném TaskCanceledException khi chuỗi không hợp lệ.
C. Ném ObjectDisposedException khi chuỗi lỗi.
D. Ném FormatException khi chuỗi không hợp lệ.
Đáp án đúng: D

Một exception được catch rồi ghi log, sau đó code nuốt lỗi và trả thành công; rủi ro gì?
A. Caller có thể hiểu sai rằng thao tác đã thành công.
B. CLR sẽ tự ném lại exception sau khi return.
C. Compiler sẽ không cho phép mọi catch kiểu này.
D. Finally tự động chuyển thành ngoại lệ khác.
Đáp án đúng: A

Một custom exception cần giữ nguyên nguyên nhân gốc để chẩn đoán; nên làm gì?
A. Chuyển exception gốc thành một field bool.
B. Đặt exception gốc vào GetHashCode.
C. Đổi exception gốc thành string rồi bỏ object.
D. Chuyển exception gốc thành InnerException.
Đáp án đúng: D

Một method cần báo lỗi kiểm tra đầu vào thay vì trả dữ liệu sai; cách nào phù hợp?
A. Lặng lẽ trả số 0 cho mọi đầu vào lỗi.
B. Ném exception rõ khi contract bị vi phạm.
C. Thay mọi đầu vào lỗi thành null rồi chạy.
D. Tự bắt mọi exception và trả thành công.
Đáp án đúng: B

Một code sau throw new InvalidOperationException() trong cùng block, không có nhánh nhảy khác; tính chất nào đúng?
A. Các câu lệnh kế tiếp luôn được thực thi.
B. Các câu lệnh kế tiếp tự chuyển sang finally.
C. Các câu lệnh kế tiếp chạy trước khi throw.
D. Các câu lệnh kế tiếp không được thực thi.
Đáp án đúng: D
