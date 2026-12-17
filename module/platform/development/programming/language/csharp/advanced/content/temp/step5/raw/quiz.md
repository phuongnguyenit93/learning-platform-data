Một API kho dữ liệu cần giữ nguyên kiểu phần tử khi truyền qua nhiều lớp và tránh ép kiểu thủ công; lợi ích chính của generic<T> là gì?
A. Tự chuyển mọi phần tử thành object tại runtime
B. Bỏ toàn bộ kiểm tra kiểu trong phần thân hàm
C. Giữ an toàn kiểu nhờ kiểm tra lúc biên dịch
D. Buộc mọi kiểu T có constructor không tham số
Đáp án đúng: C

Phương thức Repository<T> khai báo where T : class; nhóm muốn biết giới hạn quan trọng của T là gì?
A. T phải là một struct do người dùng tự định nghĩa
B. T phải là một enum có kiểu cơ sở là int
C. T phải có constructor nhận chuỗi làm đối số
D. T phải là một kiểu tham chiếu theo ràng buộc
Đáp án đúng: D

Một phương thức nhận T với where T : struct; đối số kiểu nào sau đây không đáp ứng ràng buộc?
A. int không đáp ứng ràng buộc generic struct
B. DateTime không đáp ứng ràng buộc generic struct
C. Nullable<int> không đáp ứng ràng buộc struct
D. Guid không đáp ứng ràng buộc generic struct
Đáp án đúng: C

Lớp Cache<T> tạo đối tượng bằng new T() và khai báo where T : new(); yêu cầu nào được kiểm tra?
A. T có private constructor không tham số
B. T có public constructor không tham số
C. T có public constructor nhận tham số T
D. T có static factory không tham số trả về T
Đáp án đúng: B

Một generic xử lý dữ liệu nhị phân có where T : unmanaged; kiểu nào không thể dùng làm T theo ràng buộc này?
A. Struct chỉ chứa các trường số nguyên không dấu
B. Struct chỉ chứa các trường float và double
C. Struct chứa trường tham chiếu kiểu string
D. Enum có kiểu dữ liệu nền là kiểu số nguyên
Đáp án đúng: C

Một hàm dùng item.Dispose() bên trong thân generic và không muốn kiểm tra kiểu bằng cast; ràng buộc nào phù hợp?
A. Khai báo where T : IComparable cho kiểu T
B. Khai báo where T : ICloneable cho kiểu T
C. Khai báo where T : IFormattable cho kiểu T
D. Khai báo where T : IDisposable cho kiểu T
Đáp án đúng: D

Một generic class cần giới hạn T là kiểu tham chiếu triển khai IDisposable và có constructor không tham số; cú pháp nào hợp lệ?
A. Dùng where T : class, IDisposable, new()
B. Dùng where T : new(), class, IDisposable
C. Dùng where T : IDisposable, new(), class
D. Dùng where T : class, new(), IDisposable
Đáp án đúng: A

Hàm Identity<T>(T value) được gọi bằng Identity(42) mà không chỉ rõ <T>; trình biên dịch suy ra T từ đâu?
A. Từ kiểu của đối số 42 tại lời gọi hàm
B. Từ tên generic method được ghi trong mã
C. Từ kiểu return của phương thức Main trước
D. Từ thuộc tính assembly chứa lời gọi này
Đáp án đúng: A

Một vòng lặp lưu nhiều int vào List<int> thay cho ArrayList; lợi ích trực tiếp về biểu diễn phần tử là gì?
A. Mọi int được lưu trực tiếp trên stack của hàm
B. Mọi int được chuyển thành string trước khi lưu
C. Tránh boxing int khi thêm vào tập hợp generic
D. Mọi List<int> đều được cấp phát không dùng heap
Đáp án đúng: C

Có Dog : Animal và IEnumerable<Dog> dogs; phép gán nào dùng hiệp biến generic hợp lệ?
A. Gán dogs cho biến List<Animal> animals
B. Gán dogs cho biến IEnumerable<Animal> animals
C. Gán dogs cho biến IList<Animal> animals
D. Gán dogs cho biến ICollection<Animal> animals
Đáp án đúng: B

Có Dog : Animal và một Action<Animal> handle; phép gán nào hợp lệ nhờ phản biến của delegate?
A. Gán handle cho biến Action<string> onDog
B. Gán handle cho biến Func<Dog> onDog
C. Gán handle cho biến Action<Dog> onDog
D. Gán handle cho biến Action<int> onDog
Đáp án đúng: C

Có Dog kế thừa Animal và một List<Dog> dogs; vì sao không gán trực tiếp cho List<Animal>?
A. List<T> tự chuyển dữ liệu sang mảng khi bị gán
B. List<T> bất biến, tránh thêm Animal không phải Dog
C. List<T> chỉ nhận tham số kiểu value type trong C#
D. List<T> luôn được biên dịch thành kiểu Animal[]
Đáp án đúng: B

Một Dictionary<string,int> cần coi hai khóa "ABC" và "abc" là tương đương; cách khai báo nào phù hợp?
A. Truyền StringComparison.OrdinalIgnoreCase làm giá trị item
B. Dùng StringComparer.OrdinalIgnoreCase khi tạo Dictionary
C. Thêm [IgnoreCase] vào mọi tham số string của Dictionary
D. Dùng ToString() trên từng khóa mỗi khi tra Dictionary
Đáp án đúng: B

Một callback nhận int rồi trả về string kết quả tính toán; kiểu delegate có sẵn nào mô tả chữ ký đó?
A. Dùng Func<int, string> cho hàm có giá trị trả về
B. Dùng Action<int, string> cho hàm có kết quả trả về
C. Dùng Predicate<string> cho hàm nhận một số int
D. Dùng EventHandler<int> cho hàm trả về string
Đáp án đúng: A

Một callback chỉ ghi log tên người dùng kiểu string và không trả giá trị; delegate có sẵn nào phù hợp?
A. Dùng Func<string> cho callback không trả về
B. Dùng Predicate<string> cho callback trả về void
C. Dùng Comparison<string> cho callback trả về void
D. Dùng Action<string> cho callback không trả về
Đáp án đúng: D

Một multicast delegate chứa hai handler void, handler đầu ném ngoại lệ chưa được bắt khi gọi delegate; handler sau được xử lý ra sao?
A. Handler sau luôn được gọi bởi delegate multicast
B. Handler sau tự được xếp vào một task khác
C. Handler sau không chạy nếu handler đầu ném lỗi
D. Handler sau tự bắt ngoại lệ từ handler đầu
Đáp án đúng: C

Một service khai báo public event EventHandler? Changed; mã bên ngoài service được phép làm gì với event?
A. Gọi Changed.Invoke trực tiếp từ mọi lớp
B. Đăng ký hoặc hủy đăng ký qua += và -=
C. Gán Changed = null tùy ý từ bên ngoài
D. Đọc trực tiếp danh sách delegate của Changed
Đáp án đúng: B

Một đối tượng singleton phát event, còn subscriber tạo theo mỗi màn hình và không unsubscribe khi rời màn hình; rủi ro nào thường gặp?
A. Subscriber tự xóa tất cả handler khi UI đóng
B. Event sẽ chuyển tự động thành weak reference
C. GC sẽ tự hủy mọi event đang còn listener
D. Publisher giữ tham chiếu tới subscriber qua event
Đáp án đúng: D

Trong lớp phát event Changed kiểu EventHandler?, mẫu gọi nào tránh lỗi khi chưa có subscriber?
A. Dùng Changed.Invoke(this, EventArgs.Empty)
B. Gọi Changed?.Invoke(this, EventArgs.Empty)
C. Dùng Changed!.Invoke(this, EventArgs.Empty)
D. Dùng Changed = new EventHandler(this)
Đáp án đúng: B

Muốn khai báo phương thức mở rộng ToSlug(this string text) theo cú pháp extension cổ điển; nơi đặt phương thức hợp lệ là đâu?
A. Phương thức static trong một lớp static không generic
B. Phương thức instance trong một lớp static không generic
C. Phương thức static trong một record struct bất kỳ
D. Phương thức instance trong một interface abstract
Đáp án đúng: A

Một class có sẵn method Normalize() phù hợp, namespace còn khai báo extension Normalize() cùng chữ ký; lời gọi obj.Normalize() chọn gì?
A. Luôn ưu tiên extension method từ namespace
B. Instance method phù hợp được ưu tiên hơn extension
C. Bắt buộc báo lỗi vì hai method cùng tên
D. Chọn method ở assembly được tải sau cùng
Đáp án đúng: B

Một biến string? value hiện là null nhưng bạn gọi một extension method qua value.Ext(); chuyện gì xảy ra ngay ở bước gọi extension?
A. Lời gọi có thể vào extension với receiver null
B. C# luôn ném NullReferenceException trước khi vào hàm
C. Extension tự khởi tạo string rỗng cho receiver
D. Compiler tự bỏ lời gọi nếu receiver bằng null
Đáp án đúng: A

Hai record class User(1, "An") được tạo riêng biệt; nếu không tùy biến equality, phép Equals giữa chúng dựa vào điều gì?
A. Chỉ so sánh địa chỉ của hai object trên heap
B. So sánh giá trị các thành phần của record
C. Chỉ so sánh tham chiếu của các constructor
D. Chỉ so sánh số lượng trường được khai báo
Đáp án đúng: B

Một record Order chứa List<int> Lines và được copy bằng with { Id = 2 }; quan hệ của Lines giữa hai record thường là gì?
A. Hai record tham chiếu cùng List<int> ban đầu
B. Cú pháp with luôn deep-copy từng phần tử List
C. List<int> mới tự được tạo bởi record compiler
D. Bản record mới luôn chuyển Lines thành null
Đáp án đúng: A

Khai báo record struct Point(int X, int Y); ngữ nghĩa lưu trữ quan trọng của Point trong C# là gì?
A. Point là kiểu giá trị và sao chép theo giá trị
B. Point là kiểu tham chiếu có identity như class
C. Point là interface chỉ dùng để ràng buộc generic
D. Point là delegate có thể trỏ đến hai handler
Đáp án đúng: A

Một class có thuộc tính public string Name { get; init; }; code nào đặt Name hợp lệ mà không cần custom constructor?
A. Gán Name sau khi đối tượng đã tạo và được sử dụng
B. Gán Name bất cứ lúc nào qua setter như set thường
C. Đặt Name trong object initializer khi tạo đối tượng
D. Gán Name chỉ từ phương thức extension của class
Đáp án đúng: C

Một class khai báo public required string Name { get; init; }; lệnh new Person() trong C# hiện đại có rủi ro gì?
A. Trình biên dịch tự gán Name là chuỗi rỗng
B. Runtime chỉ báo lỗi khi gọi Name lần đầu
C. Name tự nhận giá trị của tên lớp Person
D. Lỗi compile khi chưa khởi tạo thuộc tính required Name
Đáp án đúng: D

Một positional record record Point(int X, int Y) được tạo, cần tách X,Y trực tiếp sang hai biến; hỗ trợ nào thường được sinh?
A. Hàm CloneDeep sao chép toàn bộ mọi tham chiếu
B. Hàm TryParse chuyển mọi kiểu đối tượng sang Point
C. Hàm Deconstruct phục vụ cú pháp deconstruction
D. Hàm SerializeJson tự sinh từ positional record
Đáp án đúng: C

Một đối tượng user có property Age; biểu thức pattern nào chọn user khác null và Age từ 18 trở lên?
A. Dùng user is { Age = >= 18 } để kiểm tra
B. Dùng user is { Age => 18 } để kiểm tra
C. Dùng user is { Age: => 18 } để kiểm tra
D. Dùng user is { Age: >= 18 } để kiểm tra
Đáp án đúng: D

Một switch expression xử lý điểm số nhưng các nhánh trước không bao phủ mọi giá trị; pattern nào làm nhánh dự phòng chung?
A. Dùng nhánh null => fallback cho mọi giá trị
B. Dùng nhánh _ => fallback cho trường hợp còn lại
C. Dùng nhánh 0 => fallback cho mọi giá trị
D. Dùng nhánh default: fallback trong switch expression
Đáp án đúng: B

Cần kiểm tra n là số nguyên lớn hơn 0 và nhỏ hơn 100 bằng logical pattern; biểu thức nào phù hợp?
A. Dùng n is > 0 or < 100 trong điều kiện
B. Dùng n is > 0 and < 100 trong điều kiện
C. Dùng n is > 0 not < 100 trong điều kiện
D. Dùng n is > 0 xor < 100 trong điều kiện
Đáp án đúng: B

Một int[] values cần bắt đầu bằng 1 và kết thúc bằng 5, các phần tử giữa tùy ý; C# list pattern nào mô tả điều này?
A. Dùng values is [1, 5, ..] để nhận diện mẫu
B. Dùng values is [.., 1, 5] để nhận diện mẫu
C. Dùng values is [1, 5] để nhận diện mọi độ dài
D. Dùng values is [1, .., 5] để nhận diện mẫu
Đáp án đúng: D

Một object x thực tế chứa string; với if (x is string s), biến s trong nhánh true có kiểu gì?
A. s có kiểu string sau khi kiểm tra type pattern
B. s luôn giữ kiểu object như biến gốc x
C. s chuyển thành dynamic trước khi vào nhánh
D. s trở thành nullable int từ biểu thức is
Đáp án đúng: A

Một class tự overload toán tử ==; cần kiểm tra tham chiếu x khác null không bị ảnh hưởng bởi overload; cách nào ổn định?
A. Dùng x != null luôn bỏ qua mọi overload
B. Dùng x.Equals(null) với object có thể null
C. Dùng x == default luôn bỏ qua overload
D. Dùng x is not null với constant pattern
Đáp án đúng: D

Dự án bật nullable reference types; khai báo string? name khác string name chủ yếu ở đặc tính nào?
A. Compiler phân tích và cảnh báo khả năng null
B. Tạo một kiểu runtime Nullable<string> mới
C. Tự chuyển null thành chuỗi rỗng khi chạy
D. Tự thêm kiểm tra null ở mọi phép truy cập
Đáp án đúng: A

Một biến userName được khai báo string?, code gọi userName!.Length; toán tử ! ở đây thực sự làm gì?
A. Tắt cảnh báo null, không thêm kiểm tra runtime
B. Chuyển null thành string.Empty trước khi truy cập
C. Bảo đảm runtime không thể ném NullReferenceException
D. Tạo bản sao chuỗi không nullable lúc chạy
Đáp án đúng: A

Sau khi if (value is null) return; với value là string?, trình biên dịch thường suy ra điều gì ở dòng tiếp theo?
A. value vẫn chắc chắn null dù đã return nhánh đó
B. value tự đổi kiểu thành object khi qua điều kiện
C. Compiler xem value không null ở nhánh tiếp theo
D. value luôn bị chép vào vùng nhớ stack riêng
Đáp án đúng: C

Một API TryRead(out string? text) trả bool; muốn compiler biết text khác null nếu trả true, nên đánh dấu out parameter bằng gì?
A. Dùng [MaybeNull] trên out parameter để báo true
B. Dùng [Obsolete] trên out parameter để báo true
C. Dùng [Serializable] trên out parameter để báo true
D. Dùng [NotNullWhen(true)] trên out parameter
Đáp án đúng: D

Một phương thức cũ gắn [Obsolete("Use NewApi")] không bật chế độ error; khi code khác gọi phương thức này, hiệu ứng thường là gì?
A. Runtime tự xóa phương thức khỏi assembly đang chạy
B. Runtime tự thay lời gọi sang NewApi cùng tên
C. Trình biên dịch phát cảnh báo về API đã lỗi thời
D. Trình biên dịch luôn từ chối build trong mọi cấu hình
Đáp án đúng: C

Ứng dụng cần đọc các attribute tùy chỉnh gắn trên class lúc chạy để chọn serializer; công cụ nào phục vụ nhu cầu đó?
A. Dùng generic variance để nhận toàn bộ attribute
B. Dùng compiler directive để đọc metadata runtime
C. Dùng event handler để tìm attribute trong assembly
D. Dùng reflection đọc custom attributes trong metadata
Đáp án đúng: D
