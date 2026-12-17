Một nhóm xây dựng hàm max_value tổng quát nhận hai đối số cùng kiểu T; lời gọi với int và double thất bại suy luận mẫu dù cả hai chuyển đổi số được, khiến nhóm cần xem lại hợp đồng kiểu đầu vào.
Một thư viện logging có hàm template nhận const T& và một overload nhận std::string_view; khi truyền chuỗi literal, lời gọi chọn đường xử lý khác dự tính và định dạng log không nhất quán.
Một hàm tiện ích nhận đối số T theo giá trị để lưu vào bộ đệm; khi truyền mảng ký tự và hàm callback, kiểu suy luận bị suy giảm thành con trỏ, làm mất thông tin kích thước và chữ ký mong đợi.
Một thư viện muốn suy luận kích thước mảng tĩnh qua tham số tham chiếu T(&)[N], nhưng bản overload nhận con trỏ được chọn ở một vài điểm gọi, khiến kiểm tra biên lúc biên dịch không hoạt động.
Một API trích xuất kiểu phần tử của container từ tham số const T&, nhưng muốn giữ đặc tính const, reference của phần tử; nhóm phát hiện auto, decltype và kiểu thực tế có thể cho kết quả khác nhau.
Một lớp wrapper template giữ một đối tượng có constructor tường minh, nhưng sau khi bổ sung constructor từ kiểu khác, lời gọi khởi tạo bằng dấu ngoặc nhọn không còn chọn overload như trước.
Một hàm generic dùng std::initializer_list để tạo dãy, nhưng khi gọi với các phần tử có kiểu không đồng nhất, compiler không suy luận được một kiểu chung và sinh lỗi khó giải thích.
Một thư viện toán học có hai hàm template dùng tham số không kiểu cho độ dài vector và kích thước ma trận; khi dữ liệu runtime được truyền làm template argument, mã không thể biên dịch dù giá trị có vẻ hợp lệ.
Một đội dùng template template parameter để nhận kiểu container nhưng không tính tới tham số allocator mặc định của std::vector; một số container hợp lệ bị loại khỏi API tổng quát.
Một lớp Matrix có partial specialization cho kiểu phần tử bool, nhưng bản chuyên biệt thay đổi cách lưu trữ và trả tham chiếu; code chung phụ thuộc T& bắt đầu thất bại ở trường hợp bool.
Một thư viện tạo traits để nhận biết con trỏ thô và smart pointer; specialization trùng lắp khiến std::unique_ptr rơi vào nhánh không mong muốn trong code phân bổ tài nguyên.
Một hàm template có định nghĩa chỉ đặt trong tệp .cpp, trong khi nhiều translation unit gọi với kiểu khác nhau; build một mục tiêu thành công nhưng liên kết thư viện khác báo undefined reference.
Một nhóm muốn cung cấp explicit instantiation cho những kiểu số được hỗ trợ; khi khách hàng thêm kiểu tùy biến, mã header chỉ có khai báo template và không có định nghĩa để tạo instance mới.
Một thư viện generic đặt các specialization vào những translation unit khác nhau; thứ tự nhìn thấy specialization và implicit instantiation thay đổi giữa build, dẫn đến kết quả biên dịch không ổn định.
Một đội dùng constexpr biến template để lưu hệ số tính toán, nhưng mỗi translation unit lại có cấu hình macro khác nhau; các biểu thức tưởng như giống nhau không còn tuân thủ một định nghĩa nhất quán.
Một hàm generic được gọi với std::vector<bool>::reference, nhưng code giả định phần tử trả về là bool&; proxy reference làm lỗi gán và mất tương thích với container đặc biệt.
Một thư viện muốn hỗ trợ iterator thay vì chỉ vector, nhưng hàm sử dụng phép trừ và truy cập bằng chỉ số trên mọi iterator; lời gọi với std::list thất bại rất sâu trong quá trình instantiate.
Một API in giá trị dùng cú pháp operator<< trong hàm template được định nghĩa trước kiểu khách hàng; overload do khách hàng khai báo sau đó không được tìm thấy như nhóm mong muốn.
Một nhóm có hàm swap generic trong namespace riêng và muốn ưu tiên swap chuyên biệt của kiểu người dùng; lời gọi có qualifier cố định bỏ qua overload có thể được tìm bằng ADL.
Một lớp template kế thừa dependent base class, nhưng method truy cập thành viên base không đủ định danh; compiler báo không thấy tên dù ở một lớp base cụ thể member tồn tại.
Một thư viện serialization dùng typename cho tên kiểu phụ thuộc, nhưng một biểu thức khác thiếu từ khóa template khi gọi member template của dependent object; chỉ một số compiler phát hiện lỗi rõ ràng.
Một hàm generic khai báo tham số U với giá trị mặc định nhưng dùng biểu thức phụ thuộc trong return type; việc suy luận không thể diễn ra từ kiểu trả về theo cách nhóm API đang kỳ vọng.
Một component của thư viện áp dụng default template parameter cho kiểu policy, rồi thêm overload nhận policy object; các lời gọi trước đây thiếu đối số bắt đầu trở nên mơ hồ giữa hai cách cung cấp policy.
Một hàm xử lý dãy trả về decltype(auto) từ biểu thức truy cập phần tử; ở trường hợp container tạm thời, caller giữ tham chiếu đến dữ liệu đã hết vòng đời và gặp lỗi khó tái hiện.
Một thư viện generic dùng std::common_type_t để gộp kết quả giữa hai toán hạng tùy biến; có cặp kiểu không có common type nên lỗi instantiate xuất hiện trong lớp helper không liên quan.
Một nhóm triển khai phép cộng vector bằng function template duy nhất, nhưng đối số là các biểu thức proxy có conversion operator; kết quả suy luận T khác kiểu số mong đợi trong phép tính.
Một template class có static data member được định nghĩa trong header không đúng cách; khi nhiều ứng dụng liên kết vào shared library, dự án gặp lỗi nhiều định nghĩa hoặc ODR.
Một đội muốn giữ ABI của thư viện khi thay nội bộ kiểu container, nhưng phần chi tiết template được export trực tiếp trong public header; thay đổi implementation kéo theo rebuild hàng trăm client.
Một dự án có ba lớp allocator policy khác nhau và chọn bằng partial specialization; một cấu hình thuộc cả hai tập điều kiện làm compiler không biết specialization nào chuyên biệt hơn.
Một hàm callback generic nhận cả lambda có operator() mutable và lambda const; khi gọi từ wrapper có const operator(), một số callback không thể được thực thi dù cú pháp lambda hợp lệ.
Một thư viện cần chấp nhận callable có overload operator() cho nhiều kiểu; việc suy ra chữ ký qua &T::operator() trở nên mơ hồ với functor có nhiều overload hoặc template call operator.
Một lớp wrapper generic muốn bảo toàn trạng thái của callable giữa các lần gọi, nhưng sao chép std::function hoặc callback theo giá trị khiến trạng thái bên trong không thay đổi ở đối tượng gốc.
Một API làm việc với std::span muốn nhận vector và mảng mà không cấp phát, nhưng caller truyền container tạm thời rồi giữ span ngoài scope; dữ liệu được tham chiếu đã không còn sống.
Một thư viện generic trả về view lười trên một chuỗi tạm thời; API biên dịch bình thường nhưng iterator trong view giữ tham chiếu tới nguồn đã bị hủy trước khi vòng lặp bắt đầu.
Một nhóm đóng gói template library vào module C++20, nhưng những template và specialization cần cho downstream không được export đúng phạm vi; client import module gặp lỗi ở lần instantiation đầu tiên.
Một thư viện generic khai báo hàm sort cho mọi range, nhưng thao tác so sánh và hoán đổi chỉ được kiểm tra khi thân template được instantiate; người dùng nhận hàng trăm dòng lỗi thay vì điều kiện ràng buộc dễ hiểu.
Một nhóm dùng std::integral để giới hạn tham số của hàm thống kê, nhưng kiểu enum class của khách hàng không được chấp nhận dù giá trị nền là số nguyên; API chưa xác định rõ khái niệm kiểu số.
Một API overload xử lý giá trị số cho std::integral và std::floating_point; kiểu số thập phân tùy biến có phép toán hợp lệ nhưng không thỏa cả hai concept, khiến đường mở rộng bị chặn.
Một đội định nghĩa concept Addable chỉ cần biểu thức a+b biên dịch, nhưng code downstream lại yêu cầu kết quả phải chuyển đổi thành kiểu đầu vào; điều kiện kiểm tra và hợp đồng hàm đang khác nhau.
Một concept cho serializer kiểm tra sự tồn tại của method serialize nhưng không ràng buộc kiểu trả về hoặc noexcept; các implementation hợp cú pháp vẫn gây lỗi khi sử dụng kết quả trong pipeline.
Một thư viện có hai overload constrained template, một yêu cầu input_range và một yêu cầu forward_range; khi dùng range thỏa cả hai, nhóm muốn hiểu quy tắc chọn overload chuyên biệt hơn.
Một đội tự tạo hai concept tương đương về ý nghĩa, một viết trực tiếp điều kiện và một kết hợp concept cơ bản; compiler báo overload mơ hồ dù kỹ sư cho rằng quan hệ logic giữa chúng là hiển nhiên.
Một API có concept MutableBuffer và concept ContiguousBuffer, mỗi concept được định nghĩa độc lập nhưng có điều kiện kiểm tra chồng lắp; overload resolution không thiết lập thứ tự ưu tiên theo ý đồ.
Một hàm template constrained và một hàm không constrained có cùng tham số; sau khi thêm concept, lời gọi từ client được chọn sang triển khai mới và thay đổi đường xử lý ngoài mong đợi.
Một thư viện đang dùng enable_if trong return type để loại các kiểu không hỗ trợ phép cộng; sau khi thêm overload khác, compiler vẫn báo ambiguity vì các điều kiện không diễn đạt quan hệ chuyên biệt rõ.
Một nhóm dùng std::void_t trong detection idiom để tìm method size, nhưng method riêng tư khiến đường kiểm tra bị loại hoặc lỗi phụ thuộc ngữ cảnh; yêu cầu quyền truy cập chưa được xét trong thiết kế.
Một thư viện tạo trait has_begin bằng decltype của biểu thức với std::begin, nhưng khi client truyền kiểu có begin tự định nghĩa trong namespace riêng, kết quả detection khác kỳ vọng do lookup và ADL.
Một concept kiểm tra thao tác f(x) nhưng trong requires-expression sử dụng x là lvalue; callable chỉ chấp nhận rvalue lại bị từ chối dù caller thực tế định chuyển quyền sở hữu vào hàm.
Một API khai báo requires std::move_constructible<T> cho lớp buffer, nhưng constructor thực tế còn sao chép dữ liệu trên một nhánh; kiểu move-only vượt qua constraint rồi lỗi khi instantiate phần thân.
Một nhóm muốn giới hạn thao tác bằng std::same_as đối với kiểu trả về, trong khi API thực sự chỉ cần kiểu có thể chuyển đổi; các loại wrapper trả proxy bị loại dù vẫn có thể dùng an toàn.
Một thư viện dùng std::convertible_to cho kết quả callback, nhưng conversion của kiểu client là explicit; lời gọi không thỏa concept dù casting tường minh trong một API khác lại được phép.
Một hàm generic với abbreviated function template dùng auto trong danh sách tham số, rồi thêm overload có một tham số kiểu cụ thể; một lời gọi qua initializer list không chọn nhánh mong đợi.
Một nhà phát triển chuyển SFINAE sang if constexpr trong thân template, nhưng overload trước đây bị loại khỏi tập ứng viên nay vẫn tham gia và khiến lời gọi trở nên mơ hồ.
Một concept chứa điều kiện compile-time và lời gọi helper chưa được khai báo đúng phạm vi; compilation failure xảy ra ngay tại định nghĩa concept thay vì khi template được dùng với kiểu không phù hợp.
Một thư viện biểu diễn điều kiện kiểu bằng requires-clause kết hợp ||, nhưng một nhánh có biểu thức phụ thuộc không hợp lệ; nhóm cần phân biệt tính hợp lệ của constraint expression với việc đánh giá ngắn mạch.
Một nhóm muốn dùng concept để kiểm tra hàm trả về reference ổn định, nhưng chỉ viết requires { f(); } mà không ghi ràng buộc compound requirement; API nhận cả kết quả tạm thời làm lộ lỗi vòng đời.
Một method template có requires-clause phụ thuộc constness của đối tượng, khiến gọi trên const wrapper chọn overload khác gọi trên mutable wrapper; tài liệu của lớp không phân biệt hai hợp đồng.
Một class template khai báo member function với constraint chỉ thỏa một số kiểu T, nhưng test dùng trait phát hiện method vẫn ghi nhận những khác biệt giữa tên method, signature và khả năng gọi thực tế.
Một thư viện muốn bảo đảm type T có thể so sánh thứ tự nghiêm ngặt, nhưng concept chỉ kiểm tra operator< có tồn tại; kiểu tùy biến trả proxy hoặc không tuân thủ tính bắc cầu vẫn lọt qua biên dịch.
Một nhóm xây dựng concept Hashable để cho phép key trong unordered_map, nhưng chỉ kiểm tra std::hash<T> gọi được; ràng buộc còn thiếu quan hệ bình đẳng nhất quán giữa các key.
Một library dùng std::ranges::range thay cho begin/end tự viết, nhưng đối tượng range chỉ dùng được trên lvalue và bị reject khi được truyền như rvalue; lifetime và borrowed_range chưa được xem xét.
Một hàm pipeline yêu cầu std::ranges::random_access_range nhưng client truyền std::list; lỗi compiler đúng về constraint, song nhóm cần thiết kế fallback có độ phức tạp chấp nhận được.
Một concept kiểm tra một method trả về std::string_view, nhưng implementation client tạo view từ chuỗi cục bộ; constraint thỏa trong khi dữ liệu trả ra đã bị hủy khi được dùng.
Một team dùng concepts để mở rộng public API cho iterator tùy biến, nhưng kiểu iterator có category khai báo sai so với thao tác hỗ trợ; constraint loại code hoặc để lỗi ở thuật toán downstream.
Một hàm overloaded có bản nhận Integral và một bản nhận typename T với requires(sizeof(T)>4); kiểu long trên nền tảng 64-bit thỏa cả hai mà không có quan hệ subsumption rõ ràng.
Một API có static_assert với thông báo tùy biến ở đầu thân template; khi truyền kiểu sai, một overload khác vẫn khả dụng nhưng static_assert ngăn khả năng chọn nhánh thay thế như mong muốn.
Một nhóm tạo concept Serializable bằng một biểu thức yêu cầu gọi free function serialize(x), nhưng khách hàng đặt function trong namespace của kiểu; kết quả khác nhau khi library dùng qualified lookup so với ADL.
Một thư viện cho phép plugin cung cấp specialization cho customization point nhưng plugin xuất hiện sau khi concept được kiểm tra trong một header; việc instantiate sớm khiến khả năng mở rộng không nhất quán.
Một hàm template có ràng buộc std::derived_from<Base> để nhận đối tượng đa hình; client chỉ có conversion operator sang Base bị loại, trong khi overload khác nhận Base theo giá trị lại gây slicing.
Một nhóm sử dụng conditional explicit cho constructor wrapper dựa trên khả năng chuyển đổi kiểu; sau khi thêm concept và overload, một số phép khởi tạo sao chép không còn được phép dù direct initialization vẫn biên dịch.
Một thư viện dùng constexpr để tính bảng lượng giác lúc biên dịch, nhưng với cấu hình lớn compiler báo vượt giới hạn số bước đánh giá hằng; nhóm cần phân tích quy mô tính toán và chi phí build.
Một hàm constexpr gọi vào thư viện hệ thống chỉ hỗ trợ runtime ở một nhánh hiếm; lời gọi runtime vẫn chạy, nhưng khi dùng trong static_assert thì biên dịch thất bại do nhánh cần được đánh giá hằng.
Một đội thay constexpr bằng consteval cho hàm tạo mã định danh cấu hình, rồi phát hiện client truyền tham số runtime không thể gọi nữa dù cùng logic trước đó hoạt động trong chương trình.
Một hàm consteval tạo thông tin từ chuỗi literal và được gọi gián tiếp qua callback template; ở một điểm gọi giá trị không phải constant expression, lỗi xuất hiện xa định nghĩa của helper.
Một dự án muốn dùng constinit cho biến trạng thái global để tránh dynamic initialization, nhưng initializer phụ thuộc hàm đọc cấu hình môi trường khiến định nghĩa bị từ chối khi biên dịch.
Một thư viện dùng static constexpr member làm bảng hệ số trong header cho nhiều translation unit; cách khai báo và ODR-use khác nhau giữa các cấu hình chuẩn C++ gây lỗi liên kết.
Một hàm tính toán có cả đường compile-time và runtime dùng std::is_constant_evaluated để chọn thuật toán; bộ test chỉ gọi runtime nên không phát hiện khác biệt kết quả ở initializer hằng.
Một đội đặt std::is_constant_evaluated bên trong if constexpr để xác định runtime hay compile-time, nhưng nhánh được chọn không thay đổi như kỳ vọng và bản build có hành vi khó giải thích.
Một API tạo std::array với kích thước được truyền từ dữ liệu request, nhưng kích thước là non-type template argument nên runtime value không thể quyết định loại mảng tĩnh.
Một nhóm xây dựng cache compile-time bằng template specialization theo số nguyên lớn; số lượng instantiation tăng mạnh khi tham số đầu vào phân tán và làm tăng thời gian biên dịch đáng kể.
Một thư viện dùng class type làm non-type template parameter để biểu diễn chuỗi cấu hình C++20, nhưng kiểu chứa dữ liệu private và không đáp ứng điều kiện structural type của compiler.
Một đội định nghĩa fixed_string làm template argument để sinh parser ở compile-time; chuỗi Unicode và byte length khác nhau gây sai số phần tử khi sử dụng literal ở các bộ mã hóa khác.
Một thư viện tính checksum constexpr trên dữ liệu đầu vào nhưng muốn xác nhận nó bằng static_assert; dữ liệu được đọc từ file lúc chạy nên không thể được đưa vào phép kiểm tra compile-time.
Một nhóm sử dụng std::integral_constant để biểu diễn cờ tối ưu hóa, rồi truyền runtime bool vào template specialization; code client không thể suy luận chiến lược từ giá trị chỉ biết lúc chạy.
Một hàm template có if constexpr kiểm tra type trait, nhưng nhánh không được chọn vẫn có lỗi cú pháp không phụ thuộc tham số; tác giả tưởng mọi code trong nhánh bỏ qua đều được miễn kiểm tra.
Một đội viết static_assert không phụ thuộc T trong nhánh if constexpr nhằm chỉ báo kiểu chưa hỗ trợ; một số bản compiler/chuẩn khác nhau báo lỗi ngay cả khi nhánh không được instantiate.
Một thư viện xây dựng hàm fold để cộng parameter pack, nhưng khi gọi với pack rỗng biểu thức thiếu identity element và template không instantiate như các trường hợp có đối số.
Một API logging dùng fold expression với toán tử phẩy để gọi nhiều formatter; nhóm muốn kiểm tra thứ tự thực thi và cách xử lý khi danh sách tham số trống.
Một thư viện thực hiện fold với phép trừ trên pack số và kỳ vọng kết quả như vòng lặp từ trái sang phải; kết quả khác biệt vì cấu trúc nhóm toán hạng không được xác định rõ.
Một hàm aggregate một parameter pack hỗn hợp kiểu bằng std::common_type_t rồi cộng; một phần tử std::string làm phép tổng không có kiểu chung, khiến lỗi instantiate ở tầng helper.
Một utility tạo tuple bằng std::forward_as_tuple để tránh copy, sau đó lưu tuple làm thành viên lâu dài; các tham chiếu tới đối số tạm thời bị treo và lỗi chỉ xuất hiện khi đọc về sau.
Một thư viện thao tác std::tuple bằng index_sequence để gọi factory cho từng trường; khi thêm phần tử mới, thứ tự thực thi side effect của các factory không đúng với kỳ vọng nghiệp vụ.
Một đội triển khai zip hai parameter pack kiểu và giá trị, nhưng hai pack có độ dài khác nhau ở một điểm gọi; lỗi template expansion không cho biết nguồn dữ liệu mất phần tử.
Một hệ thống tạo bảng dispatch bằng integer_sequence cho hàng trăm mã lệnh; compiler mất nhiều phút vì sinh quá nhiều specialization và tối ưu hóa lặp mã gần giống nhau.
Một library dùng recursive template metaprogramming để duyệt type list dài, làm vượt template instantiation depth; nhóm cần phân tích giới hạn compiler và lựa chọn cách diễn đạt khác.
Một trait tính tổng kích thước layout bằng sizeof...(Ts) và sizeof(Ts)...; kết quả không bao gồm padding, trong khi module giao tiếp mạng dùng nó để cấp đúng dung lượng buffer nhị phân.
Một đội dùng std::conditional_t để chọn một trong hai kiểu phụ thuộc, nhưng kiểu nằm ở nhánh không chọn vẫn được hình thành không hợp lệ trong template argument; lỗi xảy ra trước khi dùng kiểu kết quả.
Một template alias sử dụng std::enable_if_t cho điều kiện ở namespace scope; khi alias được tham chiếu trực tiếp với kiểu sai, compiler phát lỗi cứng thay vì tự tìm overload thay thế.
Một thư viện meta có type trait không định nghĩa member type cho trường hợp không hợp lệ; việc đặt trait trong vị trí non-deduced làm lỗi khác với khi đặt trong vùng substitution của function template.
Một lớp parser generic tạo một bảng constexpr chứa hàng nghìn state; binary tăng kích thước và build chậm dù chỉ vài state được dùng trong ứng dụng triển khai thực tế.
Một dự án sử dụng constexpr dynamic allocation tạm thời để xây dữ liệu trong quá trình đánh giá hằng C++20; pointer thoát ra khỏi quá trình đánh giá làm initializer không còn là constant expression.
Một API dùng noexcept(expression) để xác định exception specification theo thao tác trên T; với kiểu client có phép chuyển đổi có thể ném, overload và trait của wrapper thay đổi ngoài dự kiến.
Một đội dùng decltype(noexcept(f())) để suy ra kiểu cho một trait, rồi nhầm kiểu bool này với kiểu kết quả của lời gọi f và khai báo API sai hợp đồng.
Một thư viện dùng alignas và constexpr để tạo metadata layout cho cấu trúc bản ghi; client giả định cùng kích thước trên mọi nền tảng trong khi ABI và căn chỉnh thay đổi giữa compiler.
Một hệ thống build có compile-time reflection giả lập qua macro và template, nhưng thông báo lỗi hiện ra ở hàng chục lớp type traits; nhóm cần giảm chiều sâu instantiation và xác định constraint nào nên đặt ở public API.
Một thư viện có overload process(int) và process(double), sau đó nhận giá trị kiểu unsigned long từ client; lời gọi trở nên mơ hồ hoặc chọn chuyển đổi không mong muốn theo nền tảng.
Một API định nghĩa overload f(long) và f(double), trong khi client truyền literal nguyên không có hậu tố; compiler không chọn nhánh long như tác giả tưởng vì thứ hạng chuyển đổi không dựa đơn giản vào kích thước đích.
Một lớp có constructor nhận std::initializer_list<int> và constructor nhận hai int; cách khởi tạo bằng dấu ngoặc nhọn chọn nhánh khác cách khởi tạo bằng ngoặc tròn và làm thay đổi cấu trúc đối tượng.
Một API vector-like cho phép khởi tạo bằng số lượng phần tử hoặc một danh sách giá trị; client dùng {10, 20} với kỳ vọng hai tham số kích thước và giá trị nhưng kết quả là hai phần tử khác ý định.
Một thư viện nhận dữ liệu số qua constructor có chuyển đổi từ double sang int; khi chuyển lời gọi sang list initialization, chương trình bị từ chối vì quy tắc narrowing trong dấu ngoặc nhọn.
Một hàm overloaded có bản nhận bool và bản nhận con trỏ đến object; client truyền số 0 và nullptr trong hai chỗ gọi tương tự, tạo kết quả overload khác nhau khiến logic kiểm tra dữ liệu lệch.
Một API có overload nhận std::string và std::string_view, rồi client truyền chuỗi literal; sau khi nâng phiên bản thư viện, lời gọi phát sinh ambiguity vì hai phép chuyển đổi người dùng cùng khả thi.
Một lớp đặt conversion operator sang bool và overload in nhận số nguyên; gọi API với object wrapper làm lựa chọn overload thay đổi khi conversion được đánh dấu explicit hoặc implicit.
Một thư viện có constructor explicit từ int và factory trả object bằng copy initialization; cú pháp return với đối tượng mong đợi không thực hiện chuyển đổi theo cách cùng kiểu direct initialization.
Một wrapper có hai conversion operator hướng tới kiểu số nguyên và số thực; lời gọi đến function template nhận kiểu đích suy luận từ tham số không dùng chuyển đổi như nhóm giả định.
Một class có method draw() & và draw() && để tối ưu đối tượng tạm; gọi trên object được đặt tên có kiểu T&& vẫn đi vào nhánh lvalue do category của biểu thức sử dụng.
Một lớp wrapper dùng method const& và && để lấy dữ liệu; caller di chuyển wrapper const bằng std::move, nhưng nhánh tối ưu move không được chọn như trên wrapper không const.
Một API nhận callback qua overload với std::function và generic callable template; lambda khách hàng đôi khi chọn nhánh template mới thay vì nhánh type-erased trước đây.
Một thư viện có overload template nhận T* và overload khác nhận const T*; gọi với con trỏ null hoặc con trỏ tới const dữ liệu làm quy tắc suy luận và qualification conversion cần được phân tích.
Một dự án định nghĩa hai function template có default template argument khác nhau nhưng cùng chữ ký hàm; code báo lỗi khai báo lại dù nhóm tưởng default argument tạo hai overload riêng.
Một thư viện bổ sung hàm có tham số mặc định bên cạnh overload ít tham số hơn; lời gọi chỉ truyền một đối số trở nên mơ hồ vì cả hai ứng viên đều khả dụng.
Một hàm generic xử lý byte nhận std::span<const std::byte> và overload nhận std::string_view; caller truyền một buffer char qua constructor chuyển đổi, dẫn tới thay đổi nhánh xử lý so với thiết kế cũ.
Một namespace thư viện định nghĩa function name trùng với hàm trong namespace kiểu client; lời gọi không qualified trong generic template tìm thêm ứng viên qua ADL và làm overload resolution mơ hồ.
Một kiểu số tùy biến định nghĩa toán tử so sánh dưới dạng hidden friend; code gọi operator qua biểu thức hoạt động nhưng lookup trực tiếp tên hàm từ namespace lại báo không thấy.
Một hàm template gọi helper đã được khai báo sau định nghĩa template; với kiểu built-in helper không được tìm thấy, trong khi client kiểu class ở namespace riêng lại có overload được ADL tìm tới.
Một component nhận generic lambda với tham số auto và truyền overload set của hàm xử lý; compiler không suy luận được kiểu từ tên hàm nạp chồng nếu thiếu ngữ cảnh để chọn chữ ký.
Một thư viện dùng std::invoke để gọi pointer-to-member, functor và function pointer; một helper tự gọi f(args...) thất bại khi người dùng truyền member function pointer dù kiểu callable được hỗ trợ về mặt khái niệm.
Một class template Box có constructor lấy T, cho phép Box b(42) nhờ CTAD; khi thêm constructor nhận nhiều tham số, kiểu T được suy ra khác với hợp đồng lưu trữ dự định.
Một đội tạo deduction guide cho Pair từ hai đối số kiểu khác nhau và muốn lưu common type; với cặp số nguyên và chuỗi, guide không hợp lệ hoặc làm mất ý nghĩa ban đầu của cặp dữ liệu.
Một lớp Buffer có constructor nhận iterator begin/end và constructor nhận size/capacity; CTAD từ hai giá trị số không suy ra kiểu phần tử như tác giả tưởng và cần tách ngữ nghĩa hai đường khởi tạo.
Một thư viện dùng deduction guide cho StringViewOwner từ const char*, nhưng đối tượng tạo ra chỉ lưu con trỏ không sở hữu; client hiểu nhầm kiểu được suy ra đồng nghĩa với việc sao chép dữ liệu.
Một class template có explicit deduction guide, vì thế direct initialization và copy-list-initialization dẫn đến tập ứng viên khác nhau; client thấy cùng danh sách giá trị nhưng một cách viết bị từ chối.
Một nhóm chuyển wrapper sang aggregate để giảm boilerplate, rồi dựa vào aggregate CTAD của C++20; một ứng dụng vẫn build C++17 nên phép khởi tạo từng chạy trên toolchain mới không còn hợp lệ.
Một class template có copy deduction candidate và guide tạo kiểu từ tham số container; khi truyền một object wrapper đã tồn tại, CTAD bảo toàn kiểu khác với constructor mà người viết dự định gọi.
Một thư viện dùng auto cho biến kết quả hàm trả const T&, sau đó chuyển tiếp biến vào API cần giữ tham chiếu; constness và reference bị bỏ trong suy luận làm phát sinh bản sao lớn.
Một hàm trả decltype(auto) từ biểu thức đặt trong ngoặc khác với tên biến không ngoặc; một thay đổi nhỏ của cú pháp return khiến kiểu trả ra thành reference và caller có thể giữ tham chiếu treo.
Một API khai báo auto&& để nhận kết quả từ callable có thể trả lvalue hoặc prvalue; các nhánh dùng tham chiếu này khác nhau về vòng đời, tạo lỗi khi object nguồn bị hủy.
Một hàm generic suy luận loại biểu thức qua decltype((x)) và thấy T& cho biến có tên, trong khi decltype(x) cho kiểu khai báo; code trait sử dụng nhầm hai kết quả để chọn overload.
Một structured binding với auto sao chép phần tử của pair đắt tiền, còn auto& giữ tham chiếu nhưng phản ánh thay đổi đối tượng gốc; nhóm chưa thống nhất hợp đồng về ownership và cập nhật.
Một class template có nhiều constraint constructor và user-defined deduction guide cùng khớp; khi thêm một overload mới, kiểu CTAD của client thay đổi dù các public method của lớp không đổi.
Một hàm factory nhận tham số T&& rồi luôn gọi std::move khi tạo object đầu ra; khi client truyền lvalue, dữ liệu nguồn bị chuyển quyền sở hữu ngoài ý muốn và ảnh hưởng các phép xử lý tiếp theo.
Một wrapper forwarding nhận T&& nhưng truyền đối số vào hàm đích bằng tên biến thông thường; dù caller truyền temporary, đích vẫn nhìn thấy lvalue và chọn overload sao chép thay vì move.
Một nhóm dùng std::forward<T> với T được khai báo là kiểu cố định thay vì suy luận từ forwarding reference; một số lời gọi chuyển lvalue thành rvalue không mong muốn và làm hỏng dữ liệu gốc.
Một API generic nhận hai tham số T&& cùng một kiểu T và cần chuyển tiếp hai object; khi caller truyền một lvalue và một rvalue khác kiểu cv/ref, suy luận T cho cả hai tham số bị xung đột.
Một thư viện thêm overload nhận const T& bên cạnh forwarding reference T&&; với đối số lvalue không const, template forwarding đôi khi thắng overload const-ref và thay đổi đường xử lý.
Một constructor template forwarding của lớp Widget có thể nhận chính Widget; khi sao chép từ một instance không const, constructor template cạnh tranh với copy constructor và gây lỗi instantiate ở phần thân.
Một lớp Box lưu value và có constructor perfect forwarding; khi truyền object Box hiện hữu để khởi tạo Box khác, constructor template không được ràng buộc đúng và tự gọi lại nhánh không mong đợi.
Một lambda generic nhận auto&& rồi lưu trực tiếp kiểu decltype(param) làm field trong object trả về; khi đầu vào là temporary, field có thể trở thành reference treo sau khi callback kết thúc.
Một đội dùng reference collapsing trong alias T& và T&& để tạo member type; khi T đã là reference, kiểu cuối không giống dấu tham chiếu nhìn thấy trong alias, làm sai overload mà họ dự đoán.
Một hàm generic dùng decltype(auto) để trả std::forward<T>(param) từ một tham số nhận by value; lời gọi trả tham chiếu tới biến cục bộ và caller dùng object sau khi hàm kết thúc.
Một API tạo view nhận một std::string tạm thời qua const std::string& rồi trả std::string_view; vòng đời temporary không được kéo dài qua view trả về, gây lỗi chỉ khi đọc sau một thao tác khác.
Một builder nhận std::initializer_list rồi lưu pointer begin vào thành viên để dùng sau; dữ liệu backing array chỉ tồn tại ngắn hạn và một request khác làm các phần tử có vẻ bị thay đổi.
Một lớp lưu std::span<int> được tạo từ vector do hàm helper trả theo giá trị; sau khi helper kết thúc, span trỏ vào vùng nhớ không còn thuộc sở hữu dù kiểu dữ liệu hợp lệ.
Một wrapper định dùng move_if_noexcept để chuyển phần tử khi vector tăng dung lượng; kiểu phần tử có move constructor có thể ném làm hành vi sao chép khác với đường tối ưu nhóm mong muốn.
Một thư viện muốn chuyển tiếp noexcept của callable vào operator() của wrapper; exception specification hiện cố định, khiến trait is_nothrow_invocable của wrapper khác callable gốc.
Một hàm generic kiểm tra std::is_invocable_v<T, Args...> với kiểu callable T nhưng đối tượng thực tế được lưu const; callback có operator() không const bị chấp nhận ở trait nhưng không thể gọi trong wrapper.
Một lớp dùng std::reference_wrapper<T> để giữ callback không sao chép; caller truyền một object cục bộ rồi giữ wrapper lâu hơn object đó, làm lần gọi tiếp theo truy cập tham chiếu hết vòng đời.
Một đội xây dựng dispatch với std::apply để đưa tuple phần tử vào callable; tuple chứa move-only object, nhưng việc lấy tuple như lvalue khiến callable phải sao chép phần tử và không biên dịch.
Một thư viện dùng std::make_tuple để giữ các đối số của một hàm, nhưng tham chiếu ban đầu trở thành bản sao; công cụ cập nhật tham số gốc không còn hoạt động như thiết kế.
Một hàm helper dùng std::tie tạo tuple tham chiếu tới các biến cấu hình cục bộ rồi trả tuple ra ngoài; khi dùng kết quả ở module khác, dữ liệu tham chiếu đã bị hủy.
Một factory dùng std::make_unique với danh sách khởi tạo trong dấu ngoặc nhọn; kiểu initializer_list không được suy luận qua template parameter pack và lời gọi thất bại dù constructor đích nhận danh sách đó.
Một wrapper perfect forwarding được gọi với tên hàm overload set thay vì function pointer xác định; suy luận tham số T không biết overload nào được chọn và nhóm cần điều chỉnh API lời gọi.
Một hàm generic chuyển tiếp đối số bit-field vào tham số T&&, nhưng việc bind reference đến bit-field không hợp lệ; code chỉ lỗi ở struct dùng packing trong dữ liệu thiết bị.
Một đội xây dựng API lưu callback để chạy bất đồng bộ và nhận F&&; lambda capture tham chiếu tới biến stack bị giữ sau khi request kết thúc và tác vụ nền đọc dữ liệu không còn sống.
Một hàm emplace nhận Args&&... và chuyển tiếp vào constructor của phần tử; một field được khai báo const làm overload move không khả dụng, khiến container không thể dựng phần tử move-only.
Một thư viện generic dùng std::forward_as_tuple làm cấu trúc lưu parameter pack để thực thi deferred; tuple giữ tham chiếu tạm thời và lỗi xuất hiện khi task được chạy sau hàm gọi.
Một nhóm thêm overload tiêu thụ rvalue để tối ưu chuỗi lớn, nhưng caller dùng std::move cho object vẫn cần tái sử dụng; code tiếp theo giả định nội dung cũ còn nguyên gây sai hành vi.
Một hàm xử lý dữ liệu của thư viện dùng std::move trên const std::string& để giảm sao chép, nhưng move constructor không nhận được const rvalue để đánh cắp buffer và profiler vẫn thấy bản sao.
Một class thiết kế operator() với qualifier & và && nhằm tách gọi một lần và gọi nhiều lần; wrapper generic không giữ đúng value category của callable, làm nhánh tiêu thụ chỉ một lần không được chọn.
Một nhóm xây dựng adapter cho callable C++23 và dùng std::forward_like để áp cv/ref category từ object gốc; khi build ở chuẩn C++20, cả công cụ và hợp đồng chuyển tiếp không khả dụng.
Một wrapper generic dùng std::invoke để hỗ trợ object, function pointer và member pointer, nhưng quên chuyển tiếp cả callable lẫn args; các callable move-only hoặc operator()&& không được gọi đúng.
Một API nhận string-like input bằng forwarding reference rồi lưu reference tới buffer để tránh copy; với literal và std::string tạm thời, thời hạn sống khác nhau và đôi lúc dữ liệu bị mất sau hàm tạo.
Một thư viện cung cấp overload nhận lvalue range và rvalue range, rồi trả iterator từ temporary không phải borrowed range; client giữ iterator sau lời gọi và truy cập bộ nhớ không còn hợp lệ.
Một nhóm đóng gói generic callback chain với nhiều parameter packs và fold forwarding; khi một tham số move-only bị tiêu thụ bởi callback đầu, callback sau nhận object đã moved-from khiến kết quả không ổn định.
Một team công bố thư viện templates có concepts và perfect forwarding với các phiên bản compiler khác nhau; CI chỉ build một toolchain nên lỗi constraint ordering và value category ở client cũ không được phát hiện.
