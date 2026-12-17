Bạn mô tả các giai đoạn từ tiền xử lý, biên dịch, tạo mã đối tượng đến liên kết một chương trình C++ nhiều tệp như thế nào?
Một chương trình biên dịch được từng tệp nguồn nhưng liên kết thất bại vì thiếu định nghĩa hàm, bạn chẩn đoán ranh giới giữa lỗi biên dịch và lỗi linker ra sao?
Bạn so sánh vai trò của trình biên dịch C++ và thư viện chuẩn khi tạo chương trình có dùng std::string và std::cout như thế nào?
Bạn xác định chuẩn ngôn ngữ, mức cảnh báo và cấu hình tối ưu trong lệnh build để nhiều thành viên nhận kết quả nhất quán ra sao?
Khi phân biệt mã C++ với mã C trong một dự án hỗn hợp, bạn giải thích khác biệt về name mangling và quy ước extern "C" như thế nào?
Một header khai báo hàm được đưa vào nhiều translation unit, bạn giải thích vì sao khai báo không giống định nghĩa và ảnh hưởng của ODR ra sao?
Bạn sử dụng namespace để tránh đụng độ tên giữa các thư viện và hạn chế tác động của using namespace trong header như thế nào?
Khi đặt cùng một tên biến ở phạm vi toàn cục, hàm và block lồng nhau, bạn phân tích quy tắc name lookup và shadowing như thế nào?
Bạn phân biệt vòng đời đối tượng, phạm vi nhìn thấy tên và linkage trong các ví dụ biến local, static local và global như thế nào?
Một chương trình cần hằng số thời gian biên dịch làm kích thước mảng, bạn lựa chọn const và constexpr theo điều kiện nào?
Bạn phân biệt khai báo auto với suy diễn kiểu có giữ const và reference trong những biểu thức khởi tạo khác nhau như thế nào?
Khi biểu thức chứa kiểu signed và unsigned, bạn phân tích usual arithmetic conversions và nguy cơ so sánh sai với số âm ra sao?
Bạn kiểm tra khả năng biểu diễn của kiểu int, long và long long trên nhiều nền tảng mà không giả định độ rộng cố định như thế nào?
Một ứng dụng cần biểu diễn cờ trạng thái bằng enum class, bạn giải thích lợi ích về phạm vi tên và chuyển đổi kiểu so với enum truyền thống ra sao?
Bạn xác định thời điểm nên dùng std::size_t cho kích thước vùng nhớ và cách tránh phép trừ hai kích thước gây underflow như thế nào?
Một số nguyên lớn được ép sang kiểu hẹp hơn rồi dùng làm chỉ số mảng, bạn tổ chức kiểm tra miền và chuyển kiểu an toàn ra sao?
Bạn giải thích khác biệt giữa khởi tạo bằng dấu ngoặc nhọn và dấu ngoặc tròn, đặc biệt đối với narrowing conversions, như thế nào?
Một constructor có cả overload nhận initializer_list và overload nhận số lượng phần tử, bạn dự đoán quy tắc chọn hàm khi khởi tạo bằng dấu ngoặc nhọn ra sao?
Bạn phân biệt 0, nullptr và NULL trong biểu thức gọi overload nhận con trỏ hoặc số nguyên để tránh chọn hàm bất ngờ như thế nào?
Một biến bool nhận kết quả chuyển đổi từ con trỏ hoặc số nguyên, bạn giải thích cách biểu diễn điều kiện rõ ràng và tránh logic mập mờ ra sao?
Bạn giải thích thứ tự ưu tiên của toán tử khác với thứ tự đánh giá toán hạng và dùng dấu ngoặc để tăng tính đọc hiểu như thế nào?
Một biểu thức sửa cùng một biến nhiều lần không có sequencing phù hợp, bạn phân tích nguy cơ undefined behavior và cách viết lại ra sao?
Bạn phân biệt short-circuit evaluation của && và || với phép toán bitwise & và | trong biểu thức có side effect như thế nào?
Bạn lựa chọn toán tử điều kiện ba ngôi so với if khi hai nhánh có kiểu khác nhau hoặc thực hiện side effect như thế nào?
Một chương trình dùng phép dịch bit trên giá trị âm hoặc dịch quá độ rộng, bạn chỉ ra những tiền điều kiện cần kiểm tra ra sao?
Bạn phân biệt logic bit mask với số học nguyên có dấu khi triển khai thao tác cờ trạng thái như thế nào?
Bạn giải thích vì sao tràn số nguyên có dấu là undefined behavior trong khi số nguyên không dấu có phép toán modulo theo độ rộng như thế nào?
Một bộ đếm độ dài có thể tăng gần giới hạn kiểu số, bạn thiết kế bước kiểm tra trước phép cộng hoặc nhân như thế nào?
Bạn phân tích kết quả chia nguyên và số dư đối với số âm, đồng thời giải thích vì sao chia cho 0 là lỗi nghiêm trọng ra sao?
Một chương trình tính trung bình của hai số nguyên lớn, bạn thiết kế phép tính tránh overflow trung gian như thế nào?
Bạn sử dụng switch để phân loại trạng thái bằng enum class và xác định cách bảo đảm không bỏ sót nhánh mới khi mở rộng enum ra sao?
Một vòng for duyệt container đồng thời xóa phần tử, bạn giải thích vì sao iterator có thể bị vô hiệu và cách tổ chức vòng lặp an toàn như thế nào?
Bạn phân biệt break, continue và return khi xử lý vòng lặp lồng nhau và tài nguyên được quản lý tự động như thế nào?
Một hàm có nhiều nhánh return, bạn giải thích vì sao destructor của đối tượng tự động vẫn được gọi và ảnh hưởng đến dọn dẹp tài nguyên ra sao?
Bạn lựa chọn vòng range-based for theo value, const reference hoặc mutable reference tùy kích thước phần tử và nhu cầu sửa dữ liệu như thế nào?
Một lambda trong vòng lặp bất đồng bộ bắt biến local bằng reference, bạn đánh giá vòng đời biến và lựa chọn capture phù hợp như thế nào?
Bạn phân tích khác biệt giữa capture [=], [&] và capture liệt kê rõ trong lambda có thay đổi trạng thái bên ngoài như thế nào?
Một lambda mutable thay đổi bản sao đã capture theo value, bạn giải thích vì sao biến nguồn bên ngoài không đổi ra sao?
Bạn xây dựng điều kiện thoát vòng lặp đọc luồng dữ liệu dựa trên kết quả thao tác thay vì dự đoán trước trạng thái EOF như thế nào?
Bạn sử dụng assert để diễn đạt bất biến nội bộ mà không dựa vào việc biểu thức assert luôn được thực thi trong bản release như thế nào?
Bạn phân biệt khai báo T* p và T& r về khởi tạo, khả năng rỗng và thay đổi đối tượng được tham chiếu ra sao?
Một hàm nhận const T& thay vì T theo value, bạn phân tích chi phí sao chép, lifetime và nhu cầu giữ đối số trong hàm như thế nào?
Bạn xác định khi nào truyền tham số bằng value giúp đơn giản hóa quyền sở hữu hơn truyền bằng con trỏ hoặc reference như thế nào?
Một hàm nhận T* để cho phép đối số vắng mặt, bạn thiết kế tiền điều kiện kiểm tra nullptr và ràng buộc quyền truy cập như thế nào?
Bạn phân biệt con trỏ const T*, T* const và const T* const bằng những phép gán hợp lệ hoặc không hợp lệ như thế nào?
Một reference được gán biểu thức khác sau khi khởi tạo, bạn giải thích vì sao đó là phép gán cho đối tượng đích chứ không phải đổi tham chiếu như thế nào?
Bạn sử dụng std::addressof hoặc toán tử lấy địa chỉ để phân tích những trường hợp lớp nạp chồng operator& ra sao?
Khi một con trỏ trỏ vào phần tử của mảng, bạn giải thích quy tắc pointer arithmetic và giới hạn vị trí one-past-the-end như thế nào?
Một hàm trả con trỏ đến biến local tự động, bạn phân tích thời điểm đối tượng hết lifetime và cách sửa kiểu trả về như thế nào?
Bạn phân biệt mảng C tích hợp sẵn với std::array về kích thước cố định, khả năng sao chép và truyền qua hàm như thế nào?
Một hàm nhận tham số dạng T arr[] nhưng dùng sizeof để tìm số phần tử, bạn giải thích sự suy biến thành con trỏ và cách truyền kích thước ra sao?
Bạn phân tích cách tham số reference đến mảng có thể giữ thông tin kích thước trong kiểu, khác với tham số con trỏ như thế nào?
Một chương trình đọc quá cuối mảng bằng chỉ số không hợp lệ, bạn đánh giá hậu quả của undefined behavior so với ngoại lệ kiểm tra bounds của container ra sao?
Bạn so sánh std::vector::operator[] và std::vector::at khi cần truy cập theo chỉ số từ đầu vào không tin cậy như thế nào?
Một đoạn mã giữ con trỏ đến phần tử std::vector rồi push_back làm vector tăng capacity, bạn phân tích rủi ro invalidation như thế nào?
Bạn phân biệt reserve và resize của std::vector bằng số phần tử thực có và dung lượng có thể chứa thêm ra sao?
Một chương trình giữ std::string_view trỏ vào chuỗi tạm được tạo trong biểu thức, bạn kiểm tra lifetime của dữ liệu nền như thế nào?
Bạn so sánh std::string với chuỗi ký tự C về lưu trữ, byte kết thúc và quyền quản lý dung lượng như thế nào?
Một hàm dùng c_str() rồi lưu con trỏ qua thao tác sửa std::string, bạn giải thích khi nào con trỏ có thể không còn hợp lệ như thế nào?
Bạn lựa chọn std::string_view để tránh sao chép dữ liệu đầu vào và xác định giới hạn khi cần lưu view lâu hơn đối tượng nguồn như thế nào?
Khi cần lưu nhiều đối tượng có kích thước biết lúc chạy, bạn giải thích khác biệt giữa cấp phát động trực tiếp và dùng std::vector như thế nào?
Bạn phân tích vì sao new[] phải đi với delete[] và new phải đi với delete khi quản lý bộ nhớ bằng tay như thế nào?
Một chương trình gọi delete trên con trỏ không được tạo bởi new thích hợp, bạn xác định sai phạm về quyền sở hữu và cách thiết kế thay thế ra sao?
Bạn giải thích trường hợp new ném std::bad_alloc và điều gì khác đi khi dùng dạng nothrow với kết quả nullptr như thế nào?
Bạn so sánh biến local, đối tượng được tạo bằng new và đối tượng static theo thời điểm xây dựng và hủy như thế nào?
Một con trỏ raw được trả từ hàm tạo tài nguyên nhưng không rõ ai hủy, bạn thiết kế hợp đồng ownership tránh double delete và leak ra sao?
Bạn giải thích sự khác nhau giữa lvalue, xvalue và prvalue qua kết quả trả về hàm và phép chuyển đổi giá trị như thế nào?
Bạn phân tích cách std::move tạo rvalue reference expression và vì sao nó không tự thực hiện việc di chuyển dữ liệu như thế nào?
Một hàm có overload nhận const T& và T&&, bạn giải thích nguyên tắc lựa chọn overload cho biến có tên và giá trị tạm như thế nào?
Bạn phân biệt copy construction với copy assignment khi đối tượng được tạo mới hoặc đã tồn tại như thế nào?
Một lớp sở hữu vùng nhớ bằng con trỏ raw và để trình biên dịch sinh copy constructor mặc định, bạn phân tích nguy cơ sao chép nông như thế nào?
Bạn mô tả Rule of Three, Rule of Five và Rule of Zero qua quyết định viết destructor và các hàm copy/move như thế nào?
Một lớp đã tự khai báo destructor nhưng muốn tận dụng move mặc định, bạn phân tích ảnh hưởng đến special member functions và cách khai báo tường minh ra sao?
Bạn xác định các tình huống mà copy elision giúp trả object theo value hiệu quả, đồng thời tránh phụ thuộc vào việc tự gọi move một cách không cần thiết như thế nào?
Một hàm trả về reference đến một biến local được khởi tạo bên trong, bạn xác định cách thay API để không tạo dangling reference ra sao?
Bạn so sánh std::unique_ptr và std::shared_ptr về quyền sở hữu, chi phí và điều kiện chọn cho một đối tượng tài nguyên như thế nào?
Một đồ thị đối tượng có hai shared_ptr giữ lẫn nhau, bạn phân tích vì sao reference cycle gây leak và cách dùng weak_ptr ra sao?
Bạn phân biệt get, release và reset của std::unique_ptr khi giao tiếp với API C có quy ước cấp phát và giải phóng riêng như thế nào?
Một đối tượng unique_ptr được truyền vào hàm nhận theo value, bạn giải thích cách thể hiện chuyển ownership tại điểm gọi như thế nào?
Bạn lựa chọn RAII để bảo đảm tài nguyên file, mutex hoặc socket được giải phóng khi hàm return sớm hoặc ném exception như thế nào?
Một đối tượng quản lý file bị sao chép ngoài ý muốn, bạn thiết kế copy/move policy để tránh đóng cùng file handle nhiều lần ra sao?
Bạn phân biệt destructor và hàm close() có thể báo lỗi khi tài nguyên cần được đóng nhưng thao tác đóng có thể thất bại như thế nào?
Một destructor ném exception trong lúc stack unwinding vì exception khác, bạn phân tích hệ quả và quy tắc thiết kế destructor an toàn ra sao?
Bạn lựa chọn initializer list thay vì gán trong thân constructor khi khởi tạo member const, reference và object member ra sao?
Một lớp có các member được khai báo theo thứ tự khác với thứ tự ghi trong initializer list, bạn giải thích thứ tự khởi tạo thực tế và cảnh báo liên quan như thế nào?
Một constructor có thể nhận một đối số và gây implicit conversion ngoài ý muốn, bạn giải thích khi nào dùng explicit như thế nào?
Bạn phân tích tác dụng của delegating constructor khi nhiều cách tạo object cần chia sẻ kiểm tra bất biến ra sao?
Một constructor phát sinh exception sau khi vài member đã xây dựng, bạn mô tả những destructor nào được gọi và phần nào không được gọi như thế nào?
Bạn thiết kế một lớp bất biến sử dụng private members, getter const và constructor validation để đảm bảo trạng thái hợp lệ ra sao?
Bạn phân biệt public, protected và private cho các member khi thiết kế API hướng đối tượng có thể mở rộng như thế nào?
Một class cần cho một hàm hỗ trợ đọc dữ liệu private mà không công khai toàn bộ API, bạn đánh giá khi nào nên dùng friend như thế nào?
Bạn giải thích sự khác biệt mặc định về quyền truy cập và kiểu kế thừa giữa class và struct trong C++ như thế nào?
Một member function cần đọc nhưng không thay đổi trạng thái quan sát được của object, bạn áp dụng const correctness như thế nào?
Bạn phân tích vai trò của mutable cho cache nội bộ và trách nhiệm đồng bộ khi getter const có thể được nhiều thread gọi như thế nào?
Một getter trả non-const reference đến dữ liệu private làm bên gọi phá vỡ bất biến, bạn điều chỉnh giao diện truy cập như thế nào?
Một method được overload theo const qualifier, bạn giải thích cách chọn phiên bản khi gọi qua object const hoặc non-const như thế nào?
Bạn phân biệt this pointer trong member function với con trỏ tới một object khác và quy tắc không gọi member không tĩnh trên null object như thế nào?
Một static data member được chia sẻ giữa các instance, bạn xác định chỗ định nghĩa và cách tránh lỗi multiple definition trong nhiều translation unit như thế nào?
Bạn phân tích cách inline static data member hoặc constexpr static member giúp tổ chức dữ liệu lớp ở C++ hiện đại như thế nào?
Khi cần so sánh hai object theo giá trị, bạn lựa chọn operator== và chính sách so sánh các member có ý nghĩa như thế nào?
Một operator+ được overload nhưng âm thầm sửa toán hạng bên trái, bạn giải thích vấn đề kỳ vọng về value semantics và cách viết lại ra sao?
Bạn phân tích ý nghĩa của prefix ++ và postfix ++ khi tự định nghĩa operator cho một bộ đếm có bất biến như thế nào?
Một lớp làm việc với stream cần overload operator<<, bạn tổ chức hàm ngoài lớp và kiểu trả về để hỗ trợ nối lệnh xuất như thế nào?
Bạn lựa chọn std::optional cho giá trị có thể vắng mặt và phân biệt với con trỏ owning hoặc mã lỗi dạng sentinel như thế nào?
Một class lưu vector đối tượng và cho phép cập nhật qua method, bạn xác định cách giữ class invariant khi thao tác chèn phần tử có thể ném exception ra sao?
Bạn phân tích khác biệt giữa aggregation, composition và inheritance khi mô hình hóa đối tượng có quan hệ chứa nhau như thế nào?
Một lớp Engine được dùng bên trong Car mà không cần Car thay thế Engine bằng lớp con, bạn giải thích vì sao composition có thể phù hợp hơn inheritance như thế nào?
Bạn thiết kế lớp cơ sở có phương thức virtual để thực hiện đa hình runtime và phân biệt với overload resolution tại compile time như thế nào?
Một con trỏ Base* trỏ đến Derived nhưng lời gọi hàm không virtual chạy bản Base, bạn giải thích cơ chế static binding như thế nào?
Bạn dùng override trên hàm của lớp dẫn xuất để bắt sai khác chữ ký, const qualifier hoặc tham số so với lớp cơ sở như thế nào?
Bạn phân biệt virtual, override và final trong thiết kế một hệ phân cấp lớp có mức mở rộng được kiểm soát ra sao?
Một lớp trừu tượng chứa pure virtual function, bạn giải thích trách nhiệm của lớp triển khai và điều kiện tạo instance như thế nào?
Một interface dùng làm base cho nhiều class được hủy qua con trỏ Base*, bạn xác định khi nào destructor của base phải virtual như thế nào?
Một lớp Derived có member riêng và được copy vào biến Base theo value, bạn giải thích object slicing và các cách tránh như thế nào?
Bạn phân biệt gọi một virtual method qua reference đến Base với gọi qua đối tượng Base lưu bằng value như thế nào?
Một hàm được gọi từ constructor của Base nhưng lớp Derived override hàm đó, bạn giải thích cơ chế dispatch trong giai đoạn xây dựng object ra sao?
Bạn phân tích thứ tự gọi constructor và destructor trong hệ kế thừa một cấp, có xét base và member objects, như thế nào?
Một lớp Derived làm thay đổi ý nghĩa phương thức của Base khiến client dùng Base bị lỗi, bạn vận dụng nguyên tắc thay thế để đánh giá thiết kế như thế nào?
Bạn so sánh protected inheritance với public inheritance về quan hệ kiểu nhìn từ client và tính phù hợp của is-a như thế nào?
Khi nhiều lớp con dùng chung một số hành vi nhưng không thực sự có quan hệ is-a, bạn đề xuất hướng tách thành phần để tránh hệ phân cấp cứng như thế nào?
Bạn phân tích vấn đề diamond inheritance khi hai nhánh cùng kế thừa một base và cách virtual inheritance thay đổi số base subobjects như thế nào?
Một lớp dùng multiple inheritance có hai method trùng tên từ hai base, bạn xác định cách chọn method và xử lý ambiguity như thế nào?
Bạn giải thích sự khác biệt giữa static_cast, dynamic_cast, const_cast và reinterpret_cast theo mục đích cũng như giới hạn an toàn như thế nào?
Một Base* cần chuyển sang Derived* để truy cập hành vi riêng, bạn kiểm tra điều kiện polymorphic type và kết quả của dynamic_cast như thế nào?
Bạn phân biệt hành vi dynamic_cast thất bại khi chuyển con trỏ với khi chuyển reference đến kiểu dẫn xuất như thế nào?
Một chương trình dùng reinterpret_cast để đọc vùng byte như một object tùy ý, bạn đánh giá alignment, lifetime và strict aliasing trước khi làm như thế nào?
Bạn giải thích khi nào static_cast chuyển số thực sang số nguyên có thể mất dữ liệu và cách kiểm tra miền giá trị hợp lệ như thế nào?
Một thiết kế dùng c-style cast để ép bỏ const và ghi vào object khai báo const, bạn phân tích rủi ro undefined behavior như thế nào?
Bạn phân biệt template function với overload cụ thể và quy tắc lựa chọn overload trong một trường hợp có thể khớp cả hai như thế nào?
Một template function cần chấp nhận nhiều kiểu số nhưng thực hiện phép chia, bạn thiết kế điều kiện hợp lệ và cách xử lý kiểu không hỗ trợ như thế nào?
Bạn giải thích cơ chế instantiation của template và vì sao định nghĩa template thường cần hiển thị tại điểm sử dụng như thế nào?
Một lớp template dùng std::vector<T> trong header nhưng phần triển khai đặt ở cpp riêng, bạn phân tích lỗi liên kết có thể xảy ra và các lựa chọn tổ chức mã như thế nào?
Bạn so sánh constexpr function với hàm thường về khả năng tính tại compile time và điều kiện thực sự buộc được constant evaluation ra sao?
Bạn sử dụng if constexpr để chọn nhánh theo kiểu trong template, đồng thời phân biệt với if chạy runtime như thế nào?
Một API overload theo T&& trong template và cần giữ value category của đối số, bạn giải thích perfect forwarding bằng std::forward như thế nào?
Bạn phân tích việc loại suy kiểu trong template khi tham số nhận T, T& và const T& khác nhau như thế nào?
Một overload nhận std::string_view cạnh tranh với overload nhận const char*, bạn xác định cách thử và xử lý lời gọi bằng string literal như thế nào?
Bạn lựa chọn template hay virtual function khi cần mở rộng hành vi theo kiểu dữ liệu tại compile time hoặc runtime như thế nào?
Một hàm có default argument được khai báo ở header rồi định nghĩa trong cpp, bạn xác định vị trí đặt default value để tránh khai báo lặp không hợp lệ như thế nào?
Một nhóm overload hai hàm chỉ khác kiểu trả về, bạn giải thích vì sao overload resolution không dựa riêng vào kiểu trả về như thế nào?
Bạn phân tích thứ tự chọn giữa exact match, promotion và conversion khi trình biên dịch giải quyết một lời gọi hàm overload như thế nào?
Một hàm nhận reference đến object tạm, bạn xác định quy tắc lifetime extension và những tình huống trả reference gây dangling như thế nào?
Bạn đánh giá ưu nhược điểm của truyền std::vector<T> theo const reference, value và rvalue reference đối với một API cần lưu trữ dữ liệu như thế nào?
Bạn giải thích khác biệt giữa void f(int) và void f(const int) đối với function parameter passed by value trong quá trình khai báo overload như thế nào?
Một dự án có khai báo hàm trùng tên ở các namespace khác nhau, bạn phân tích cách argument-dependent lookup có thể thay đổi tập hàm ứng viên như thế nào?
Bạn xây dựng tiêu chí đặt tên hàm, tính thuần và side effect để người đọc hiểu hợp đồng của API trước khi mở phần triển khai ra sao?
Bạn phân biệt exception và mã lỗi trả về khi một constructor không thể tạo object hợp lệ vì điều kiện môi trường như thế nào?
Một hàm ném std::runtime_error trong xử lý tệp, bạn tổ chức try/catch tại ranh giới phù hợp để giữ ngữ cảnh và giải phóng tài nguyên như thế nào?
Bạn xác định thứ tự xét các catch handler khi có exception class kế thừa từ exception base để tránh bắt nhầm trước như thế nào?
Một catch nhận std::exception theo value rồi làm mất loại exception dẫn xuất, bạn giải thích object slicing và cách bắt bằng const reference như thế nào?
Bạn phân biệt throw; và throw e; trong catch về khả năng giữ nguyên dynamic type của exception đang xử lý như thế nào?
Một hàm được đánh dấu noexcept nhưng vẫn để exception thoát ra ngoài, bạn phân tích hành vi kết thúc chương trình và cách chọn noexcept đúng như thế nào?
Bạn giải thích các mức basic, strong và no-throw exception safety guarantee trong hoạt động thay đổi trạng thái container ra sao?
Một hàm sửa object theo nhiều bước rồi ném exception ở bước giữa, bạn thiết kế transaction-like update để bảo toàn strong guarantee như thế nào?
Bạn lựa chọn RAII và local temporary để xử lý lỗi mà không cần gọi cleanup thủ công ở từng catch block như thế nào?
Một destructor tự ném exception trong khi xử lý exception khác, bạn xác định cách báo lỗi hủy tài nguyên mà không gây terminate như thế nào?
Một tác vụ không khôi phục được sau lỗi cấp phát bộ nhớ, bạn phân tích chiến lược catch, log và cho exception lan truyền lên lớp điều phối như thế nào?
Bạn phân biệt catch(...) với catch(std::exception const&) và giải thích khi nào cần tránh nuốt mọi ngoại lệ một cách im lặng như thế nào?
Một hệ thống tự định nghĩa exception class, bạn lựa chọn thông tin ngữ cảnh và cách kế thừa std::exception để client xử lý nhất quán ra sao?
Bạn mô tả stack unwinding và thứ tự hủy các đối tượng tự động được xây dựng thành công khi exception truyền qua nhiều hàm như thế nào?
Một nhóm dùng new/delete ở nhiều nhánh và có ngoại lệ phát sinh giữa chừng, bạn thay bằng smart pointers hoặc containers để loại bỏ lỗi rò rỉ như thế nào?
Bạn phân tích ý nghĩa noexcept trên move constructor đối với cách std::vector có thể chọn move hoặc copy khi cấp phát lại như thế nào?
Một API cần trả cả dữ liệu và lý do lỗi nhưng lỗi nhập liệu là tình huống thường gặp, bạn đánh giá cách dùng exception, std::optional hoặc kiểu kết quả tường minh như thế nào?
Bạn xác định cách tránh dùng exception để điều khiển vòng lặp thông thường mà vẫn giữ báo lỗi đầy đủ cho tình huống bất thường ra sao?
Bạn mô tả hành vi của std::terminate, std::abort và đường thoát chương trình bình thường khi xử lý lỗi nghiêm trọng như thế nào?
Một chương trình có nhiều exception type từ thư viện bên thứ ba, bạn thiết kế ranh giới chuyển đổi lỗi sang hợp đồng nội bộ để giảm phụ thuộc ra sao?
Một đoạn mã dùng uninitialized local variable làm số lần lặp, bạn giải thích hậu quả undefined behavior và cách ngăn qua khởi tạo như thế nào?
Bạn phân biệt undefined behavior, unspecified behavior và implementation-defined behavior bằng ví dụ trong biểu thức hoặc kiểu C++ như thế nào?
Một hàm trả std::string_view trỏ vào dữ liệu của std::string local, bạn xác định cách sửa API để dữ liệu trả về còn sống sau khi hàm thoát ra sao?
Bạn phân tích vì sao dereference nullptr, con trỏ dangling hoặc con trỏ one-past-end đều không hợp lệ dù chương trình đôi khi vẫn chạy ra sao?
Một ứng dụng dùng signed char để xử lý byte nhị phân rồi so sánh với mã lớn hơn 127, bạn thiết kế xử lý kiểu unsigned char rõ ràng như thế nào?
Bạn phân biệt static storage duration, thread storage duration và automatic storage duration khi các object có destructor phụ thuộc tài nguyên chung như thế nào?
Một static local variable cần khởi tạo trong hàm được nhiều thread gọi, bạn giải thích bảo đảm khởi tạo theo chuẩn C++ hiện đại và giới hạn lifetime ra sao?
Một đối tượng toàn cục dùng một đối tượng toàn cục ở translation unit khác trong constructor, bạn phân tích static initialization order fiasco và cách né tránh ra sao?
Một ứng dụng cần phát hiện lỗi vùng nhớ ngoài phạm vi và use-after-free, bạn lựa chọn compiler warnings, sanitizer và bài test nào để tìm nguồn lỗi như thế nào?
Bạn phân biệt lỗi phát hiện khi compile, khi link và khi chạy đối với sai chữ ký hàm, ODR violation và dangling pointer như thế nào?
Một class được khai báo trong header và định nghĩa method ngoài lớp trong nhiều translation unit, bạn dùng include guards và quy tắc inline để tránh lỗi định nghĩa trùng như thế nào?
Bạn tổ chức header public, header nội bộ và tệp cpp để giảm phụ thuộc biên dịch nhưng vẫn cung cấp đủ định nghĩa kiểu cho client như thế nào?
Một header chỉ cần lưu con trỏ đến lớp khác, bạn cân nhắc forward declaration so với include đầy đủ trong từng trường hợp như thế nào?
Một class có member kiểu object đầy đủ, bạn giải thích vì sao forward declaration đơn thuần thường không đủ để định nghĩa layout lớp như thế nào?
Bạn lựa chọn cách đặt định nghĩa template trong header và mã triển khai không-template trong source file để tránh lỗi linker như thế nào?
Một dự án có hai thư viện định nghĩa cùng một global symbol, bạn phân tích cách quan sát lỗi multiple definition và thiết kế linkage thích hợp như thế nào?
Bạn đánh giá những hệ quả của việc dùng macro thay vì constexpr hoặc inline function đối với kiểm tra kiểu, phạm vi tên và đánh giá đối số như thế nào?
Một macro tính bình phương được gọi với biểu thức tăng biến, bạn phân tích nguy cơ đánh giá đối số nhiều lần và cách thay bằng hàm phù hợp ra sao?
Bạn tổ chức namespace và thư mục module để tên kiểu trùng nhau ở các phần hệ thống không gây va chạm trong API công khai như thế nào?
Một chương trình cần đọc dữ liệu từ std::cin, bạn kiểm tra trạng thái stream sau mỗi phép trích xuất và phục hồi khi nhập sai như thế nào?
Bạn phân biệt eofbit, failbit và badbit của iostream khi đọc file hoặc stdin và quyết định thông báo lỗi cho người dùng như thế nào?
Một chương trình dùng std::getline ngay sau operator>> và vô tình đọc dòng rỗng, bạn giải thích trạng thái newline còn lại và cách xử lý ra sao?
Bạn thiết kế xử lý đường dẫn và stream với RAII để tệp tự đóng khi gặp return sớm hoặc exception như thế nào?
Một ứng dụng nối nhiều chuỗi trong vòng lặp tạo ra nhiều object tạm, bạn xác định điểm đo hiệu năng và cách giảm cấp phát không cần thiết như thế nào?
Bạn phân biệt std::map và std::unordered_map theo thứ tự duyệt, yêu cầu key và tình huống lựa chọn trong chương trình cơ bản như thế nào?
Một đối tượng được lưu trong std::vector<Base> nhưng được truyền vào từ lớp Derived, bạn giải thích tác động object slicing và lựa chọn kiểu lưu trữ khác ra sao?
Bạn chọn std::vector<std::unique_ptr<Base>> để lưu đối tượng đa hình và xử lý quyền sở hữu khi thêm hoặc xóa phần tử như thế nào?
Một hàm trả iterator hoặc reference tới phần tử container, bạn ghi rõ điều kiện invalidation và vòng đời mà caller phải tuân thủ như thế nào?
Bạn xây dựng unit test cho lớp có constructor kiểm tra đầu vào, copy/move operations và destructor quản lý tài nguyên như thế nào?
Một bài test đa hình chỉ dùng object Derived trực tiếp mà không gọi qua Base&, bạn bổ sung trường hợp nào để kiểm chứng virtual dispatch như thế nào?
Một lỗi chỉ xuất hiện trong bản release tối ưu hóa cao, bạn kết hợp sanitizer, build debug và giả thuyết undefined behavior để điều tra ra sao?
Một nhóm cố thêm quá nhiều tầng kế thừa cho các lớp có hành vi gần nhau, bạn đánh giá chi phí coupling và phương án composition từ ví dụ cụ thể như thế nào?
Bạn thiết kế một API C++ nhỏ tiếp nhận dữ liệu, kiểm tra bất biến, quản lý ownership và trả lỗi sao cho dễ sử dụng đúng và khó sử dụng sai như thế nào?
Khi review mã C++ của đồng nghiệp, bạn lập thứ tự kiểm tra type safety, lifetime, const correctness, exception safety và ranh giới header/source ra sao?
