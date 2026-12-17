Bạn sẽ định nghĩa hợp đồng ownership cho một hàm C trả về con trỏ tới vùng nhớ mới cấp phát để người gọi biết ai chịu trách nhiệm giải phóng như thế nào?
Khi một API C nhận con trỏ đến dữ liệu do bên gọi sở hữu, bạn mô tả thời hạn sử dụng và điều kiện không được giữ lại con trỏ ra sao?
Bạn phân biệt borrowed pointer, owned pointer và ownership transfer khi thiết kế các cặp hàm create, get và destroy trong thư viện C như thế nào?
Nếu một hàm nhận quyền sở hữu buffer chỉ khi thành công, bạn sẽ quy định trạng thái buffer của người gọi trong nhánh lỗi như thế nào?
Bạn thiết kế quy tắc bất biến của một struct sở hữu nhiều trường con trỏ sao cho việc giải phóng luôn an toàn cả khi khởi tạo chưa xong ra sao?
Khi API yêu cầu người gọi truyền vùng đệm cùng dung lượng, bạn sẽ thể hiện rõ đơn vị byte, kích thước cần thiết và giá trị trả về như thế nào?
Bạn so sánh API trả về con trỏ nội bộ của đối tượng với API tạo bản sao dữ liệu, xét ownership, lifetime và khả năng sửa đổi ra sao?
Trong một thư viện có nhiều allocator, bạn thiết kế cặp hàm cấp phát và giải phóng đối xứng để không lẫn allocator giữa các module như thế nào?
Bạn làm thế nào để tài liệu hóa con trỏ đầu ra có thể là NULL trong trường hợp hợp lệ, khác với NULL dùng làm tín hiệu lỗi của API?
Bạn lựa chọn quy tắc chuyển ownership của phần tử khi thêm vào container C để người gọi không vừa free sớm vừa làm rò rỉ ra sao?
Nếu cùng một vùng nhớ có hai cấu trúc dữ liệu cùng giữ con trỏ, bạn phân biệt chia sẻ không sở hữu với đồng sở hữu có cơ chế quản lý thế nào?
Bạn thiết kế hàm clone đối tượng có nhiều trường cấp phát động để bản sao độc lập với bản gốc và an toàn khi clone thất bại giữa chừng ra sao?
Trong một API C có opaque struct, bạn giải thích lợi ích của việc che layout đối tượng đối với ownership, dọn dẹp và tương thích nhị phân như thế nào?
Bạn kiểm tra thế nào để hàm destroy của một đối tượng có thể xử lý con trỏ NULL hoặc trạng thái khởi tạo một phần theo hợp đồng đã công bố?
Bạn đánh giá ưu và nhược điểm của mẫu init/deinit trên object do người gọi cấp bộ nhớ so với create/destroy trên heap như thế nào?
Khi một hàm C trả về con trỏ tới biến local trên stack, bạn giải thích lỗi lifetime và cách điều chỉnh giao diện hàm như thế nào?
Bạn phân biệt lifetime của biến automatic, static và allocated object trong C bằng những tình huống trả về con trỏ cụ thể nào?
Vì sao một con trỏ vẫn giữ địa chỉ số học cũ sau free nhưng không thể xem đó là con trỏ hợp lệ để truy cập đối tượng nữa?
Nếu một API lưu lại địa chỉ của tham số callback context, bạn phải kiểm tra điều kiện lifetime và quyền sở hữu của context đến khi nào?
Bạn phân tích tình huống buffer nằm trong một struct bị realloc làm thay đổi địa chỉ, khiến các con trỏ trỏ vào trường của struct trở nên không hợp lệ như thế nào?
Khi một dynamic array tăng dung lượng, bạn xác định các iterator, pointer tới phần tử và span cũ còn dùng được sau realloc hay không ra sao?
Bạn mô tả cách kiểm tra con trỏ one-past-the-end hợp lệ để so sánh nhưng không được dereference, trong một vòng lặp qua mảng như thế nào?
Với một con trỏ và số phần tử do bên gọi cung cấp, bạn sẽ kiểm tra các phép cộng và truy cập chỉ số để không vượt ranh giới object như thế nào?
Bạn phân biệt NULL pointer, con trỏ trỏ vào object sống và dangling pointer khi rà soát nhánh lỗi của một hàm C ra sao?
Bạn xây dựng hợp đồng cho con trỏ có thể NULL đi cùng length bằng 0 để tránh suy đoán sai rằng mọi con trỏ đều phải trỏ tới ít nhất một byte như thế nào?
Bạn phát hiện lỗi dùng sizeof(pointer) thay vì dung lượng mảng thực trong một hàm nhận tham số kiểu con trỏ như thế nào?
Bạn phân biệt số byte và số phần tử trong phép cấp phát cho mảng struct, và cách phòng sai đơn vị khi tính capacity như thế nào?
Bạn dùng size_t và ptrdiff_t trong phép tính dung lượng, khoảng cách con trỏ và giá trị âm như thế nào để tránh chuyển kiểu sai?
Khi nhân count với sizeof(element) để cấp phát mảng, bạn kiểm tra integer overflow trước phép nhân theo nguyên tắc nào?
Bạn xử lý trường hợp new_capacity lớn hơn SIZE_MAX / sizeof(element) trong hàm reserve để tránh cấp phát thiếu nhưng lại ghi vượt vùng nhớ ra sao?
Bạn đánh giá nguy cơ tràn số khi tính tổng kích thước header, payload và byte kết thúc chuỗi, và đặt kiểm tra ở bước nào?
Nếu một bộ đệm nhận dữ liệu từ file với kích thước báo bởi kiểu số có dấu, bạn kiểm soát giá trị âm trước khi chuyển thành size_t như thế nào?
Bạn giải thích khác biệt giữa kích thước logic length và dung lượng đã cấp capacity trong thiết kế vector C như thế nào?
Bạn thiết kế điều kiện bất biến capacity lớn hơn hoặc bằng length và xử lý lúc thêm phần tử vào mảng đã đầy ra sao?
Khi nhân đôi capacity để tăng mảng, bạn kiểm soát trường hợp capacity gần SIZE_MAX để không làm tràn và làm hỏng đối tượng ra sao?
Bạn phân biệt malloc, calloc và realloc về khởi tạo byte, sự tồn tại của dữ liệu cũ và các điều kiện lỗi như thế nào?
Bạn xử lý kết quả malloc trả NULL ở nhiều tầng hàm sao cho không dereference và không để rò các tài nguyên đã cấp trước đó như thế nào?
Bạn giải thích vì sao việc dùng trực tiếp p = realloc(p, new_size) có thể làm mất con trỏ gốc nếu cấp phát thất bại như thế nào?
Bạn thiết kế cập nhật con trỏ qua biến tạm sau realloc để giữ nguyên trạng thái cũ khi không thể mở rộng buffer ra sao?
Khi realloc thành công và di chuyển vùng nhớ, bạn kiểm tra các con trỏ alias trỏ vào vùng cũ và kế hoạch cập nhật chúng như thế nào?
Bạn quy định ra sao cho trường hợp yêu cầu cấp phát kích thước 0, xét tính di động của C và tránh phụ thuộc hành vi realloc(ptr, 0)?
Khi một hàm cấp phát thành công nhưng bước đọc dữ liệu sau đó lỗi, bạn tổ chức đường rollback để không trả về object chưa hợp lệ như thế nào?
Bạn viết kế hoạch dọn dẹp cho một hàm tạo graph gồm nhiều node và edge cấp phát theo thứ tự, khi thất bại ở node thứ k ra sao?
Bạn thiết kế mẫu cleanup label và goto trong C để tập trung giải phóng nhiều tài nguyên mà không lặp mã ở mọi nhánh lỗi như thế nào?
Khi dùng goto cleanup với nhiều con trỏ và handle, bạn khởi tạo giá trị ban đầu và thứ tự hủy để tránh double free hoặc dùng handle chưa mở ra sao?
Bạn mô tả cách giải phóng tài nguyên theo thứ tự ngược với khi sở hữu chúng, đặc biệt khi đối tượng con tham chiếu đối tượng cha như thế nào?
Khi một hàm khởi tạo ba mảng và một mutex, bước thứ tư thất bại, bạn quyết định những thành phần nào cần hủy trước khi trả lỗi ra sao?
Bạn tổ chức cơ chế commit trạng thái cuối cùng sau khi toàn bộ cấp phát phụ thành công để tránh làm hỏng cấu trúc hiện tại như thế nào?
Bạn so sánh chiến lược xây dựng object tạm rồi swap khi thành công với sửa trực tiếp object cũ trong một hàm parse dữ liệu phức tạp như thế nào?
Bạn đánh giá khả năng giữ strong failure guarantee cho một hàm append động nếu cả mở rộng bộ nhớ và copy phần tử đều có thể thất bại như thế nào?
Bạn kiểm tra API có trả error code nhất quán và không che mất lỗi gốc trong khi dọn dẹp các tài nguyên còn lại ra sao?
Bạn thiết kế hàm free cho danh sách liên kết đơn sao cho không truy cập node sau khi giải phóng và không làm mất node kế tiếp như thế nào?
Nếu một hàm delete phần tử khỏi mảng trỏ tới heap object, bạn xác định thứ tự free object, dịch mảng và cập nhật length thế nào?
Bạn điều tra hiện tượng double free khi hai đường xử lý lỗi cùng giải phóng buffer được chuyển quyền sở hữu một lần như thế nào?
Bạn chọn cách đưa con trỏ về NULL sau free trong phạm vi nào để giảm nguy cơ dùng lại, và vì sao việc này không làm mất dangling alias khác?
Bạn phân biệt memory leak với memory still reachable ở cuối tiến trình và điều tra nguồn gốc ownership của vùng nhớ như thế nào?
Bạn điều tra lỗi use-after-free chỉ xuất hiện khi callback bất đồng bộ chạy sau khi owner đã bị destroy như thế nào?
Khi một thư viện giữ con trỏ do bên gọi cung cấp cho thao tác bất đồng bộ, bạn thiết kế hợp đồng pinning hoặc sao chép buffer như thế nào?
Bạn xác định vấn đề lifetime của string literal, char array trên stack và chuỗi cấp phát động khi một struct lưu con trỏ tên như thế nào?
Bạn giải thích yêu cầu byte NUL kết thúc chuỗi C và cách cấp phát đủ dung lượng khi nối hai chuỗi có kiểm tra overflow ra sao?
Bạn thiết kế hàm copy chuỗi vào buffer do người gọi cung cấp để xử lý trường hợp thiếu chỗ, cắt cụt và luôn kết thúc NUL như thế nào?
Bạn rà soát việc dùng strlen trên dữ liệu nhị phân không có byte NUL và chọn hợp đồng dữ liệu con trỏ kèm length như thế nào?
Bạn phân biệt memcpy với memmove trong tình huống vùng nguồn và đích chồng lấp khi xóa phần tử khỏi buffer ra sao?
Khi sao chép một struct chứa con trỏ sở hữu bằng phép gán hoặc memcpy, bạn phân tích nguy cơ shallow copy và double free như thế nào?
Bạn tổ chức deep copy cho mảng struct có trường chuỗi động, bao gồm dọn dẹp khi cấp phát phần tử thứ n thất bại như thế nào?
Bạn đánh giá các sai lầm khi dùng memset để giả định mọi bit-zero đều là biểu diễn hợp lệ cho mọi loại con trỏ hoặc kiểu dữ liệu như thế nào?
Bạn phân biệt việc khởi tạo cấu trúc bằng {0} với ghi 0 lên toàn bộ byte qua memset theo yêu cầu ngữ nghĩa của từng kiểu như thế nào?
Bạn kiểm tra kích thước, alignment và padding của một struct gồm char, int và double trên các ABI khác nhau như thế nào?
Bạn giải thích vì sao sizeof(struct) có thể lớn hơn tổng sizeof các trường và hệ quả khi truyền struct qua file hoặc network như thế nào?
Bạn xác định và loại bỏ việc ghi trực tiếp toàn bộ struct ra giao thức mạng có padding hoặc endian phụ thuộc nền tảng ra sao?
Bạn phân biệt offsetof, sizeof và _Alignof khi thiết kế layout của một vùng nhớ có header và payload như thế nào?
Bạn kiểm tra địa chỉ trả về bởi allocator tự viết có đủ alignment cho loại object mà client yêu cầu như thế nào?
Bạn mô tả cách cấp phát vùng nhớ cho flexible array member ở cuối struct sao cho tính tổng byte không tràn và giữ đúng alignment như thế nào?
Bạn đánh giá nguy cơ truy cập sai alignment khi ép con trỏ từ buffer byte tới struct trực tiếp trên các kiến trúc nhạy căn chỉnh như thế nào?
Bạn sử dụng memcpy để đọc trường số từ buffer byte vào object hợp lệ thay vì dereference con trỏ ép kiểu có thể unaligned như thế nào?
Bạn phân tích strict aliasing và effective type trong C khi dùng hai con trỏ khác kiểu để đọc ghi cùng vùng nhớ như thế nào?
Bạn giải thích khi nào việc truy cập representation byte của object qua unsigned char pointer là phù hợp, và giới hạn của cách này như thế nào?
Bạn thiết kế cách parse header nhị phân mà không phụ thuộc struct packing không chuẩn hoặc thứ tự byte của CPU như thế nào?
Bạn xác định rủi ro khi dùng packed struct để tăng mật độ dữ liệu nhưng sau đó lấy địa chỉ trường cần alignment tự nhiên như thế nào?
Bạn điều tra lỗi buffer overflow từ phép tính offset + length khi cả hai giá trị không dấu gần SIZE_MAX như thế nào?
Bạn thiết kế phép kiểm tra range bằng điều kiện length <= capacity - offset sau khi xác thực offset để tránh overflow như thế nào?
Bạn xử lý trường hợp một subspan được yêu cầu nằm ngoài vùng chứa khi thiết kế API trả về cặp pointer và length như thế nào?
Bạn giải thích giới hạn của phép so sánh và phép trừ giữa hai con trỏ không thuộc cùng một array object trong C như thế nào?
Bạn phân tích tình huống pointer arithmetic đi ra ngoài phạm vi một array object dù địa chỉ số học vẫn nằm trong vùng cấp phát lớn như thế nào?
Bạn rà soát code có cast từ số nguyên sang con trỏ và ngược lại, xét tính di động, tính hợp lệ khi dereference và nguy cơ mất bit như thế nào?
Bạn lựa chọn kiểu const char *, char * const và const char * const trong hợp đồng API để thể hiện khả năng sửa dữ liệu và sửa biến con trỏ ra sao?
Bạn đánh giá nguy cơ một hàm nhận const pointer nhưng vẫn lưu địa chỉ để sửa dữ liệu bằng alias khác sau khi trả về như thế nào?
Bạn phân biệt restrict là cam kết tối ưu hóa về aliasing với cơ chế kiểm tra quyền sở hữu bộ nhớ trong một API xử lý mảng như thế nào?
Bạn kiểm tra trường hợp hai tham số restrict trỏ vào vùng dữ liệu chồng nhau và hậu quả đối với tính đúng đắn của thuật toán như thế nào?
Bạn xác định nguy cơ uninitialized read khi malloc cấp buffer chưa được điền hết nhưng code lại duyệt toàn bộ capacity như thế nào?
Bạn phân biệt padding byte chưa khởi tạo với các field đã hợp lệ khi so sánh struct bằng memcmp hoặc tính hash trên toàn bộ struct ra sao?
Bạn thiết kế giao thức khởi tạo rõ ràng để tránh đọc trường con trỏ rác trong struct chỉ mới được cấp phát bằng malloc như thế nào?
Khi một struct chứa cờ initialized cho tài nguyên, bạn giữ quan hệ giữa cờ và handle nhất quán như thế nào nếu bước mở tài nguyên thất bại?
Bạn phân tích trade-off giữa cấp phát từng object riêng lẻ và một vùng contiguous allocation cho danh sách hàng chục nghìn phần tử như thế nào?
Bạn thiết kế object pool với freelist để giảm malloc/free lặp lại, đồng thời xác định nguy cơ stale pointer sau khi tái sử dụng slot như thế nào?
Bạn xác định tiêu chí chọn arena allocator cho dữ liệu cùng lifetime và cách dọn toàn bộ arena mà không giải phóng từng con trỏ riêng như thế nào?
Bạn thiết kế hợp đồng API cho đối tượng nằm trong arena để client không gọi free riêng hoặc dùng object sau khi arena bị reset ra sao?
Bạn đánh giá fragmentation và overhead của nhiều allocation nhỏ so với buffer lớn trong một chương trình C chạy dài ngày như thế nào?
Bạn quyết định khi nào nên dùng stack allocation so với heap allocation cho vùng đệm lớn, xét độ sâu call stack và lifetime như thế nào?
Bạn phân tích nguy cơ trả về con trỏ tới compound literal có automatic storage duration sau khi ra khỏi block của hàm như thế nào?
Bạn kiểm tra lỗi dangling pointer khi container lưu địa chỉ phần tử của mảng cục bộ và tiếp tục dùng sau khi hàm tạo container trả về ra sao?
Bạn mô tả cách thiết kế vùng nhớ bất biến chia sẻ giữa nhiều thread và quản lý thời điểm free khi còn thread đang truy cập như thế nào?
Nếu hai thread cùng tăng reference count của một object, bạn giải thích vì sao thao tác tăng giảm phải đồng bộ và có thể cần atomic ra sao?
Bạn phân tích một hệ thống reference counting bị memory leak khi hai object sở hữu nhau theo chu kỳ và cách phá quan hệ sở hữu đó như thế nào?
Bạn xác định thời điểm dọn object khi reference count về 0 và kiểm soát race condition với thread đang giữ borrowed pointer như thế nào?
Bạn thiết kế giao thức bàn giao quyền sở hữu buffer từ producer sang consumer qua queue để tránh consumer đọc sau khi producer free như thế nào?
Bạn đánh giá khác biệt giữa data race, use-after-free và stale read khi có thao tác cập nhật con trỏ chia sẻ giữa nhiều thread C như thế nào?
Bạn phân tích vì sao volatile không thay thế atomic hoặc mutex khi nhiều thread cùng truy cập trạng thái quản lý bộ nhớ như thế nào?
Bạn xác định các điều kiện để dọn dẹp buffer chứa thông tin nhạy cảm và hạn chế compiler loại bỏ thao tác xóa dữ liệu như thế nào?
Bạn xây dựng unit test tiêm lỗi cấp phát ở mọi vị trí malloc/calloc/realloc để kiểm chứng các đường dọn dẹp và bảo toàn trạng thái ra sao?
Bạn dùng AddressSanitizer và UndefinedBehaviorSanitizer trong pipeline test để tìm out-of-bounds, use-after-free và undefined behavior như thế nào?
Bạn kết hợp công cụ phát hiện memory leak với test khởi tạo thất bại giữa chừng để xác minh không còn allocation chưa được giải phóng ra sao?
Bạn thiết kế test harness ghi nhận số allocation thành công, số free và ownership transfer để phát hiện rò rỉ trong API C phức tạp như thế nào?
Bạn xây dựng bộ test với kích thước 0, 1, cực đại, đầu vào NULL và giá trị gần SIZE_MAX để kiểm tra ranh giới cấp phát như thế nào?
Bạn kiểm chứng một hàm resize mảng vẫn giữ nội dung và con trỏ hợp lệ theo hợp đồng sau khi realloc thất bại hoặc di chuyển vùng nhớ như thế nào?
Bạn đo chi phí bộ nhớ và số lần cấp phát của dynamic array trong tải thực, đồng thời xác định ngưỡng thay đổi chiến lược tăng capacity như thế nào?
Bạn tổ chức code review cho một thư viện C có API ownership rõ ràng bằng những câu hỏi kiểm tra lifetime, lỗi từng phần, alias và cleanup nào?
Bạn giải thích cách phân biệt lỗi truy cập bộ nhớ thực với lỗi được sanitizer báo ở dòng dùng dữ liệu cuối cùng, rồi truy ngược allocation và free ra sao?
Bạn thiết kế ABI ổn định cho một thư viện C khi thay đổi layout struct nội bộ, sao cho client cũ không phụ thuộc kích thước và offset mới như thế nào?
Bạn xây dựng quy tắc kiểm tra và rollback cho hàm đọc file vào cấu trúc động khi phát hiện dữ liệu lỗi sau khi đã cấp phát nhiều phần tử như thế nào?
