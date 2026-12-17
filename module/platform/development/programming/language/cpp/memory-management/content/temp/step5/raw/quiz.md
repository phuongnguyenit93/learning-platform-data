Một hàm mở tệp rồi có thể ném ngoại lệ giữa chừng; thiết kế nào giúp đóng tệp khi rời scope mà không phải lặp mã cleanup?
A. Chỉ gọi fclose ở nhánh thành công cuối hàm
B. Chỉ gọi fclose trong catch của loại lỗi đã biết
C. Chỉ lưu FILE* vào biến global để tái sử dụng
D. Dùng RAII wrapper tự đóng tài nguyên khi hủy
Đáp án đúng: D

Constructor của một đối tượng ném ngoại lệ sau khi thành viên std::string đã được khởi tạo xong; điều gì xảy ra với thành viên đó?
A. Destructor của toàn bộ đối tượng chưa hoàn tất vẫn chạy
B. Mọi thành viên đã dựng đều bị giữ đến cuối chương trình
C. Thành viên phải được delete thủ công trong hàm gọi
D. Thành viên đã dựng xong sẽ được hủy khi tháo stack
Đáp án đúng: D

Một mutex cần được mở khóa ngay cả khi hàm xử lý ném ngoại lệ; mẫu C++ nào phù hợp với một vùng khóa theo scope?
A. Gọi lock rồi chỉ unlock ở cuối đường đi thường
B. Dùng shared_ptr trỏ tới mutex để tự mở khóa
C. Dùng std::lock_guard quản lý mutex trong scope
D. Dùng unique_ptr trỏ tới mutex mà không deleter
Đáp án đúng: C

Một tài nguyên chỉ có đúng một chủ sở hữu và cần tự giải phóng khi chủ sở hữu hủy; loại con trỏ nào thể hiện hợp đồng đó?
A. Dùng std::shared_ptr để cho phép nhiều chủ cùng lúc
B. Dùng std::unique_ptr để biểu diễn sở hữu độc quyền
C. Dùng std::weak_ptr để luôn sở hữu vùng nhớ
D. Dùng con trỏ T* thô với quyền sở hữu ngầm
Đáp án đúng: B

Một hàm nhận std::unique_ptr<Widget> theo giá trị để nhận quyền sở hữu từ biến owner; cách truyền nào đúng?
A. Gọi hàm với owner để sao chép con trỏ độc quyền
B. Gọi hàm với owner.get() để chuyển toàn bộ quyền sở hữu
C. Gọi hàm với std::move(owner) để chuyển quyền sở hữu
D. Gọi hàm với &owner để tự tạo bản sao độc quyền
Đáp án đúng: C

Vì sao đoạn mã sao chép std::unique_ptr<int> a sang std::unique_ptr<int> b bằng b = a bị từ chối biên dịch?
A. std::unique_ptr không cho sao chép quyền sở hữu
B. std::unique_ptr chỉ có toán tử gán với kiểu const
C. std::unique_ptr không thể giữ giá trị kiểu int
D. std::unique_ptr chỉ hỗ trợ cấp phát mảng động
Đáp án đúng: A

Một std::unique_ptr cần quản lý FILE* được tạo bằng fopen; lựa chọn nào bảo đảm đóng đúng API thư viện C?
A. Cung cấp custom deleter gọi fclose trên FILE*
B. Dùng default_delete<FILE> để gọi fclose mặc định
C. Dùng std::free trên FILE* khi giải phóng
D. Dùng delete[] trên FILE* khi giải phóng
Đáp án đúng: A

Sau khi gọi raw = owner.release() với owner là std::unique_ptr, điều nào đúng về đối tượng mà raw đang trỏ tới?
A. owner xóa đối tượng rồi trả con trỏ đã treo
B. owner bỏ sở hữu, đối tượng chưa bị xóa
C. owner và raw cùng chia sẻ quyền sở hữu tự động
D. owner vẫn tự xóa đối tượng khi hết vòng đời
Đáp án đúng: B

Khi gọi owner.reset(new Widget) với owner đang sở hữu một Widget khác, điều gì xảy ra theo ngữ nghĩa unique_ptr?
A. Widget cũ vẫn sống cùng Widget mới đến cuối scope
B. Widget mới bị bỏ qua vì owner đã có tài nguyên
C. Widget cũ tự trở thành đối tượng được chia sẻ
D. Widget cũ bị xóa rồi owner quản lý Widget mới
Đáp án đúng: D

Muốn quản lý một mảng int có độ dài n xác định lúc chạy bằng std::unique_ptr và truy cập qua chỉ số; lời gọi nào phù hợp?
A. Dùng std::make_unique<int>(n) cho mảng động
B. Dùng std::make_shared<int[]>(n) để giữ độc quyền
C. Dùng std::make_unique<int[]>(n) cho mảng động
D. Dùng std::unique_ptr<int>(new int[n]) với delete đơn
Đáp án đúng: C

Đội muốn tạo đối tượng T sở hữu chung và giảm số lần cấp phát thường gặp của T cùng control block; nên ưu tiên lời gọi nào?
A. Dùng std::make_shared<T>(args...) tạo shared owner
B. Dùng std::shared_ptr<T>(new T(args...)) để luôn gộp
C. Dùng std::make_unique<T>(args...) rồi tạo các bản sao
D. Dùng std::weak_ptr<T>(new T(args...)) để gộp vùng
Đáp án đúng: A

Khi sao chép std::shared_ptr<Node> a sang b bằng b = a, giả sử b chưa giữ tài nguyên nào, hệ quả nào đúng?
A. a và b cùng sở hữu Node, strong count tăng thêm
B. a mất quyền sở hữu Node, b giữ riêng Node
C. Node được deep-copy thành hai đối tượng khác nhau
D. a biến thành weak_ptr để tránh vòng sở hữu
Đáp án đúng: A

Hai đối tượng Parent và Child đều chứa std::shared_ptr trỏ về nhau, khiến destructor không được gọi khi hết scope; cách sửa nào đúng ý định?
A. Thay cả hai cạnh bằng std::shared_ptr mới
B. Đưa cả hai shared_ptr sang biến static dài hạn
C. Thay cạnh quan sát ngược bằng std::weak_ptr
D. Thêm std::move cho cả hai cạnh sở hữu vòng
Đáp án đúng: C

Một std::weak_ptr<Item> observer có thể đã hết hạn; cách lấy quyền sở hữu tạm thời để truy cập Item an toàn là gì?
A. Gọi observer.get() rồi dereference khi cần
B. Gọi observer.lock() và kiểm shared_ptr kết quả
C. Gọi observer.release() rồi giữ T* thô
D. Gọi observer.reset(new Item) để hồi sinh đối tượng
Đáp án đúng: B

Sau khi shared_ptr cuối cùng sở hữu đối tượng T bị hủy, nhưng vẫn còn weak_ptr quan sát nó; nhận định nào đúng?
A. Đối tượng T sống tới khi weak_ptr cuối cùng biến mất
B. Đối tượng T chuyển sang sở hữu độc quyền của weak_ptr
C. Đối tượng T tự được tạo lại khi gọi expired()
D. Đối tượng T đã bị hủy, weak_ptr không giữ T sống
Đáp án đúng: D

Một đối tượng T* raw vừa tạo bằng new được đưa vào hai std::shared_ptr riêng biệt bằng constructor từ raw; nguy cơ chính là gì?
A. Hai shared_ptr sẽ tự tìm được cùng control block
B. Raw pointer tự chuyển sang weak_ptr sau constructor
C. Mỗi shared_ptr giữ một bản sao T được cấp phát riêng
D. Hai control block độc lập có thể cùng delete một T
Đáp án đúng: D

Một đối tượng muốn gọi shared_from_this() trong phương thức thành viên để trả shared_ptr đến chính nó; điều kiện nào là quan trọng?
A. Chỉ cần đối tượng được tạo trên stack rồi gọi phương thức
B. Chỉ cần phương thức có con trỏ this khác NULL
C. Kế thừa enable_shared_from_this và có shared owner
D. Chỉ cần tạo shared_ptr mới trực tiếp từ this
Đáp án đúng: C

Bạn muốn một std::shared_ptr trỏ vào trường con của đối tượng cha nhưng vẫn giữ cha sống; cơ chế nào phù hợp?
A. Tạo shared_ptr mới trực tiếp từ địa chỉ trường con
B. Dùng aliasing constructor chia sẻ control block của cha
C. Dùng weak_ptr cho trường con để giữ cha sống
D. Dùng unique_ptr cho trường con đã thuộc cha
Đáp án đúng: B

Hai thread giữ các bản sao shared_ptr riêng cùng trỏ tới một đối tượng có biến đếm thường; nhận định nào chính xác?
A. Mọi thao tác trên đối tượng được shared_ptr khóa tự động
B. Chỉ bản sao shared_ptr ở thread đầu được truy cập
C. Đối tượng tự biến thành immutable khi có nhiều chủ
D. Đếm sở hữu an toàn, truy cập biến đếm vẫn cần đồng bộ
Đáp án đúng: D

Một class Base có phương thức ảo và thường bị delete qua Base* trỏ tới Derived; thay đổi nào bảo đảm destructor Derived được gọi?
A. Khai báo constructor của Base là virtual
B. Khai báo destructor của Base là virtual
C. Khai báo destructor của Derived là static
D. Khai báo operator delete của Base là const
Đáp án đúng: B

Một lớp sử dụng std::vector và std::string làm thành viên, không tự quản tài nguyên thô; lựa chọn thiết kế nào bám Rule of Zero?
A. Luôn tự viết destructor gọi delete cho từng thành viên
B. Luôn tự viết copy constructor dùng memcpy cho lớp
C. Luôn khai báo move constructor rồi cấm mọi copy
D. Để compiler quản lý copy/move/destructor mặc định
Đáp án đúng: D

Một lớp tự sở hữu raw buffer và tự viết destructor giải phóng; vì sao cần rà Rule of Five khi thêm copy và move?
A. Copy/move mặc định luôn tự deep-copy vùng nhớ raw buffer
B. Destructor tự động ngăn được mọi bản copy sai
C. Copy mặc định dễ trùng sở hữu và gây double-free
D. Khai báo destructor khiến buffer tự thành shared_ptr
Đáp án đúng: C

Lớp Image tự cấp phát pixel bằng new[]; copy constructor muốn hai ảnh sửa độc lập, phải xử lý vùng nhớ ra sao?
A. Cấp phát buffer mới rồi sao chép pixel
B. Chỉ sao chép giá trị con trỏ vùng pixel
C. Chỉ tăng bộ đếm tham chiếu chưa tồn tại
D. Chỉ dùng std::move để thay hành vi copy
Đáp án đúng: A

Trong biểu thức std::move(obj), vai trò trực tiếp của std::move đối với obj là gì?
A. Tự cấp phát vùng mới rồi sao chép tài nguyên obj
B. Ép obj thành rvalue để hàm move được chọn
C. Tự gọi destructor obj ngay tại biểu thức move
D. Bảo đảm obj trở thành đối tượng rỗng với mọi kiểu
Đáp án đúng: B

Move constructor của lớp sở hữu raw pointer ptr cần tránh double-free sau khi chuyển cho đối tượng mới; cách xử lý nào phù hợp?
A. Nhận ptr rồi đặt ptr nguồn về nullptr
B. Sao chép ptr nhưng giữ nguyên cả hai chủ sở hữu
C. Gọi delete ptr nguồn trước khi gán vào đích
D. Chuyển ptr rồi giữ destructor nguồn xóa tiếp
Đáp án đúng: A

Một std::vector<T> phải tăng capacity, T có cả copy và move constructor; vì sao khai báo move là noexcept có thể hữu ích?
A. Vector sẽ không bao giờ cần tái cấp phát bộ nhớ nữa
B. Vector có thể chọn move khi tái cấp phát an toàn
C. Vector bắt buộc bỏ copy constructor của mọi T
D. Vector sẽ luôn dùng memcpy thay move constructor
Đáp án đúng: B

Một std::string s được chuyển bằng std::string t = std::move(s); có thể dựa vào điều gì về s sau đó?
A. s còn hợp lệ, nhưng nội dung không được bảo đảm
B. s chắc chắn giữ nguyên toàn bộ ký tự ban đầu
C. s chắc chắn trở thành chuỗi rỗng theo chuẩn
D. s bị hủy tự động ngay sau khi phép move hoàn tất
Đáp án đúng: A

Một toán tử gán tài nguyên cần giữ đối tượng đích không đổi nếu bước cấp phát bản sao ném ngoại lệ; cách tiếp cận nào phù hợp?
A. Xóa buffer hiện tại trước khi cấp phát bản sao
B. Dùng copy-and-swap với bản sao tạm trước
C. Gán raw pointer trước rồi thử sao chép dữ liệu
D. Bỏ kiểm tra ngoại lệ trong phép cấp phát mới
Đáp án đúng: B

Một destructor tự ném ngoại lệ khi stack đang unwinding do một ngoại lệ khác; hậu quả thường gặp trong C++ là gì?
A. Runtime tự bỏ ngoại lệ mới rồi tiếp tục bình thường
B. Compiler tự chuyển ngoại lệ mới thành mã lỗi
C. Destructor tự động thử lại sau khi hàm catch chạy
D. std::terminate được gọi khi destructor ném tiếp
Đáp án đúng: D

Một mảng đối tượng được cấp phát bằng new Widget[n]; cách giải phóng chuẩn nào phải dùng cho chính vùng cấp phát đó?
A. Dùng delete để hủy và giải phóng cả mảng
B. Dùng free để giải phóng các đối tượng C++
C. Dùng std::destroy_at lên đúng con trỏ đầu
D. Dùng delete[] để giải phóng mảng new[]
Đáp án đúng: D

Một đối tượng C++ được tạo bằng new T nhưng đoạn xử lý lại gọi std::free trên con trỏ đó; lỗi cốt lõi nào xuất hiện?
A. free tự gọi destructor và tương đương delete
B. new luôn trả vùng cấp phát tương thích malloc
C. Dùng free cho vùng new gây hành vi không xác định
D. Đây chỉ là vấn đề tốc độ, không liên quan đúng sai
Đáp án đúng: C

Khi dùng placement new để dựng T trong vùng lưu trữ chưa chứa đối tượng T, nguyên tắc dọn dẹp nào phải nhớ?
A. Dùng delete trực tiếp trên mọi con trỏ trả về placement new
B. Cho rằng placement new tự cấp phát vùng heap riêng
C. Chỉ free vùng lưu trữ là đủ gọi destructor T
D. Quản lý riêng thời gian sống T và vùng lưu trữ
Đáp án đúng: D

Một std::vector<int> được push_back làm tăng capacity; con trỏ giữ tới phần tử cũ trước đó có thể gặp điều gì?
A. Con trỏ cũ mất hiệu lực nếu vector cấp phát lại
B. Con trỏ phần tử cũ luôn được cập nhật tự động
C. Con trỏ phần tử cũ luôn hợp lệ vì số phần tử tăng
D. Con trỏ phần tử cũ tự trở thành shared_ptr
Đáp án đúng: A

Sau khi xóa phần tử giữa std::vector bằng erase, vùng iterator nào không còn được dùng như trước?
A. Iterator từ điểm xóa đến hết vector mất hiệu lực
B. Chỉ iterator tới phần tử đầu tiên của vector
C. Chỉ iterator tới phần tử trước vị trí xóa
D. Không có iterator nào bị ảnh hưởng sau erase
Đáp án đúng: A

Hàm const std::string& name() tạo std::string local rồi trả về local; nguy cơ nào xảy ra khi người gọi sử dụng kết quả?
A. Reference giữ local sống đến khi người gọi xong
B. Reference tự tạo bản sao chuỗi vào bộ nhớ heap
C. Reference treo khi biến local đã hết vòng đời
D. Reference chỉ trở nên vô hiệu khi tên được sửa
Đáp án đúng: C

Một std::string_view được tạo từ std::string tạm rồi lưu lâu hơn biểu thức tạo chuỗi; vấn đề nào có thể xuất hiện?
A. View tự sao chép và sở hữu dữ liệu chuỗi
B. View vẫn trỏ vào dữ liệu chuỗi tạm đã bị hủy
C. View kéo dài vòng đời chuỗi qua reference count
D. View tự đổi sang dữ liệu của std::string khác
Đáp án đúng: B

Một std::span<int> đang trỏ vào vùng dữ liệu của std::vector, sau đó vector tăng capacity; điều gì cần xem xét?
A. Span tự yêu cầu vector giữ nguyên vùng nhớ cũ
B. Span có thể treo sau khi vector cấp phát lại
C. Span cập nhật địa chỉ sau khi vector cấp phát
D. Span tự tạo bản sao phần tử trước khi vector đổi
Đáp án đúng: B

Một lambda bắt tham chiếu tới biến cục bộ rồi được gửi vào hàng đợi chạy sau khi hàm kết thúc; nguy cơ vòng đời nào đáng chú ý?
A. Lambda tự kéo dài vòng đời mọi biến được bắt
B. Lambda bắt tham chiếu sẽ deep-copy khi thực thi
C. Lambda có thể giữ tham chiếu treo đến biến local
D. Lambda tự kiểm tra pointer trước khi truy cập
Đáp án đúng: C

Chương trình C++ có lỗi truy cập vùng nhớ đã free và ghi vượt biên heap; công cụ nào giúp phát hiện hai lỗi này khi chạy test?
A. Dùng LeakSanitizer chỉ để bắt mọi ghi vượt biên
B. Dùng clang-format để phát hiện truy cập đã free
C. Dùng AddressSanitizer cho UAF và heap overflow
D. Dùng linker map để phát hiện mọi lỗi heap
Đáp án đúng: C

Sau nhiều lần mở màn hình, bộ nhớ tiến trình tăng và các đối tượng không được giải phóng; công cụ nào thích hợp để tìm rò rỉ cấp phát?
A. Dùng LeakSanitizer hoặc Valgrind rà rò rỉ heap
B. Dùng ThreadSanitizer để thống kê mọi allocation leak
C. Dùng include-what-you-use để phát hiện heap leak
D. Dùng compiler preprocess để đo đối tượng còn sống
Đáp án đúng: A
