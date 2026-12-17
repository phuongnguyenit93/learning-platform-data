Khi thiết kế thư viện tổng quát C++ hiện đại, bạn xác định ranh giới giữa các yêu cầu về kiểu tại compile time và các bất biến cần kiểm tra lúc runtime như thế nào?
Một API generic nhận đối tượng qua T, T& và const T&, bạn phân tích các khác biệt trong template argument deduction và giới hạn thay đổi đối tượng như thế nào?
Với một biến khai báo kiểu const int, bạn giải thích vì sao suy luận T cho tham số truyền theo giá trị có thể bỏ top-level const như thế nào?
Khi truyền đối tượng const vào hàm template có tham số T&, bạn xác định T và kiểu tham số thực tế sau suy luận như thế nào?
Một thư viện có overload dùng T&& trong hàm template và Widget&& trong hàm không template, bạn giải thích lúc nào T&& là forwarding reference và lúc nào là rvalue reference ra sao?
Vì sao một biến được khai báo kiểu Widget&& lại là biểu thức lvalue khi sử dụng tên biến trong phép gọi hàm, và điều này tác động gì đến overload resolution?
Bạn phân biệt lvalue, xvalue và prvalue theo danh tính, khả năng sử dụng lại và các phép chuyển đổi hợp lệ như thế nào?
Khi một hàm trả về đối tượng tạm theo giá trị, bạn phân tích copy elision và materialization để tránh giả định rằng luôn có move constructor được gọi ra sao?
Một hàm có overload cho const Widget& và Widget&&, bạn dự đoán lựa chọn của compiler khi truyền lvalue, const lvalue và prvalue như thế nào?
Một template nhận đối số mảng qua T& trong khi overload khác nhận T theo giá trị, bạn phân tích array-to-pointer decay và khả năng giữ kích thước mảng ra sao?
Khi truyền tên hàm vào một template, bạn xác định lúc nào suy luận kiểu giữ function type và lúc nào chuyển thành function pointer như thế nào?
Một thư viện cần phân biệt kiểu gốc với kiểu tham chiếu và const-qualified type, bạn lựa chọn remove_reference, remove_cv và remove_cvref trong trường hợp nào?
Một biểu thức trả về proxy reference thay vì T&, bạn giải thích vì sao kiểm tra std::is_reference không đủ để nhận diện khả năng gán của kết quả như thế nào?
Khi một hàm generic dùng decltype(expr) để lấy kiểu của một tên biến, bạn giải thích khác biệt giữa decltype(x) và decltype((x)) trong các ngữ cảnh nào?
Một API trả về decltype(auto) từ biểu thức có dấu ngoặc, bạn đánh giá khả năng vô tình trả reference đến đối tượng cục bộ như thế nào?
Khi lambda có return type suy luận tự động với nhiều nhánh trả về các biểu thức khác cv/ref, bạn xác định lỗi suy luận và chiến lược khai báo kiểu trả về ra sao?
Một generic getter muốn giữ category của thành phần thành viên khi trả từ đối tượng lvalue hoặc rvalue, bạn thiết kế overload hoặc cách khai báo return type như thế nào?
Một object const được chuyển bằng std::move, bạn giải thích vì sao việc move có thể vẫn gọi copy constructor nếu không có overload phù hợp như thế nào?
Khi thiết kế overload cho const T&&, bạn phân tích khả năng sử dụng thực tế và nguy cơ nó làm ngạc nhiên người dùng của thư viện ra sao?
Một API generic muốn cho phép gán nhưng từ chối biểu thức chỉ đọc, bạn biểu diễn yêu cầu writable expression ở mức concept như thế nào?
Một hàm lấy địa chỉ của temporary có lifetime ngắn, bạn giải thích ranh giới lifetime extension khi gắn prvalue vào const reference như thế nào?
Khi operator* của iterator trả proxy object, bạn đánh giá cách xác định decltype(*it) và giới hạn suy luận kiểu phần tử như thế nào?
Một generic algorithm nhận đối tượng vừa movable vừa copyable, bạn phân tích lựa chọn chuyển giá trị ở API boundary mà không vô tình làm thay đổi lvalue của caller như thế nào?
Một constructor overload cho const T& và T&& hoạt động khác nhau khi truyền const rvalue, bạn xác định tập ứng viên và lựa chọn chuyển đổi như thế nào?
Bạn giải thích reference collapsing khi suy ra T là U&, U&& hoặc const U& trong mẫu T&& bằng các trường hợp cụ thể như thế nào?
Khi dùng std::forward<T>(arg) trong wrapper, bạn xác định vì sao T phải là kiểu đã suy luận từ forwarding reference thay vì kiểu bị chuẩn hóa như thế nào?
Một wrapper ghi std::move(arg) trước khi gọi hàm đích, bạn phân tích việc đánh mất lvalue category và khả năng thay đổi trạng thái đối tượng của caller ra sao?
Một hàm generic nhận đối số bằng forwarding reference nhưng chuyển tiếp cùng đối số hai lần, bạn đánh giá rủi ro tiêu thụ rvalue ở lần đầu như thế nào?
Khi viết factory với Args&&... và std::forward<Args>(args)..., bạn mô tả cách giữ cv/ref category của từng đối số trong parameter pack như thế nào?
Một wrapper áp dụng std::forward cho biến đã được biến đổi thành loại khác, bạn phân tích vì sao cần xem lại ownership và kiểu thực tế của expression ra sao?
Khi truyền initializer list dùng dấu ngoặc nhọn vào hàm template nhận T&&, bạn giải thích các hạn chế suy luận template argument và các hướng định nghĩa API ra sao?
Một forwarding constructor trong class template bắt đầu cạnh tranh với copy constructor, bạn thiết kế constraints để không chặn thao tác sao chép thông thường như thế nào?
Một generic callable wrapper dùng std::invoke để gọi pointer-to-member và lambda, bạn giải thích lý do cần hỗ trợ đa dạng callable forms như thế nào?
Khi xây hàm chuyển tiếp callable F&&, bạn xác định cách xử lý object callable có operator() ref-qualified để giữ hành vi lvalue và rvalue như thế nào?
Một thư viện có overload operator() & và operator() &&, bạn dự đoán overload nào chạy khi gọi trên named function object và temporary như thế nào?
Một hàm trả tuple các reference tới tham số chuyển tiếp, bạn đánh giá lifetime của đối số tạm và nguy cơ dangling sau khi function trả về như thế nào?
Khi so sánh std::move và std::forward trong constructor của một move-only wrapper, bạn xác định nơi dùng mỗi công cụ theo ownership contract như thế nào?
Một vector cần thêm đối tượng có move constructor có thể throw, bạn phân tích vai trò của noexcept và std::move_if_noexcept đối với exception safety như thế nào?
Một generic factory có overload nhận const T& và T&& nhưng muốn tránh nhân đôi logic, bạn đánh giá chi phí của pass-by-value kết hợp move so với forwarding như thế nào?
Khi caller truyền object lvalue vào hàm nhận universal forwarding parameter rồi wrapper lưu lại reference lâu dài, bạn xác định yêu cầu lifetime của caller như thế nào?
Một thư viện cần chuyển tiếp cv/ref category của object nguồn sang một subobject, bạn giải thích mục tiêu của các kỹ thuật forward-like trong C++23 như thế nào?
Một API trả view trỏ tới bộ nhớ của argument được chuyển tiếp, bạn phân tích lifetime khi argument là temporary và cách diễn đạt ownership trong type system ra sao?
Khi dùng std::forward<T> bên ngoài mô hình tham số T&& được suy luận, bạn xác định điều kiện nào khiến cast category không phản ánh nguồn gốc thực ra sao?
Một function wrapper phải lưu callable copy-only và move-only, bạn đánh giá khả năng sở hữu, forwarding và kiểu erasure theo những hợp đồng nào?
Khi một lambda capture object bằng reference rồi được lưu vào scheduler, bạn phân tích vì sao forwarding đúng lúc gọi không giải quyết nguy cơ dangling capture như thế nào?
Một callable generic dùng auto&& trong lambda parameter, bạn giải thích cơ chế suy luận và cách chuyển tiếp argument đến hàm được bọc như thế nào?
Một hàm template nhận variadic arguments và chuyển tiếp một số trong số đó tới nhiều hàm, bạn thiết kế cách tránh double-move và thứ tự tác dụng phụ như thế nào?
Một generic adapter cần gọi đối tượng có overload const& và && trên đối tượng callable, bạn viết chiến lược giữ category của callable thay vì luôn gọi như lvalue như thế nào?
Một class generic có member type T&& nhưng T đã là template parameter của class, bạn giải thích vì sao đây không tự động là forwarding reference ở constructor như thế nào?
Khi suy luận kiểu của auto x = expression, bạn phân biệt việc loại reference và top-level cv với kiểu khai báo bởi auto& và auto&& như thế nào?
Một hàm nhận const auto& theo abbreviated function template, bạn giải thích cách compiler suy ra tham số và ranh giới với một overload có concept ra sao?
Một developer dùng auto&& để duyệt generic range, bạn đánh giá cách nó thích nghi với proxy reference, mutable lvalue và temporary như thế nào?
Một biến khai báo decltype(auto) được khởi tạo từ phép dereference iterator, bạn xác định khi nào kết quả là reference và khi nào là value ra sao?
Khi structured binding lấy thành phần của tuple bằng auto, auto& hoặc auto&&, bạn phân tích quan hệ giữa declared binding, expression type và lifetime như thế nào?
Một API generic dùng std::decay_t để lưu argument, nhưng cần giữ const hoặc reference để phản ánh nguồn, bạn lựa chọn trait phù hợp và giải thích hệ quả như thế nào?
Một hàm template gọi sizeof trên đối số mảng và nhận kết quả khác dự đoán, bạn giải thích tác động của suy luận theo value so với reference như thế nào?
Khi return type của hàm dùng auto và decltype(auto), bạn chọn kiểu nào để ngăn vô tình trả reference đến temporary hoặc gây copy ngoài ý muốn ra sao?
Một class template có constructor nhận iterator pair và muốn suy luận element type, bạn thiết kế deduction guide hoặc constructor template để hỗ trợ CTAD như thế nào?
Một class template có explicit deduction guide và non-explicit guide, bạn phân tích ảnh hưởng tới các dạng khởi tạo trực tiếp và copy-list-initialization ra sao?
Khi sử dụng CTAD cho std::array với phần tử không đồng nhất, bạn giải thích yêu cầu suy luận phần tử chung và cách phát hiện lỗi sớm như thế nào?
Một thư viện dùng aggregate class template với CTAD trên các compiler hỗ trợ C++20, bạn kiểm tra sự khác biệt giữa aggregate deduction và custom guides như thế nào?
Một constructor template của class được dùng để tạo deduction candidate, bạn phân tích khi nào kiểu class parameter không thể suy ra chỉ từ tham số constructor ra sao?
Một alias template cho class generic được dùng ở điểm khai báo biến, bạn xác định khả năng CTAD theo chuẩn C++ đã chọn và cách ghi rõ yêu cầu tương thích ra sao?
Một factory function dùng auto return và gọi overloaded function template, bạn xác định cách suy luận return type phụ thuộc overload resolution như thế nào?
Khi một function template có parameter T* và nhận std::nullptr_t, bạn giải thích tại sao suy luận T không giống phép chuyển đổi thông thường lúc gọi hàm như thế nào?
Một template cần lấy common type của hai argument khác kiểu, bạn đánh giá std::common_type và std::common_reference cho hợp đồng trả giá trị và reference khác nhau ra sao?
Một generic algorithm nhận input iterator và output iterator, bạn xác định value_type, reference type và iterator difference type bằng các traits hoặc concepts phù hợp như thế nào?
Một class template có non-type parameter auto, bạn kiểm tra kiểu được suy ra từ literal, enum và pointer và ảnh hưởng của từng kiểu lên specialization ra sao?
Khi khai báo auto* hoặc const auto& ở điểm biên API, bạn phân tích các ràng buộc kiểu ngầm và cách diễn đạt ý định so với tự động suy luận hoàn toàn như thế nào?
Một API nhận std::span<T> từ mảng tĩnh nhưng caller truyền temporary container, bạn xác định điều kiện chuyển đổi và các rủi ro lifetime như thế nào?
Một template dùng decltype(auto) kết hợp std::get trên tuple&&, bạn xác định value category của kết quả và các trường hợp reference bị dangling ra sao?
Một hàm generic dùng conditional operator để chọn giữa hai expression có loại tham chiếu khác nhau, bạn phân tích các quy tắc tìm common type và value category kết quả như thế nào?
Một class template có default template arguments và deduction guide, bạn xác định cách compiler chọn một specialization khi caller chỉ cung cấp một vài argument ra sao?
Một developer thấy typeid của biến không phản ánh reference như dự kiến, bạn giải thích khác biệt giữa runtime type identification và kiểm tra kiểu tại compile time như thế nào?
Một generic function cần chọn overload dựa trên lvalue/rvalue category mà không dựa vào tên kiểu cụ thể, bạn thiết kế kiểm tra category bằng decltype và type traits như thế nào?
Một thư viện bổ sung overload cho std::string_view vào bộ hàm nhận string và const char*, bạn phân tích các phép chuyển đổi và khả năng tạo ambiguous call như thế nào?
Khi một lời gọi có overload nhận int, long và double, bạn giải thích cách ranking exact match, promotion và conversion ảnh hưởng tới kết quả như thế nào?
Một hàm generic và một hàm không template đều match argument, bạn phân tích khi nào quy tắc ưu tiên non-template chỉ áp dụng sau khi so sánh conversion sequences như thế nào?
Một class định nghĩa conversion operator và converting constructor, bạn kiểm tra các chuyển đổi user-defined có thể tạo overload ambiguous theo ngữ cảnh ra sao?
Một lời gọi có overload nhận const T& và T&& nhưng argument là const lvalue, bạn phân tích viable candidates và conversion ranking như thế nào?
Một thư viện thêm overload template nhận bất kỳ T nào, làm thay đổi hàm được chọn cho lời gọi trước đây vốn dùng conversion; bạn đánh giá rủi ro tương thích source như thế nào?
Một hàm template có hai parameter cùng kiểu T nhưng caller truyền int và double, bạn giải thích lý do suy luận T có thể thất bại trước bước conversion như thế nào?
Một API định nghĩa overload cho std::initializer_list và overload cho vector, bạn phân tích đặc điểm ưu tiên list-initialization và nguy cơ chọn hàm ngoài dự kiến ra sao?
Khi braced initializer có narrow conversion, bạn giải thích cách lỗi narrowing khác với overload được chọn bằng các phép chuyển đổi thông thường như thế nào?
Một lời gọi đến template có default argument và overload khác có đủ tham số, bạn xác định ứng viên khả thi và thứ tự quyết định kết quả như thế nào?
Một class có constructor explicit và non-explicit, bạn dự đoán các dạng direct initialization, copy initialization và list initialization ảnh hưởng thế nào?
Một overloaded operator được định nghĩa ở namespace của kiểu đối số nhưng không được import rõ ràng, bạn giải thích vai trò của argument-dependent lookup như thế nào?
Một wrapper gọi swap cho hai đối tượng generic, bạn thiết kế cách phối hợp using std::swap với unqualified call để hỗ trợ customization theo ADL như thế nào?
Một developer khai báo hàm trong namespace của template definition, nhưng một type được khai báo muộn ở namespace của argument; bạn phân biệt ordinary lookup và ADL ở thời điểm instantiation như thế nào?
Một overloaded operator liên quan hidden friend được định nghĩa trong class, bạn giải thích vì sao ADL tìm thấy nó nhưng ordinary lookup không nhất thiết tìm thấy như thế nào?
Một thư viện gọi begin(x) và end(x) không đủ kiểm soát khi container có customization, bạn đánh giá cách sử dụng ranges customization point objects như thế nào?
Khi một lời gọi có cả member operator và non-member operator phù hợp, bạn phân tích tập candidate và quy tắc chọn overload như thế nào?
Một overload set chứa template constrained và template unconstrained với cùng tham số, bạn giải thích cách constraints ảnh hưởng đến khả năng được chọn ra sao?
Hai constrained overload đều chấp nhận cùng một kiểu, nhưng compiler chọn overload chuyên biệt hơn; bạn phân tích partial ordering và subsumption như thế nào?
Một overload có constraint logically mạnh hơn nhưng được viết thành biểu thức không chia sẻ atomic constraints, bạn giải thích vì sao subsumption có thể không xảy ra như mong đợi ra sao?
Một hàm template overload cho integral và floating-point, bạn thiết kế constraints để hành vi được mô tả rõ hơn so với kiểm tra if constexpr trong thân hàm như thế nào?
Một API có overload cho function pointer và callable object, bạn phân tích khả năng matching của lambda không capture và lambda có capture như thế nào?
Một template chuyển tiếp bất kỳ argument nào và trở thành match tốt hơn overload dành cho const char*, bạn đánh giá cách giới hạn generic overload để tránh nuốt lời gọi như thế nào?
Một hàm template định nghĩa ở header và có dependent function call, bạn phân tích các thành phần của two-phase name lookup như thế nào?
Một developer mong tên hàm mới được khai báo sau template definition được ordinary lookup tìm thấy lúc instantiation, bạn giải thích giới hạn này như thế nào?
Một call site có hai namespace mở rộng bằng using directive khiến unqualified function call ambiguous, bạn xác định cách thay đổi qualification hoặc API để ổn định resolution ra sao?
Một interface generic chọn overload cho pointer-to-member function, bạn dùng std::invoke hoặc callable traits để giảm nhầm lẫn cách gọi như thế nào?
Một class template có cả member function template và non-template overload, bạn dự đoán việc explicit template arguments thay đổi tập hàm khả thi như thế nào?
Khi overload set chứa deleted function phù hợp nhất, bạn giải thích vì sao compiler không nhất thiết chọn overload kém hơn để tránh lỗi deleted ra sao?
Một developer dùng = delete cho overload nhận con trỏ để cấm API nguy hiểm, bạn phân tích các lời gọi null pointer và implicit conversion sẽ bị tác động như thế nào?
Một thư viện cung cấp operator<=> cùng một số relational operators, bạn phân tích candidate được viết lại và tác động tới overload resolution ở C++20 ra sao?
Một lời gọi tới function template thất bại trong substitution và overload khác vẫn được chọn, bạn phân biệt SFINAE với lỗi thực sự khi instantiate function body như thế nào?
Một function template dùng trailing return type phụ thuộc expression không hợp lệ cho T, bạn giải thích immediate context quyết định khả năng SFINAE như thế nào?
Một template class có static_assert trong body để cấm kiểu không hỗ trợ, nhưng overloaded function vẫn được chọn trước khi assertion xuất hiện; bạn phân biệt kiểm tra eligibility và kiểm tra khi instantiate body ra sao?
Một thư viện cũ dùng enable_if để loại overload với kiểu không hỗ trợ, bạn so sánh cách biểu đạt bằng requires clause và mức rõ ràng của diagnostics như thế nào?
Một function template có default template parameter làm điều kiện SFINAE, bạn phân tích trường hợp hai overload trở thành redeclaration khi signature tương đương như thế nào?
Khi muốn phát hiện liệu một kiểu có hàm serialize phù hợp, bạn lựa chọn detection idiom hay requires expression và xác định chính xác expression nào được kiểm tra ra sao?
Một template không gọi được member function vì member đó là dependent name, bạn giải thích lúc nào cần từ khóa template sau toán tử . hoặc -> như thế nào?
Một khai báo kiểu lồng trong dependent scope không được nhận diện là type, bạn phân tích vai trò của typename và các trường hợp compiler có thể tự suy ra ra sao?
Một class template có tên thành viên vừa có thể là biến vừa có thể là kiểu phụ thuộc, bạn xác định cách viết sao cho không mơ hồ tại thời điểm parse như thế nào?
Khi một dependent base class có member được kế thừa nhưng lookup ở template definition không tìm thấy, bạn giải thích cách dùng this-> hoặc qualification như thế nào?
Một thư viện chuyên biệt hóa template cho std::vector<T> nhưng không nhận match với const std::vector<T>&, bạn phân biệt pattern matching của specialization và type normalization như thế nào?
Một class template có primary template và partial specializations cho pointer, reference và const, bạn phân tích thứ tự chọn specialization khi nhiều mẫu cùng phù hợp như thế nào?
Một team muốn partial specialize function template để thay hành vi cho pointer type, bạn giải thích hạn chế của function template partial specialization và các phương án overload ra sao?
Một explicit specialization của function template được khai báo sau một số điểm sử dụng, bạn xác định yêu cầu khai báo trước instantiation và rủi ro ODR như thế nào?
Một class template định nghĩa static data member trong header, bạn đánh giá lựa chọn inline variables để tránh định nghĩa trùng khi nhiều translation units cùng include như thế nào?
Một generic library có nhiều version của thuật toán cho integral, floating và custom numeric type, bạn chọn overloads, specialization hay policy customization theo mục tiêu nào?
Một project lớn có thời gian biên dịch tăng do template instantiation lặp ở nhiều translation units, bạn đánh giá explicit instantiation và tổ chức mã nguồn như thế nào?
Một function template được đặt định nghĩa trong .cpp và consumer gặp unresolved external khi dùng kiểu mới, bạn giải thích mô hình instantiation và cách đóng gói thư viện như thế nào?
Một class template dùng implementation detail có yêu cầu compile time nhưng không báo lỗi rõ khi kiểu unsupported, bạn xác định vị trí requires/static_assert để cải thiện diagnostic như thế nào?
Một biến constexpr phụ thuộc phép tính không hợp lệ cho một số T, bạn giải thích vì sao một lỗi trong variable template instantiation có thể khác SFINAE của hàm như thế nào?
Một function template với điều kiện if constexpr bỏ nhánh không dùng, bạn phân biệt discarded statement với mã hoàn toàn không hợp lệ cho mọi specialization như thế nào?
Khi viết generic adapter cho container không có member size(), bạn kiểm tra tính hợp lệ bằng requires thay vì dựa vào exception lúc runtime như thế nào?
Một traits class có biến value mặc định và specialization cho một số kiểu, bạn đánh giá cách chuyển sang variable template cùng yêu cầu tránh lỗi specialization trùng ra sao?
Một thư viện dùng recursive template metaprogramming để xử lý type list dài, bạn đánh giá giới hạn instantiation depth và các cách đơn giản hóa ra sao?
Một concept yêu cầu T hỗ trợ toán tử cộng, nhưng kết quả cộng phải chuyển được sang kiểu mong đợi; bạn biểu diễn simple requirement và compound requirement khác nhau như thế nào?
Một concept chỉ kiểm tra có begin/end nhưng generic algorithm cần multi-pass traversal, bạn phân biệt kiểm tra cú pháp với semantic requirements của forward range ra sao?
Một concept yêu cầu biểu thức có kiểu trả về đúng T, bạn dùng std::same_as trong trailing requirement khác gì std::convertible_to như thế nào?
Một API chỉ chấp nhận callable không ném exception, bạn biểu diễn noexcept requirement trong requires expression và diễn giải giới hạn bảo đảm ra sao?
Một concept yêu cầu nested type value_type, bạn viết type requirement và phân biệt với kiểm tra expression tạo đối tượng kiểu đó như thế nào?
Một template cần yêu cầu hai kiểu có common_reference phù hợp, bạn đánh giá khi nào dùng concept chuẩn thay vì tự viết biểu thức kiểm tra như thế nào?
Một concept kiểm tra std::movable nhưng kiểu thực tế thỏa cú pháp và không giữ semantics của move, bạn giải thích ranh giới compiler kiểm tra được và hợp đồng phải tài liệu hóa ra sao?
Một nhóm định nghĩa Serializable chỉ bằng việc tồn tại serialize(x), nhưng phương thức có thể trả kiểu khác hoặc làm tác dụng phụ bất ngờ; bạn thiết kế concept và semantic documentation như thế nào?
Khi một constraint chứa biểu thức &&, bạn phân tích short-circuit của constraint satisfaction và cách nó bảo vệ biểu thức chỉ hợp lệ sau điều kiện trước như thế nào?
Một requires expression có parameter list thử biểu thức với T& và const T&, bạn lựa chọn kiểu đối số để biểu diễn đúng yêu cầu mutable hay read-only như thế nào?
Một generic algorithm dùng std::integral để giới hạn loại đầu vào, nhưng bool cũng là integral và không có ý nghĩa trong thuật toán, bạn bổ sung ràng buộc theo nghiệp vụ như thế nào?
Một constrained auto variable nhận giá trị là pointer và concept yêu cầu kiểu trỏ tới số nguyên, bạn xác định kiểu được constraint áp dụng vào điểm nào của suy luận ra sao?
Một class template được constraint bằng concept trong khai báo, bạn phân tích thời điểm kiểm tra constraint khi dùng alias hoặc incomplete type như thế nào?
Hai function templates có cùng tham số nhưng một dùng requires clause trên khai báo và một dùng requires expression trong return type, bạn so sánh tác động lên overload participation và diagnostic như thế nào?
Một overloaded API có Printable và Streamable concepts có điều kiện tương đương về logic nhưng định nghĩa độc lập, bạn giải thích vì sao việc tái sử dụng concept có thể giúp subsumption như thế nào?
Khi viết concept từ nhiều concept nhỏ, bạn xác định cách dùng conjunction/disjunction để giữ các atomic constraints nhất quán như thế nào?
Một concept tham số hóa theo hai kiểu T, U và generic algorithm cần so sánh chúng, bạn thiết kế ràng buộc mối quan hệ thay vì hai ràng buộc đơn lẻ như thế nào?
Một generic converter cần trả về giá trị convertible nhưng không cần same type, bạn chọn quan hệ concept nào và kiểm thử những chuyển đổi ngầm không mong muốn ra sao?
Một API tạo container mới từ range, bạn lựa chọn std::ranges concepts để yêu cầu iterator/sentinel và kiểm soát category của range đầu vào như thế nào?
Một function template có nhiều constraint và lỗi build từ kiểu consumer rất khó đọc, bạn tổ chức named concepts và static assertions để thông báo hợp đồng rõ ràng như thế nào?
Một concept dùng requires expression để kiểm tra gọi hàm ở namespace của kiểu, bạn giải thích cách ADL ảnh hưởng tới khả năng thỏa concept như thế nào?
Một function constrained vừa có overload template fallback vừa có overload riêng cho kiểu A, bạn xác định thứ tự overload resolution nếu cả hai ứng viên khả thi như thế nào?
Một thư viện giới hạn template bằng std::regular, nhưng một kiểu có operator== hợp lệ lại không đạt concept do khả năng default construction, bạn phân tích semantic contract của concept như thế nào?
Một concept yêu cầu sortable range nhưng phép sort thay đổi dữ liệu, bạn phân biệt std::sortable và khả năng ghi qua iterator để chống dùng read-only range như thế nào?
Một callable có overload operator() chỉ hoạt động trên lvalue object, bạn kiểm tra invocable trên F&, const F& và F&& để biểu đạt hợp đồng như thế nào?
Một concept xử lý loại số lượng cần cả phép cộng và thứ tự toàn phần, bạn lựa chọn concept chuẩn hoặc yêu cầu tùy chỉnh mà không ràng buộc quá mức như thế nào?
Một generic library đưa requires vào mọi overload nhưng compiler báo ambiguous với concept trùng logic, bạn lập quy trình kiểm tra atomic constraint identity và subsumption như thế nào?
Một API cần tùy biến thuật toán bởi người dùng, bạn phân tích trade-off giữa concept bắt buộc, customization point và fallback overload theo khả năng mở rộng ra sao?
Một concept dùng static_assert để báo lỗi bên trong definition và bất ngờ làm compile fail thay vì trả false khi kiểm tra, bạn xác định cấu trúc requirement phù hợp ra sao?
Một thư viện cần đồng thời hỗ trợ C++17 và C++20 với concepts chỉ sẵn ở C++20, bạn thiết kế lớp tương thích và kiểm thử các compiler ra sao?
Khi một range algorithm nhận parameter pack Ts..., bạn xác định cách fold over constraints để yêu cầu tất cả đối số đều hỗ trợ thao tác cần thiết như thế nào?
Một variadic template phải thực hiện cùng hành động cho từng argument, bạn viết fold expression và phân tích hướng gấp trái/phải ảnh hưởng kết quả như thế nào?
Một fold expression dùng toán tử trừ vốn không kết hợp, bạn giải thích vì sao fold trái và fold phải cho kết quả khác nhau như thế nào?
Một generic function tạo chuỗi log từ nhiều giá trị, bạn xác định thứ tự evaluation và side effects khi dùng fold với toán tử comma như thế nào?
Một function template dùng fold với parameter pack rỗng, bạn phân tích các identity được chuẩn hỗ trợ và cách thiết kế initial value trong binary fold ra sao?
Một thư viện trước đây dùng recursive variadic templates để gộp kết quả, bạn đánh giá lợi ích và giới hạn khi chuyển sang fold expressions như thế nào?
Một API nhận hai parameter packs và developer muốn mở rộng chúng song song, bạn phân tích quy tắc cùng độ dài và các phương án thiết kế khi chúng không bằng nhau như thế nào?
Một generic utility cần gọi function cho từng phần tử của tuple, bạn mô tả cách kết hợp std::apply hoặc index_sequence mà vẫn giữ value category như thế nào?
Một factory tạo std::array từ pack các expression khác kiểu, bạn xác định ràng buộc common element type và xử lý empty pack như thế nào?
Một type list template cần chọn phần tử thứ N ở compile time, bạn so sánh tuple_element với recursive specialization theo khả năng đọc và thời gian biên dịch như thế nào?
Một class generic kế thừa nhiều base handlers từ parameter pack và dùng using Bases::operator()..., bạn giải thích cách hình thành overload set cho visitor như thế nào?
Một visitor cho std::variant dùng overloaded lambdas nhưng thiếu một loại alternative, bạn thiết kế compile-time checks để phát hiện thiếu nhánh như thế nào?
Một template pack expansion tạo nhiều base classes cùng loại và gây duplicate base error, bạn phân tích ràng buộc uniqueness và cách xử lý hợp đồng input như thế nào?
Một API tạo callback wrapper từ nhiều callable và dùng perfect forwarding, bạn xác định khi nào cần decay-copy callable để giữ ownership sau khi constructor kết thúc như thế nào?
Một generic utility dùng index_sequence để duyệt tuple nhưng viết hai lần logic cho lvalue và rvalue tuple, bạn thiết kế forwarding cho tuple và element access như thế nào?
Một fold expression kiểm tra tất cả giá trị bằng && và có hàm kiểm tra kèm side effect, bạn giải thích short-circuit và tác động tới thứ tự gọi như thế nào?
Một generic algorithm tạo nhiều kết quả trong parameter pack và muốn bảo đảm thứ tự ghi log, bạn lựa chọn phép gấp hoặc initializer list theo tiêu chí nào?
Một hàm nhận std::integer_sequence để tạo lookup table ở compile time, bạn mô tả cách tách sinh chỉ số và tính toán giá trị như thế nào?
Một class template nhận một template template parameter để tùy chọn container, bạn phân tích sự khác nhau so với nhận type hoặc policy object như thế nào?
Một library expose một metafunction có kết quả type qua typedef, bạn so sánh cách sử dụng alias template và type traits để giảm cú pháp phụ thuộc typename như thế nào?
Một generic parser dùng std::index_sequence để unpack tuple nhưng số trường được xác định lúc runtime, bạn giải thích ranh giới giữa cấu trúc compile time và dữ liệu runtime như thế nào?
Một template algorithm dùng if constexpr để chọn giữa thao tác cho pointer và iterator, bạn xác định cách ràng buộc mỗi nhánh và tránh instantiation không hợp lệ như thế nào?
Một function constexpr được gọi cả lúc compile time và runtime, bạn mô tả điều kiện để biểu thức lời gọi thực sự là constant expression như thế nào?
Một hàm được đánh dấu constexpr nhưng nhận dữ liệu nhập từ stdin, bạn giải thích tại sao nó không tự động được đánh giá tại compile time như thế nào?
Một API phải bảo đảm giá trị được tính ở thời điểm biên dịch, bạn phân biệt consteval function với constexpr function theo ngữ cảnh gọi như thế nào?
Một library dùng constinit cho biến static và cho rằng biến đó trở thành immutable, bạn giải thích mục tiêu initialization và sự khác nhau với const như thế nào?
Một constexpr constructor được dùng để tạo object mà không phải literal-type phù hợp trong phiên bản chuẩn cũ, bạn phân tích giới hạn theo C++ standard và công cụ build như thế nào?
Một hàm consteval có thể bị gọi gián tiếp qua wrapper generic, bạn xác định ranh giới immediate invocation và những trường hợp cần cấu trúc API khác như thế nào?
Một thuật toán constexpr cần cấp phát bộ nhớ tạm khi tính bảng dữ liệu, bạn đánh giá giới hạn dynamic allocation và giải phóng trong constant evaluation theo chuẩn được chọn như thế nào?
Một chương trình xây bảng tra cứu bằng lambda constexpr và dùng nó trong nhiều translation units, bạn xác định cách đặt inline constexpr variable và kiểm tra ODR như thế nào?
Một thư viện dùng constexpr để tính checksum lúc compile time nhưng đầu vào thực tế chỉ được biết khi chạy, bạn thiết kế hàm dùng chung cho cả hai thời điểm như thế nào?
Một function dùng std::is_constant_evaluated để chọn chiến lược khác khi biên dịch và khi chạy, bạn xác định rủi ro hai nhánh cho kết quả hoặc semantics khác nhau ra sao?
Một codebase hỗ trợ C++23 và dùng if consteval, bạn so sánh sự khác biệt với if constexpr và nhu cầu phân nhánh theo ngữ cảnh đánh giá như thế nào?
Một phép tính compile time có thể chia cho zero với một giá trị đầu vào, bạn thiết kế diagnostics hoặc constraints để báo lỗi rõ thay vì template backtrace dài như thế nào?
Một thư viện tính kích thước buffer bằng constexpr nhưng giá trị phụ thuộc cấu hình runtime, bạn xác định ranh giới dùng std::array và container động như thế nào?
Một phép tính constexpr recursive chạy quá giới hạn bước của compiler, bạn tìm nguyên nhân và thiết kế thuật toán compile time ít tốn tài nguyên như thế nào?
Một project xây bảng lookup lớn tại compile time làm thời gian build tăng mạnh, bạn cân nhắc compile-time computation so với runtime initialization dựa trên chỉ số nào?
Một consteval function phân tích format string và trả metadata kiểu, bạn mô tả cách biểu diễn dữ liệu đầu vào phải là constant expression và dùng kết quả cho type checking như thế nào?
Một class template sử dụng string literal làm non-type template argument trực tiếp và bị giới hạn cú pháp, bạn đánh giá kỹ thuật structural wrapper để hỗ trợ giá trị dạng chuỗi như thế nào?
Một thư viện dùng template non-type parameter có kiểu float trong C++20, bạn phân tích danh tính specialization và các hệ quả của phép so sánh giá trị floating point ra sao?
Một template nhận enum làm non-type argument để chọn chính sách compile time, bạn đánh giá ưu điểm so với việc truyền enum như function parameter runtime như thế nào?
Một class template nhận con trỏ hàm làm non-type template parameter, bạn xác định giới hạn linkage, identity và khả năng dùng function pointer để tạo specialization như thế nào?
Một template dùng auto non-type parameter và caller truyền các literal có kiểu khác nhau nhưng giá trị bằng nhau, bạn xác định vì sao chúng có thể tạo specialization khác nhau như thế nào?
Một library dùng giá trị class type làm non-type template argument, bạn giải thích yêu cầu structural type và các hạn chế đối với thành phần private hoặc mutable ra sao?
Một template có parameter pack chứa giá trị compile time dùng để lập bảng chuyển trạng thái, bạn đánh giá cách kiểm tra trùng giá trị và xây bảng tra cứu như thế nào?
Một team dùng pointer đến string literal làm non-type argument và gặp lỗi không hợp lệ, bạn xác định quy tắc đối tượng được phép làm template argument và lựa chọn biểu diễn khác ra sao?
Một generic algorithm cần chọn policy bằng compile-time tag, bạn so sánh tag dispatch, if constexpr và constrained overload theo khả năng mở rộng như thế nào?
Một API mã hóa một kích thước vector trong kiểu template, nhưng kích thước đầu vào chỉ được đọc lúc runtime, bạn xác định giới hạn và thiết kế giao diện thay thế như thế nào?
Một thư viện dùng integer template parameter làm unrolling factor, khiến số specialization tăng nhanh, bạn đo code bloat và quyết định giới hạn tập giá trị hỗ trợ ra sao?
Một class generic chọn alignment bằng non-type template argument nhưng giá trị không phải lũy thừa của hai, bạn thiết kế constraint hoặc static assertion để báo lỗi ra sao?
Một template dùng fixed_string như một NTTP để xác định trường cấu hình, bạn phân tích rủi ro lộ thông tin ở biểu tượng binary và tính ổn định của API như thế nào?
Một generic parser muốn gắn tên trường vào kiểu bằng compile-time string, bạn đánh giá tính đáng đọc của lỗi compiler và khả năng mở rộng thư viện như thế nào?
Một library tạo nhiều phiên bản compile-time của cùng thuật toán theo cờ boolean, bạn xác định khi nào các cờ kết hợp gây bùng nổ instantiation và nên dùng runtime branching như thế nào?
Một nhóm đưa mọi điều kiện nghiệp vụ vào template parameter để đạt zero-cost abstraction, bạn đánh giá trade-off về thời gian build, kích thước binary và độ phức tạp debugging như thế nào?
Một thư viện xử lý kiểu số tự định nghĩa nhưng overload chỉ hỗ trợ builtin arithmetic, bạn thiết kế concept và customization point để mở rộng mà không sửa thuật toán lõi như thế nào?
Một generic API cần giữ tương thích source với consumer C++17 trong khi team muốn thêm overload constrained ở C++20, bạn xác định chiến lược conditional compilation và kiểm thử như thế nào?
Một library công khai helper alias làm implementation detail, khiến consumer bắt đầu dùng trực tiếp helper đó, bạn thiết kế ranh giới public API để tránh khóa chặt chi tiết metaprogramming ra sao?
Một overload được thêm vào phiên bản mới và làm thay đổi lựa chọn của một lời gọi trước đó mà không báo lỗi, bạn xây phép thử tương thích overload resolution cho consumer như thế nào?
Một compiler báo ambiguous giữa hai constrained templates, bạn hướng dẫn nhóm thu nhỏ testcase và đối chiếu conversion ranking, deduction, subsumption theo trình tự nào?
Một function template chấp nhận mọi T nhưng lỗi sâu trong body khi type thiếu thao tác, bạn cải thiện điểm phát hiện lỗi bằng concept và ví dụ diagnostic như thế nào?
Một library muốn hạn chế người dùng chuyên biệt hóa một traits không được hỗ trợ, bạn xác định quy tắc cho phép customization và trách nhiệm tài liệu hóa như thế nào?
Một codebase gặp lỗi khác nhau giữa GCC, Clang và MSVC khi instantiate một template, bạn thiết kế ma trận compiler/standard và quy trình tạo minimal reproducer như thế nào?
Một team thấy bản Debug hoạt động nhưng bản Release thay đổi kết quả của generic algorithm, bạn kiểm tra undefined behavior, object lifetime và giả định tối ưu hóa như thế nào?
Một generic function dùng forwarding reference nhưng trả reference từ một local temporary, bạn thiết kế phép kiểm lifetime bằng compiler warnings, sanitizers và unit tests ra sao?
Một thư viện khẳng định zero allocation cho generic adapter nhưng capture callable bằng type erasure gây cấp phát trong một số trường hợp, bạn đặt benchmark và hợp đồng hiệu năng như thế nào?
Một class template dùng nhiều constexpr branches khiến generated code rất lớn dù runtime nhanh, bạn thu thập bằng chứng từ object size và instantiation reports để cân nhắc thiết kế như thế nào?
Một library generic cần phát hành dạng header-only nhưng thời gian build của consumer tăng nhiều phút, bạn cân nhắc modules, explicit instantiation và phân chia API như thế nào?
Một API sử dụng concepts để kiểm tra type nhưng docs không mô tả semantic assumptions như equality consistency, bạn xây tài liệu và property-based tests để bảo vệ hợp đồng như thế nào?
Một thư viện muốn hỗ trợ cả std::vector<T> và user-defined range có proxy references, bạn thiết kế constraints và tests để không ngầm giả định T& trong mọi phép dereference như thế nào?
Một wrapper chuyển tiếp đối số tới callable và phải bảo đảm exception safety khi move-only objects được tiêu thụ, bạn xác định ownership boundary và thứ tự thao tác như thế nào?
Một package C++ generic có nhiều compile-time tests nhưng ít runtime tests, bạn phân chia static_assert, compilation-failure tests và execution tests theo mục tiêu nào?
Một module dùng hidden friends để mở rộng operator cho kiểu thư viện nhưng việc import module thay đổi lookup, bạn phân tích ADL, visibility và test tương thích như thế nào?
Một thay đổi trong concept làm hàng trăm template instantiations thất bại ở consumer, bạn xây chiến lược versioning và công cụ tìm nơi vi phạm constraint ra sao?
Một dự án có nhiều overload cho container const/mutable và lvalue/rvalue, bạn đánh giá cách xây ma trận lời gọi để xác nhận đúng return type và value category như thế nào?
Một API generic cần tuân thủ exception neutrality nhưng constraint chỉ kiểm tra syntax, bạn xác định phần nào thuộc compile-time contract và phần nào phải đo bằng runtime tests như thế nào?
Một library sử dụng std::ranges nhưng một số user-defined iterator không thỏa concept vì post-increment hoặc sentinel, bạn thiết kế phép kiểm nhỏ để tìm requirement không đạt như thế nào?
Một nhóm muốn thêm std::forward_like của C++23 nhưng một số compiler/standard library chưa cung cấp đầy đủ, bạn xác định feature detection và fallback dựa trên điều kiện nào?
Một thư viện chỉ cho phép thuật toán constexpr khi dùng type chuyên biệt, bạn phân tích cách cấu hình feature support theo ngôn ngữ, thư viện chuẩn và phiên bản compiler ra sao?
Một team duy trì một tập API generic qua nhiều phiên bản C++ và nhiều kiến trúc, bạn thiết kế regression suite kết hợp compile-time type assertions, compile-fail cases và runtime semantic checks như thế nào?
Một đội bàn giao thư viện template phức tạp cho nhóm khác, bạn xác định tài liệu về constraints, instantiation rules, overload customization, category preservation và compile-time cost cần có như thế nào?
