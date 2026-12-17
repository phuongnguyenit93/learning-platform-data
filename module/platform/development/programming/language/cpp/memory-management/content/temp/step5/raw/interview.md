Trong một chương trình C++ có biến local, static và đối tượng được cấp phát bằng new, bạn giải thích sự khác nhau giữa storage duration và object lifetime như thế nào?
Một hàm trả con trỏ đến biến cục bộ tự động nhưng chương trình đôi lúc vẫn đọc được giá trị đúng, bạn phân tích vì sao đây vẫn là lỗi và cách phát hiện như thế nào?
Khi một đối tượng được khai báo trong block lồng nhau, bạn xác định chính xác thời điểm constructor, destructor và thứ tự hủy các biến cục bộ như thế nào?
Một class có các member sở hữu tài nguyên khác nhau và constructor thất bại giữa chừng, bạn giải thích member nào được hủy và destructor của object hoàn chỉnh có được gọi không như thế nào?
Một chương trình tạo nhiều object static ở các translation unit khác nhau và một destructor đọc static object khác đã bị hủy, bạn phân tích vấn đề thứ tự khởi tạo và hủy như thế nào?
Một biến static local được khởi tạo theo nhu cầu trong môi trường đa luồng, bạn đánh giá cơ chế bảo đảm khởi tạo và thời điểm tài nguyên được giải phóng như thế nào?
Một đối tượng được tạo tạm trong biểu thức có nhiều lời gọi, bạn xác định điểm kết thúc lifetime của temporary và các ngoại lệ mở rộng lifetime như thế nào?
Một const reference được gắn với temporary và truyền qua nhiều lớp hàm, bạn phân tích khi nào lifetime được mở rộng và khi nào reference vẫn bị treo như thế nào?
Một hàm trả về reference đến kết quả tạm của phép cộng, bạn đánh giá lifetime của đối tượng trả về và thiết kế return type an toàn như thế nào?
Một class chứa reference member trỏ đến đối tượng do bên ngoài tạo, bạn mô tả hợp đồng lifetime cần thiết để class có thể sử dụng member an toàn như thế nào?
Một biến được tạo trong vòng lặp rồi con trỏ tới nó được lưu vào vector để dùng sau vòng lặp, bạn giải thích rủi ro và phương án chuyển quyền sở hữu như thế nào?
Khi một object có destructor ghi log và bị trả về từ hàm theo giá trị, bạn phân biệt copy elision, move và số lần destructor thực sự cần quan sát như thế nào?
Một ứng dụng đọc thông tin từ địa chỉ từng chứa object đã hủy nhưng chưa bị ghi đè, bạn giải thích vì sao bộ nhớ còn byte cũ không đồng nghĩa object còn sống như thế nào?
Khi một union thay đổi active member, bạn xác định yêu cầu bắt đầu và kết thúc lifetime của các thành phần không tầm thường như thế nào?
Một chương trình nhận pointer đến phần tử của object có lifetime đã kết thúc rồi placement-new object khác cùng địa chỉ, bạn đánh giá các điều kiện có thể sử dụng lại pointer cũ như thế nào?
Một thư viện truyền std::string_view từ chuỗi tạm đến worker xử lý sau, bạn phân tích lifetime của dữ liệu nguồn và cách thay đổi hợp đồng API như thế nào?
Một hàm trả std::span trỏ đến std::array local, bạn giải thích vì sao span không giữ quyền sở hữu và cách diễn đạt lifetime ở call site như thế nào?
Một API trả reference đến phần tử của container nhưng caller tiếp tục sửa cấu trúc container, bạn xác định những thao tác nào có thể làm reference mất hiệu lực như thế nào?
Khi một lambda capture biến local bằng reference rồi được gọi sau khi hàm kết thúc, bạn phân tích ranh giới lifetime và các lựa chọn capture có sở hữu như thế nào?
Một callback bất đồng bộ nhận this pointer của một object có thể bị hủy trước khi callback chạy, bạn thiết kế ràng buộc lifetime và cơ chế hủy callback như thế nào?
Một dịch vụ cần giữ dữ liệu lâu hơn một request nhưng dữ liệu được xây trên stack của handler, bạn phân biệt sao chép, di chuyển và chia sẻ quyền sở hữu như thế nào?
Một struct chứa raw pointer nhưng copy mặc định chỉ sao chép địa chỉ, bạn chỉ ra những hậu quả về ownership khi hai instance cùng đi qua destructor như thế nào?
Một object const bị chuyển qua std::move nhưng vẫn gọi copy constructor, bạn giải thích ảnh hưởng của const tới lựa chọn overload và move semantics như thế nào?
Một class sở hữu descriptor hệ điều hành và cần đóng đúng một lần, bạn diễn đạt invariant của ownership qua constructor, destructor và move operation như thế nào?
Khi phân tích crash trong destructor, bạn xác định trình tự hủy member và base class theo khai báo thay vì theo thứ tự viết trong initializer list như thế nào?
Một class kế thừa đa hình được xóa qua con trỏ base nhưng base destructor không virtual, bạn giải thích điều kiện gây undefined behavior và cách thiết kế destructor như thế nào?
Một nhóm dùng raw pointer trong các container nhưng không ghi rõ ai sở hữu, bạn xác định cách phân loại owning pointer và non-owning observer trong API như thế nào?
Một API cho phép caller giữ iterator đến container trong thời gian dài, bạn xác định hợp đồng lifetime và invalidation cần tài liệu hóa như thế nào?
Một đối tượng lưu reference_wrapper tới phần tử của vector đang được reallocate, bạn giải thích vì sao wrapper không tự gia hạn lifetime của phần tử như thế nào?
Một hàm nhận const T& từ caller rồi lưu địa chỉ của nó vào global cache, bạn phân tích điều kiện an toàn và thiết kế thay thế phù hợp như thế nào?
Một đối tượng RAII mở file trong constructor và đóng trong destructor, bạn giải thích cách pattern này xử lý nhánh return sớm và exception như thế nào?
Một đoạn code có nhiều new và delete thủ công ở các nhánh if, bạn xây chiến lược chuyển sang ownership theo scope mà không đổi nghiệp vụ như thế nào?
Một transaction database cần rollback khi exception nhưng commit khi thao tác thành công, bạn thiết kế scope guard hoặc RAII transaction theo hai đường kết thúc như thế nào?
Một mutex được khóa thủ công rồi một exception xảy ra trước unlock, bạn thay thế bằng std::lock_guard hoặc std::unique_lock theo mục đích nào?
Một hàm cần khóa hai mutex và tránh deadlock khi nhiều thread lấy khóa ngược thứ tự, bạn sử dụng các RAII locking primitives và quy tắc phối hợp như thế nào?
Một object RAII quản lý file descriptor có giá trị đặc biệt biểu thị không sở hữu, bạn xác định invariant cho trạng thái rỗng và hành vi destructor như thế nào?
Một class RAII cần chuyển quyền sở hữu file handle giữa hai instance, bạn xây move constructor và move assignment để không đóng handle hai lần như thế nào?
Một resource wrapper cho phép release() trả handle cho caller, bạn giải thích nghĩa vụ mới của caller và cách chống thất thoát tài nguyên như thế nào?
Một wrapper có reset() thay handle đang giữ bằng handle mới, bạn xác định trình tự đóng cũ, nhận mới và xử lý trường hợp reset cùng handle như thế nào?
Một destructor có thể phát sinh lỗi khi đóng file hoặc socket, bạn thiết kế cách ghi nhận lỗi mà không để exception thoát ra trong stack unwinding như thế nào?
Một constructor RAII cấp phát hai loại tài nguyên và bước thứ hai thất bại, bạn tổ chức các member wrappers để tránh rò tài nguyên thứ nhất như thế nào?
Một object RAII được copy ngầm dù tài nguyên chỉ có thể sở hữu độc quyền, bạn xác định các special member functions cần cấm hoặc cài đặt như thế nào?
Một class vừa chứa std::vector vừa chứa std::unique_ptr và không có quy tắc sở hữu đặc biệt ngoài member, bạn đánh giá Rule of Zero và nhu cầu tự viết destructor ra sao?
Một lớp quản lý socket muốn cho phép copy theo nghĩa duplicate descriptor chứ không cùng sở hữu, bạn thiết kế copy semantics và chính sách báo lỗi như thế nào?
Một resource wrapper cần chuyển quyền sở hữu giữa các lớp nhưng có tác dụng phụ trong destructor, bạn xác định cách test việc giải phóng đúng một lần như thế nào?
Một codebase sử dụng goto cleanup kiểu C để giải phóng nhiều resource, bạn đề xuất chuyển dần sang RAII với phạm vi nhỏ và kiểm thử exception safety như thế nào?
Một thư viện ngoài cung cấp API init và shutdown theo cặp, bạn tổ chức RAII adapter và xử lý nhiều object sử dụng cùng thư viện như thế nào?
Một callback có thể throw trong lúc hủy object và một destructor khác đang thực hiện, bạn phân tích nguy cơ std::terminate và quy tắc noexcept cho destructor như thế nào?
Một wrapper cần cleanup ngay trước khi kết thúc scope thay vì chờ destructor của object lớn, bạn thiết kế nested scope hoặc reset rõ ràng như thế nào?
Một nhóm dùng scope guard để khôi phục biến trạng thái toàn cục khi hàm thoát, bạn giải thích cách xử lý khi thao tác khôi phục cũng thất bại như thế nào?
Một RAII wrapper chuyển quyền sở hữu giữa hai task bất đồng bộ, bạn xác định điểm chuyển giao và điều kiện task nhận phải hoàn tất hoặc cleanup như thế nào?
Một file output cần được ghi vào tệp tạm rồi đổi tên khi thành công, bạn xây RAII để xóa tệp tạm khi thất bại mà không xóa bản gốc như thế nào?
Một transaction object có destructor rollback nhưng người dùng gọi commit hai lần, bạn mô hình hóa trạng thái và tính idempotent của các thao tác như thế nào?
Một class giữ tài nguyên GPU yêu cầu hủy trên đúng thread hoặc context, bạn đánh giá giới hạn của destructor RAII thông thường và cơ chế giải phóng phù hợp như thế nào?
Một API C trả handle qua output parameter và yêu cầu free bằng hàm riêng, bạn thiết kế wrapper C++ và custom deleter bảo đảm đúng allocator/deallocator như thế nào?
Một thư viện nhận ownership của callback handle nhưng API thiếu hướng dẫn ai hủy handle, bạn đề xuất hợp đồng cấp phát và hủy có thể kiểm thử như thế nào?
Một hệ thống có tài nguyên cần shutdown trước khi object khác bị hủy, bạn tổ chức thứ tự member và dependency của RAII wrappers như thế nào?
Một resource wrapper cần cung cấp tham chiếu không sở hữu cho library khác, bạn xác định chính sách dùng native_handle và giới hạn lifetime như thế nào?
Một lớp RAII được move khỏi rồi destructor vẫn chạy, bạn quy định hành vi an toàn của destructor và các thao tác trên moved-from object như thế nào?
Một đội phát hiện một class có destructor tùy chỉnh và copy constructor mặc định gây double-free, bạn áp dụng Rule of Three hoặc Rule of Five để sửa thiết kế như thế nào?
Một struct chỉ quản lý giá trị thông thường nhưng được viết đủ năm special member functions không cần thiết, bạn phân tích khi nào Rule of Zero đơn giản và an toàn hơn như thế nào?
Một class có move constructor nhưng không có copy constructor và consumer cố sao chép, bạn giải thích quy tắc sinh hoặc xóa special members của compiler như thế nào?
Một wrapper chuyển unique ownership bằng move assignment vào chính nó, bạn đánh giá khả năng self-move và invariant cần duy trì như thế nào?
Một move constructor chuyển tài nguyên rồi để source chứa raw pointer cũ, bạn xác định cơ chế vô hiệu hóa source để tránh double delete như thế nào?
Một class có vector lớn và move constructor tự copy từng phần tử, bạn đánh giá cách sử dụng move của member và số lần cấp phát ngoài dự kiến như thế nào?
Một API nhận object bằng value rồi move vào member, bạn phân tích trade-off của copy/move ở caller lvalue và rvalue so với overload theo reference như thế nào?
Một class định nghĩa move constructor nhưng thiếu noexcept, khiến std::vector có thể chọn copy khi reallocate, bạn giải thích quan hệ với exception safety như thế nào?
Một class chứa std::unique_ptr nhưng cần hỗ trợ copy mang nghĩa deep copy, bạn thiết kế clone và copy-and-swap theo ràng buộc nào?
Một thư viện dùng copy-and-swap cho assignment nhưng việc swap có thể throw, bạn đánh giá bảo đảm exception safety và tài nguyên được giữ như thế nào?
Một move assignment trước hết phải đóng resource cũ rồi nhận resource mới, bạn xác định cách bảo đảm không rò rỉ khi source và destination có quan hệ đặc biệt như thế nào?
Một lớp sở hữu mảng động dùng new[] trong constructor nhưng lại dùng delete trong destructor, bạn giải thích hậu quả của cặp deallocator không tương ứng như thế nào?
Một chương trình cấp phát một object bằng malloc nhưng giải phóng bằng delete, bạn phân tích vấn đề hợp đồng allocator và object lifetime như thế nào?
Một API C++ truyền object non-trivial qua vùng nhớ từ malloc mà không thực hiện construction thích hợp, bạn xác định ranh giới cấp phát storage và khởi tạo object như thế nào?
Một class có pointer trỏ vào chính buffer nội bộ và được move bằng defaulted move, bạn đánh giá liệu pointer trong destination còn trỏ đúng địa chỉ như thế nào?
Một object chứa std::string_view trỏ đến string member của chính nó, bạn kiểm tra hành vi copy/move mặc định và nguy cơ view trỏ vào object cũ như thế nào?
Một move-only object được đặt vào std::vector rồi thuật toán yêu cầu copy constructible, bạn đánh giá ràng buộc kiểu và cách thay đổi thuật toán như thế nào?
Một API trả unique_ptr bằng giá trị nhưng developer viết std::move lên biến local tại câu return, bạn phân tích ảnh hưởng có thể có tới NRVO và readability như thế nào?
Một biến nhận kết quả std::move nhưng developer vẫn dùng source như chưa thay đổi, bạn giải thích hợp đồng valid but unspecified state và yêu cầu khởi tạo lại như thế nào?
Một struct có destructor do người dùng khai báo và nhóm kỳ vọng compiler tự tạo move operations, bạn phân tích các quy tắc sinh special members như thế nào?
Một thư viện dùng std::move_if_noexcept khi chuyển container elements, bạn diễn giải cách lựa chọn copy hoặc move nhằm giữ strong exception guarantee như thế nào?
Một hệ thống cần ghi log copy/move để tìm allocation hot spot, bạn xác định phép đo không làm thay đổi code path quá nhiều như thế nào?
Một class có custom deleter chiếm trạng thái và được move, bạn xem xét cách chuyển giao cả pointer lẫn deleter để không bỏ sót quyền giải phóng như thế nào?
Một generic factory nhận forwarding reference và dùng std::forward để xây object sở hữu tài nguyên, bạn xác định nguy cơ forwarding một lvalue mà constructor lại giữ tham chiếu không sở hữu như thế nào?
Một thread pool nhận task capture std::unique_ptr bằng move, bạn giải thích điều kiện callable có thể được lưu bởi task queue và ownership chuyển khi nào như thế nào?
Một đối tượng lớn bị copy khi đi qua nhiều lớp callback, bạn thiết kế API dùng const reference, move hoặc shared ownership dựa trên lifetime thực tế như thế nào?
Một plugin API dùng C ABI nhận opaque pointer và có hàm destroy riêng, bạn xác định quy tắc move-only wrapper và giới hạn copy qua boundary như thế nào?
Một object move-only có destructor phụ thuộc thứ tự shutdown của framework, bạn lập quy tắc giải phóng trước khi framework dừng như thế nào?
Một chương trình dùng std::unique_ptr quản lý object, bạn giải thích quyền sở hữu độc quyền và hành vi khi chuyển nó qua các hàm như thế nào?
Một API nhận const std::unique_ptr<T>& chỉ để đọc dữ liệu T, bạn đánh giá cách lựa chọn T const& hoặc T const* để không làm lộ cơ chế ownership như thế nào?
Một factory tạo object rồi trả raw pointer cùng yêu cầu caller delete, bạn thiết kế return type để biểu diễn quyền sở hữu rõ ràng như thế nào?
Một container lưu std::unique_ptr<Base> trỏ đến các Derived khác nhau, bạn xác định điều kiện destructor của Base và cách giải phóng đa hình như thế nào?
Một ứng dụng lưu unique_ptr vào vector nhưng cố push_back bằng lvalue, bạn giải thích vì sao copy không hợp lệ và cách chuyển quyền sở hữu theo ý định như thế nào?
Một function lấy con trỏ từ unique_ptr bằng get() rồi giữ lâu hơn owner, bạn phân tích sự khác nhau giữa borrowed pointer và owning pointer như thế nào?
Một codebase dùng unique_ptr.release() để gọi API ngoài nhưng API chỉ mượn con trỏ, khiến resource bị rò, bạn xác định đúng cách chuyển hoặc giữ ownership như thế nào?
Một thư viện C cấp phát handle phải giải phóng bằng close_handle thay vì delete, bạn tạo unique_ptr với custom deleter như thế nào?
Một unique_ptr quản lý FILE với deleter kiểu function pointer, bạn đánh giá trade-off giữa deleter dạng function pointer và functor về kích thước, hiệu năng và cách dùng như thế nào?
Một class có member unique_ptr đến incomplete type trong header, bạn xác định nơi định nghĩa destructor để compiler có đủ thông tin type khi hủy như thế nào?
Một ứng dụng cần tạo mảng đối tượng sở hữu động, bạn phân biệt unique_ptr<T[]> với unique_ptr<T> và cách truy cập phần tử như thế nào?
Một API gọi reset(ptr) trên unique_ptr đang sở hữu chính ptr đó, bạn phân tích rủi ro tự hủy object đang sở hữu và quy tắc sử dụng reset an toàn như thế nào?
Một function trả reference đến object được giữ bởi unique_ptr local, bạn xác định vì sao return reference bị dangling dù object từng được cấp phát trên heap như thế nào?
Một class có hai unique_ptr cùng nhận cùng raw address do lỗi khởi tạo, bạn giải thích hậu quả double delete và cách ngăn tạo hai owner như thế nào?
Một object được giữ trong unique_ptr nhưng callback khác cần quan sát trong thời gian object còn sống, bạn tổ chức borrowed reference và lifecycle của callback như thế nào?
Một codebase chuyển unique_ptr từ tầng repository sang tầng UI nhưng tầng repository vẫn giữ raw pointer để dùng sau, bạn xác định hợp đồng transfer và điểm vô hiệu hóa observer như thế nào?
Một wrapper dùng std::make_unique để tạo đối tượng có constructor có thể throw, bạn giải thích lợi ích về ownership và exception safety so với quản lý new thủ công như thế nào?
Một API cần trả object tùy chọn nhưng không cần phân bổ động, bạn so sánh std::optional<T> với unique_ptr<T> về sở hữu và chi phí như thế nào?
Một component có dữ liệu lớn, developer dùng unique_ptr chỉ để tránh copy dù lifetime trùng owner, bạn đánh giá khi nào lưu object trực tiếp đơn giản hơn như thế nào?
Một unique_ptr cần được giữ trong một lambda scheduled asynchronous, bạn xác định cách capture và điều kiện lifetime của task như thế nào?
Một API thư viện cho phép caller thay thế resource đang được quản lý, bạn thiết kế set/reset cho unique_ptr mà vẫn duy trì invariant sau exception như thế nào?
Một chương trình dùng std::shared_ptr để cho nhiều component cùng giữ object, bạn giải thích control block và thời điểm object được hủy như thế nào?
Một nhóm chọn shared_ptr cho mọi object vì dễ truyền, bạn đánh giá chi phí và sự mơ hồ ownership so với value semantics hoặc unique_ptr như thế nào?
Một shared_ptr được copy qua nhiều thread, bạn phân biệt an toàn của việc quản lý reference count với an toàn khi các thread cùng sửa object được trỏ đến như thế nào?
Một ứng dụng tạo hai shared_ptr trực tiếp từ cùng raw pointer, bạn giải thích vấn đề hai control blocks độc lập và cách ngăn double deletion như thế nào?
Một chương trình dùng std::make_shared để tạo object, bạn so sánh phân bổ bộ nhớ và tương tác với weak_ptr so với khởi tạo shared_ptr từ new như thế nào?
Một đối tượng lớn được tạo bằng make_shared và còn weak_ptr sau khi mọi shared_ptr bị hủy, bạn phân tích bộ nhớ object/control block có thể được giữ lại tới khi nào như thế nào?
Một library sử dụng custom deleter cho shared_ptr nhưng vẫn muốn tiết kiệm bộ nhớ bằng make_shared, bạn đánh giá những giới hạn và lựa chọn factory như thế nào?
Một class sở hữu shared_ptr tới callback và callback lại capture shared_ptr tới class, bạn tìm cách nhận diện ownership cycle và cắt chu kỳ như thế nào?
Một cây object có parent giữ shared_ptr tới child và child cũng giữ shared_ptr tới parent, bạn xác định chiều sở hữu và nơi đặt weak_ptr như thế nào?
Một listener đăng ký callback capture shared_ptr<this> vào event bus sống lâu hơn màn hình, bạn giải thích vì sao màn hình không thể bị hủy và cách sử dụng weak capture như thế nào?
Một callback giữ weak_ptr và gọi lock() trước khi truy cập object, bạn phân tích tính nhất quán lifetime trong khoảng thời gian sau khi lock thành công như thế nào?
Một function kiểm tra weak_ptr.expired() rồi truy cập raw pointer đã lưu, bạn giải thích vấn đề race và vì sao lock() phù hợp hơn như thế nào?
Một class kế thừa enable_shared_from_this nhưng gọi shared_from_this() trong constructor, bạn phân tích điều kiện đã có shared ownership và cách hoãn đăng ký callback như thế nào?
Một developer tạo shared_ptr(this) ngay trong member function của object đã có shared_ptr owner, bạn giải thích vì sao đây không tương đương shared_from_this() như thế nào?
Một API cần chia sẻ lifetime của một subobject nằm trong object lớn, bạn sử dụng aliasing constructor của shared_ptr và xác định địa chỉ sở hữu thực như thế nào?
Một shared_ptr có stored pointer trỏ vào thành phần của object nhưng control block quản lý parent, bạn giải thích tại sao get() và quyền sở hữu có thể không trùng đối tượng như thế nào?
Một ứng dụng có nhiều shared_ptr tới object nhưng một component gọi reset trên bản copy của mình, bạn giải thích điều gì xảy ra với object và các owner còn lại như thế nào?
Một destructor của object được quản lý bởi shared_ptr chạy trên thread cuối cùng thả reference, bạn phân tích yêu cầu thread-affinity của resource và phương án cleanup như thế nào?
Một ứng dụng xử lý đồ họa cần giải phóng GPU object trên render thread nhưng shared_ptr cuối có thể bị reset từ worker thread, bạn thiết kế deleter hoặc queue hủy phù hợp như thế nào?
Một thư viện lưu cache std::weak_ptr để tránh giữ object mãi, bạn xây quy trình lấy lại hoặc khởi tạo object khi lock thất bại như thế nào?
Một object có nhiều tác vụ nền cần kéo dài lifetime trong lúc đang chạy, bạn tổ chức shared ownership có giới hạn thay vì giữ owner vô thời hạn như thế nào?
Một dịch vụ đang shutdown nhưng vẫn còn shared_ptr trong callbacks pending, bạn thiết kế thứ tự dừng nhận việc và drain callback trước giải phóng tài nguyên như thế nào?
Một API có hàm tham số shared_ptr<T> theo value nhưng chỉ đọc T trong lời gọi, bạn xác định khi nào truyền shared_ptr biểu thị chia sẻ lifetime thực và khi nào là chi phí không cần thiết như thế nào?
Một lớp lưu weak_ptr tới đối tượng mục tiêu nhưng code cố dereference trực tiếp weak_ptr như con trỏ thường, bạn giải thích hợp đồng truy cập và xử lý trường hợp object hết lifetime như thế nào?
Một chương trình phát hiện control block vẫn tồn tại sau khi object đã bị hủy, bạn xác định các trường hợp weak references còn sống và cách đánh giá đây có phải memory leak không như thế nào?
Một shared_ptr giữ object có destructor ném exception, bạn phân tích hậu quả khi reference count về zero và quy tắc cleanup an toàn như thế nào?
Một nhà phát triển dùng shared_ptr<void> để lưu object không đồng nhất rồi ép kiểu trước khi xóa, bạn đánh giá cách giữ deleter và bảo đảm type safety qua API boundary như thế nào?
Một chương trình sử dụng weak_ptr để cắt vòng tham chiếu nhưng còn một singleton giữ shared_ptr tới tất cả node, bạn phân biệt nguồn sở hữu thật và quan sát tạm thời như thế nào?
Một framework plugin cần trả opaque handle cho C API trong khi object C++ được giữ bởi shared_ptr, bạn thiết kế cơ chế giữ và thả reference qua callback không gây leak như thế nào?
Một object đang được sửa bởi thread A trong khi thread B giữ shared_ptr hợp lệ, bạn giải thích vì sao object vẫn có thể xảy ra data race dù lifetime an toàn như thế nào?
Một ứng dụng cần thay shared_ptr dùng chung tại runtime giữa nhiều thread, bạn phân biệt atomic operations trên shared_ptr với sửa object được trỏ tới như thế nào?
Một cache weak_ptr bị nhiều thread gọi lock và tạo object mới cùng một lúc, bạn thiết kế đồng bộ hóa để tránh tạo trùng theo key như thế nào?
Một chương trình có container std::vector lưu các object theo giá trị và một thư viện bên ngoài giữ pointer tới phần tử, bạn giải thích khi nào reallocation làm pointer mất hiệu lực như thế nào?
Một vector xóa phần tử giữa dãy nhưng caller giữ iterator đến các phần tử phía sau, bạn xác định vùng iterator/reference bị vô hiệu như thế nào?
Một ứng dụng lưu con trỏ đến std::string::c_str() rồi chỉnh sửa string, bạn phân tích các thao tác có thể làm địa chỉ dữ liệu không còn dùng được như thế nào?
Một function trả string_view từ std::string được tạo tạm trong biểu thức return, bạn xác định thời điểm view bị dangling và thiết kế return type thay thế như thế nào?
Một std::span được tạo từ vector rồi vector resize lớn hơn capacity, bạn giải thích vì sao span không cập nhật backing storage khi vector reallocate như thế nào?
Một linked list xóa node được iterator khác quan sát, bạn xác định sự khác biệt về invalidation so với vector và cách bảo vệ các observer như thế nào?
Một std::deque thực hiện insert hoặc erase và thư viện dựa vào địa chỉ phần tử ổn định, bạn tìm tài liệu quy tắc invalidation theo operation như thế nào?
Một unordered_map bị rehash nhưng chương trình còn giữ iterator và reference tới element, bạn phân biệt tính hợp lệ của iterator, pointer và reference như thế nào?
Một object được hủy nhưng raw pointer và reference tới nó vẫn tồn tại ở nhiều component, bạn lập chiến lược truy tìm lifetime root và vị trí cần xóa observer như thế nào?
Một API trả const char* tới buffer nội bộ của object, bạn xác định những thao tác thay đổi nào có thể vô hiệu pointer và cách mô tả lifetime như thế nào?
Một plugin giữ pointer tới data() của vector để xử lý bất đồng bộ nhưng vector bị mở rộng trước khi plugin đọc, bạn thiết kế ownership của buffer trong thời gian xử lý như thế nào?
Một hàm nhận span hoặc string_view từ caller rồi lưu vào member, bạn đánh giá nguy cơ view vượt quá lifetime đầu vào và lựa chọn kiểu lưu trữ như thế nào?
Một iterator được trả từ hàm tìm kiếm và caller dùng nó sau khi container bị swap hoặc move, bạn xác định quy tắc hiệu lực theo loại container và thao tác cụ thể như thế nào?
Một lambda capture this và được lưu trong std::function ở một service lâu sống, bạn thiết kế quy trình unsubscribe hoặc weak ownership để tránh use-after-free như thế nào?
Một coroutine suspend khi đang giữ reference tới biến local của caller, nhưng caller đã kết thúc trước khi coroutine resume, bạn xác định lifetime của captured state như thế nào?
Một coroutine frame giữ resource RAII nhưng coroutine không được resume đến completion và handle cũng không bị destroy, bạn phân tích nguồn leak và trách nhiệm hủy coroutine như thế nào?
Một asynchronous API nhận buffer pointer cùng kích thước nhưng không định nghĩa lúc nào buffer có thể tái sử dụng, bạn xây hợp đồng ownership và completion notification như thế nào?
Một function trả std::initializer_list được tạo từ danh sách literal tạm, bạn phân tích lifetime của backing array và nguy cơ dùng sau biểu thức như thế nào?
Một container giữ std::reference_wrapper đến object của caller, bạn xác định điều kiện API nào cần ngăn observer sống lâu hơn object gốc như thế nào?
Một constructor tham chiếu đến temporary qua reference member và object sống lâu, bạn đánh giá quy tắc lifetime extension riêng cho các dạng khởi tạo như thế nào?
Một object sử dụng placement new để tạo instance mới trong cùng storage, nhưng con trỏ cũ vẫn được dùng, bạn giải thích các trường hợp transparent replacement và khi nào cần std::launder như thế nào?
Một hệ thống dùng vùng nhớ tái sử dụng cho object khác kiểu, bạn xác định yêu cầu alignment, construction và destruction trước khi truy cập như thế nào?
Một thư viện nhận void* chỉ tới raw storage rồi reinterpret_cast thành T* khi T chưa được tạo, bạn phân tích ranh giới object lifetime và truy cập hợp lệ như thế nào?
Một nhóm dùng memset để làm sạch object chứa std::string rồi destructor crash, bạn giải thích vì sao byte-wise modification không thay thế hành vi của constructor/destructor như thế nào?
Một chương trình memcpy object non-trivially copyable vào vùng nhớ mới và sử dụng như bản sao, bạn phân tích điều kiện khi nào byte copying hợp lệ như thế nào?
Một custom memory pool cấp block cho nhiều kiểu T, bạn thiết kế kiểm tra alignment và quy trình construct/destroy object trên block như thế nào?
Một lớp dùng operator new để cấp storage nhưng constructor có thể ném exception, bạn phân tích cách compiler gọi deallocation function tương ứng như thế nào?
Một ứng dụng định nghĩa class-specific operator new và delete, bạn xác định trách nhiệm ghép cặp allocation/deallocation và xử lý aligned allocation ra sao?
Một program cần cấp phát object có alignment cao hơn mặc định, bạn xác định cách chọn allocation API và kiểm chứng địa chỉ đã align đúng như thế nào?
Một dự án sử dụng placement new nhưng gọi delete trực tiếp trên placement-created object trong buffer ngoài, bạn giải thích cách tách gọi destructor và giải phóng storage bởi chủ sở hữu như thế nào?
Một array của object non-trivial được cấp phát bằng new[], bạn phân tích trách nhiệm gọi destructor từng phần tử và ý nghĩa của delete[] như thế nào?
Một allocator tùy biến được truyền vào standard container, bạn xác định trách nhiệm allocate, deallocate, construct và destroy theo allocator model như thế nào?
Một thư viện dùng std::allocator_traits thay vì gọi trực tiếp member của allocator, bạn giải thích khả năng hỗ trợ allocator có giao diện tối thiểu như thế nào?
Một container có stateful allocator và được move hoặc copy, bạn đánh giá các allocator propagation traits ảnh hưởng tới lựa chọn cấp phát và chuyển giao phần tử như thế nào?
Một ứng dụng xử lý nhiều request dùng std::pmr::monotonic_buffer_resource nhưng không reset sau mỗi request, bạn xác định ranh giới lifetime của arena như thế nào?
Một hệ thống dùng pmr vector với resource được đặt trong một scope ngắn hơn vector, bạn phân tích yêu cầu resource phải sống lâu hơn các container dùng nó như thế nào?
Một chương trình xây graph đối tượng trong arena rồi cố xóa riêng một node, bạn giải thích hạn chế của monotonic allocation và cách tổ chức teardown theo scope như thế nào?
Một vùng memory pool dùng lại slot sau khi giải phóng nhưng hệ thống còn pointer tới object cũ, bạn giải thích nguy cơ ABA về mặt địa chỉ và lifetime như thế nào?
Một dịch vụ dùng object pool để giảm cấp phát nhưng object trả về pool vẫn chứa credential cũ, bạn thiết kế reset và kiểm thử dữ liệu nhạy cảm như thế nào?
Một custom allocator cải thiện benchmark nhỏ nhưng làm tăng độ phân mảnh trên tải dài hạn, bạn xác định phép đo peak RSS, allocation rate và fragmentation như thế nào?
Một ứng dụng cấp phát object qua thư viện A rồi giải phóng ở module B dùng runtime allocator khác, bạn thiết kế ownership boundary và cặp hàm destroy ở cùng module như thế nào?
Một plugin phát hành qua shared library khác compiler settings, bạn đánh giá rủi ro truyền ownership của std::string hoặc std::vector qua ABI boundary như thế nào?
Một chương trình dùng malloc cho buffer chứa dữ liệu thuần rồi realloc khi mở rộng, bạn phân biệt việc di chuyển byte với lifetime của object C++ phức tạp như thế nào?
Một thuật toán dùng alloca cho vùng nhớ lớn theo dữ liệu người dùng, bạn đánh giá rủi ro stack exhaustion và lựa chọn bộ đệm thay thế như thế nào?
Một ứng dụng quản lý hàng triệu đối tượng nhỏ, bạn so sánh chi phí allocation, locality và ownership complexity khi dùng vector of values hoặc vector of pointers như thế nào?
Một service tạo và hủy hàng nghìn object mỗi frame, bạn quyết định khi nào object pool có lợi so với allocator thông thường dựa trên profiling nào?
Một dự án dùng aligned new cho SIMD buffer và custom deleter gọi deallocation không cùng alignment, bạn xác định cách chứng minh đúng cặp cấp phát và giải phóng như thế nào?
Một class truyền pointer tới allocator ngoài nhưng không sở hữu allocator đó, bạn xác định lifetime contract và cách ngăn allocator bị hủy trước object như thế nào?
Một library dùng std::pmr::polymorphic_allocator để xây các nested containers, bạn kiểm tra memory resource được truyền xuống cấu trúc con như thế nào?
Một exception xảy ra sau khi cấp nhiều block từ arena nhưng trước khi commit dữ liệu, bạn phân biệt exception safety của logical state và việc arena có thu hồi từng block hay không như thế nào?
Một nhóm thêm global operator new để ghi log allocation và phát hiện một số allocation không được thống kê, bạn xác định phạm vi của hook và những nguồn cấp phát khác cần kiểm tra như thế nào?
Một chương trình bị leak lâu ngày nhưng số object heap chưa được giải phóng ổn định, bạn phân biệt memory leak với cache cố ý giữ và memory fragmentation như thế nào?
Một dịch vụ tăng RSS nhưng heap profiler không thấy tăng tương ứng, bạn điều tra thread stack, memory-mapped files và allocation bên ngoài runtime như thế nào?
Một chương trình dùng raw new tạo object rồi có exception trước khi đặt vào smart pointer, bạn xác định khoảng không an toàn và cách đóng khoảng này như thế nào?
Một callback lưu pointer đến object được quản lý bởi unique_ptr nhưng owner đã reset, bạn tổ chức test ASan để tái hiện use-after-free như thế nào?
Một lỗi chỉ xuất hiện khi optimizer bật và chương trình dereference reference đã hết lifetime, bạn phân tích vì sao undefined behavior có thể biểu hiện khác giữa Debug và Release như thế nào?
Một hệ thống có thỉnh thoảng double-free khi shutdown, bạn lập cách thu thập allocation stack và deallocation stack để tìm hai owner như thế nào?
Một project sử dụng AddressSanitizer và báo heap-use-after-free ở nơi truy cập, bạn xây quy trình truy ngược về nơi kết thúc ownership như thế nào?
Một chương trình tăng bộ nhớ nhưng LeakSanitizer không báo leak vì cache toàn cục vẫn giữ các allocation, bạn phân biệt dữ liệu còn reachable và leak do mất ownership như thế nào?
Một service có lỗi out-of-bounds trong vùng vector nhưng dữ liệu vẫn trông hợp lệ, bạn kết hợp ASan, kiểm tra bounds và test dữ liệu biên như thế nào?
Một chương trình dùng MemorySanitizer để phát hiện giá trị chưa khởi tạo, bạn phân biệt lỗi đọc uninitialized data với lỗi dangling pointer như thế nào?
Một nhóm dùng Valgrind memcheck để phân tích leak trên Linux, bạn so sánh bằng chứng từ công cụ động với review ownership và hạn chế do môi trường chạy như thế nào?
Một thư viện native được dùng từ ứng dụng khác và crash khi object C++ bị giải phóng, bạn thiết kế minimal reproducer và ghi nhận ownership contract qua FFI như thế nào?
Một đoạn code có shared_ptr cycle nhưng leak checker chỉ báo còn block đến cuối process, bạn giải thích cách xây phép thử phá tất cả external references để phát hiện cycle như thế nào?
Một nhóm test destructor chỉ bằng kiểm tra log khi chương trình thoát, bạn xây unit test xác nhận resource được giải phóng ngay khi rời scope như thế nào?
Một class RAII cần bảo đảm file được đóng khi constructor của object phức hợp ném exception, bạn thiết kế fault injection ở từng bước để kiểm chứng như thế nào?
Một move assignment có thể throw ở một trong các member, bạn lập phép thử bất biến của cả source và destination sau exception như thế nào?
Một hệ thống chạy nhiều thread cùng thả shared_ptr, bạn kiểm tra race condition ở dữ liệu được trỏ tới bằng ThreadSanitizer và phân biệt với reference counting như thế nào?
Một cache dùng weak_ptr nhưng có race khi nhiều thread khởi tạo object cùng key, bạn thiết kế test contention và kiểm tra số instance được tạo như thế nào?
Một chương trình có lock-free stack tự quản lý node bằng raw pointers, bạn phân tích vấn đề memory reclamation, ABA và cách chứng minh an toàn khi đọc node như thế nào?
Một thư viện sử dụng hazard pointers hoặc epoch-based reclamation để thu hồi node, bạn xác định điều kiện object có thể thực sự được free như thế nào?
Một event handler capture raw this trong callback chạy trên thread khác, bạn phân tích race giữa hủy owner và bắt đầu callback như thế nào?
Một thư viện cho phép observer nhận raw pointer trong callback đồng bộ, bạn xác định hợp đồng nào bảo đảm pointer không bị hủy trong lúc callback thực thi như thế nào?
Một service có thread A reset unique_ptr trong khi thread B dereference raw pointer tới object đó, bạn phân tích các cơ chế đồng bộ hóa cần thiết để bảo vệ lifetime như thế nào?
Một shared_ptr cuối cùng được release trong thread khác khiến destructor lấy mutex đang được giữ ở nơi release, bạn tìm các nguy cơ deadlock và cách tách destruction khỏi critical section như thế nào?
Một ứng dụng lưu tài nguyên trong thread_local wrapper và giải phóng khi thread thoát, bạn xác định tác động của thread pool sống lâu và thứ tự hủy TLS như thế nào?
Một class dùng enable_shared_from_this để tạo callback nhưng callback có thể chạy trong destructor, bạn giải thích vì sao tạo shared ownership mới lúc object đang hủy là sai cách như thế nào?
Một job queue nhận std::function callback capture unique_ptr khiến việc copy callable thất bại với một số API, bạn đánh giá yêu cầu copyability và cách chọn wrapper hỗ trợ move-only như thế nào?
Một thư viện sử dụng raw pointer để biểu thị có thể null nhưng tài liệu không phân biệt mượn hay chuyển ownership, bạn thiết kế quy ước API hoặc annotation giúp review tốt hơn như thế nào?
Một API nhận std::span<T> cho dữ liệu đầu vào và lưu pointer để xử lý sau, bạn xác định cách thay signature để truyền quyền sở hữu thật như thế nào?
Một interface có hàm getResource() trả T* và developer không biết có cần delete, bạn xây quy ước trả borrowed reference so với unique ownership như thế nào?
Một hệ thống lưu std::string_view trong std::unordered_map với key được dựng từ buffer tạm, bạn phân tích nguy cơ key dangling và lựa chọn owned key như thế nào?
Một API tạo mới đối tượng polymorphic và trả shared_ptr<Base> dù không có nhu cầu chia sẻ, bạn đánh giá chi phí control block và khả năng chuyển sang unique_ptr<Base> như thế nào?
Một chương trình dùng std::shared_ptr cho các node của cây tài liệu có quan hệ hai chiều, bạn thiết kế sơ đồ sở hữu và quy tắc weak references để tránh cycle như thế nào?
Một thư viện chỉ dùng reference để truyền object giữa các layer nhưng một layer có thể xử lý bất đồng bộ, bạn xác định khi nào phải chuyển sang ownership rõ ràng như thế nào?
Một đoạn code có vector<T*> và một số pointer trỏ tới object ở stack, số khác là heap owned, bạn thiết kế quá trình migration tránh xóa nhầm object như thế nào?
Một API cung cấp cả borrow() và takeOwnership() cho cùng resource, bạn xác định invariant sau mỗi lời gọi và cách bảo vệ chống double ownership như thế nào?
Một class có destructor mặc định nhưng thành viên lưu raw handle cấp phát bên ngoài, bạn đánh giá khả năng thêm RAII member mà không phá ABI công khai như thế nào?
Một project có công cụ tĩnh cảnh báo dangling reference nhưng developer tắt cảnh báo vì false positive, bạn xác định quy trình triage và regression test như thế nào?
Một phiên bản thư viện mới thay đổi return type từ shared_ptr sang unique_ptr, bạn đánh giá tác động tới source compatibility và hợp đồng lifetime của consumer như thế nào?
Một API giao tiếp với Python hoặc Rust giữ object C++ native qua opaque handle, bạn xác định nơi ownership chuyển qua biên ngôn ngữ và trách nhiệm destroy như thế nào?
Một module C++ chạy trong ứng dụng nhúng có giới hạn heap và cấm phân bổ sau startup, bạn thiết kế cách khởi tạo trước và truyền memory resource vào các thành phần như thế nào?
Một ứng dụng thời gian thực xuất hiện latency spike do allocation trong callback âm thanh, bạn xây phép đo allocation hot path và cách tổ chức buffer tái sử dụng như thế nào?
Một hệ thống giữ tài nguyên ngoài như file, socket và GPU texture đồng thời, bạn thiết kế bản đồ ownership theo scope và thứ tự shutdown có thể kiểm chứng như thế nào?
Một nhóm thay mọi raw pointer bằng shared_ptr rồi hiệu năng giảm và khó xác định vòng đời object, bạn lập kế hoạch kiểm tra ownership từng boundary và lựa chọn smart pointer phù hợp như thế nào?
Một đội phải bàn giao thư viện C++ quản lý tài nguyên cho nhóm khác, bạn xác định tài liệu về copy/move policy, ownership transfer, invalidation, exception safety và teardown cần có như thế nào?
Một thư viện C++ mới được xem là an toàn bộ nhớ qua kiểm thử nhưng vẫn chứa nhiều đường đi UB khó kích hoạt, bạn xây chiến lược kết hợp code review, static analysis, sanitizers và fuzzing như thế nào?
