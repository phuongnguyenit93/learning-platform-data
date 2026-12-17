Trong thư viện C++98, cấu trúc nào sở hữu mảng tăng giảm kích thước mà không phải gọi delete[] thủ công?
A. Dùng std::vector quản lý dãy phần tử
B. Dùng std::array để sở hữu vùng nhớ phần tử
C. Dùng std::span để sở hữu vùng nhớ phần tử
D. Dùng std::unique_ptr để sở hữu cả mảng
Đáp án đúng: A

Trong mã C++98/03 cũ, sao chép một std::auto_ptr sang auto_ptr khác thường có hệ quả gì?
A. Hai auto_ptr cùng chia sẻ ownership như shared_ptr
B. Hai auto_ptr nhận bản sao độc lập của object
C. Quyền sở hữu chuyển sang auto_ptr đích
D. Con trỏ nguồn vẫn sở hữu object như ban đầu
Đáp án đúng: C

Khi nâng cấp API từ C++03 lên C++11, loại nào thay std::auto_ptr cho sở hữu độc quyền có move?
A. Dùng std::unique_ptr để sở hữu độc quyền
B. Dùng std::shared_ptr với quyền sở hữu chia sẻ
C. Dùng std::weak_ptr với con trỏ không sở hữu
D. Dùng std::reference_wrapper với tham chiếu
Đáp án đúng: A

C++11 bổ sung nullptr để giải quyết vấn đề nào so với macro NULL trong lời gọi overload?
A. Biến mọi con trỏ null thành đối tượng hợp lệ
B. Phân biệt null pointer với đối số số nguyên
C. Ngăn mọi phép chuyển kiểu giữa các con trỏ
D. Buộc các overload nhận cùng một kiểu tham số
Đáp án đúng: B

Trong C++11, biến khai báo auto result = calculate(); nhận kiểu theo cơ chế nào?
A. Compiler lấy kiểu từ tên biến result
B. Compiler luôn chọn kiểu std::any cho biến
C. Compiler luôn đổi giá trị thành std::string
D. Suy ra kiểu từ biểu thức khởi tạo
Đáp án đúng: D

Khi gọi std::move(obj) ở C++11, điều gì chính xác nhất về bản thân thao tác này?
A. Toàn bộ tài nguyên được chuyển ngay khi gọi
B. Object nguồn bị hủy trực tiếp tại lời gọi
C. Ép biểu thức thành rvalue reference
D. Bộ nhớ object được sao chép sang heap mới
Đáp án đúng: C

Đoạn xử lý C++03 cần viết functor dài cho std::sort; C++11 bổ sung cách nào viết comparator tại chỗ?
A. Dùng concept expression có danh sách capture
B. Dùng consteval function có danh sách capture
C. Dùng module interface có danh sách capture
D. Dùng lambda expression có danh sách capture
Đáp án đúng: D

Trong C++11, cú pháp nào duyệt trực tiếp các phần tử của std::vector thay vì tự quản chỉ số?
A. Dùng range-based for duyệt từng phần tử
B. Dùng for thông thường với chỉ số mảng
C. Dùng while thông thường với biến index
D. Dùng do-while thông thường với biến đếm
Đáp án đúng: A

Nâng cấp enum thường sang enum class trong C++11 giúp giảm lỗi nào?
A. Tự động cấp phát enum trên vùng nhớ heap
B. Cho phép enum tự thay đổi giá trị runtime
C. Tự đồng bộ enum giữa các luồng xử lý
D. Hạn chế chuyển ngầm enum sang int
Đáp án đúng: D

Thư viện chuẩn C++11 bổ sung thành phần nào tạo và quản lý luồng chạy của C++?
A. Dùng std::jthread để tạo luồng thực thi
B. Dùng std::execution để tạo luồng thực thi
C. Dùng std::thread để tạo luồng thực thi
D. Dùng std::generator để tạo luồng thực thi
Đáp án đúng: C

C++11 muốn phát hiện điều kiện về kích thước kiểu ngay khi biên dịch; công cụ nào phù hợp?
A. Dùng static_assert lúc biên dịch
B. Dùng assert để kiểm tra vào lúc chạy
C. Dùng throw để kiểm tra vào lúc chạy
D. Dùng try-catch để kiểm tra sau khi chạy
Đáp án đúng: A

Một hàm C++11 có thể đánh giá ở compile time nếu đáp ứng quy tắc của chuẩn; từ khóa nào khai báo ý định đó?
A. Dùng consteval khi định nghĩa hàm thích hợp
B. Dùng constinit khi định nghĩa hàm thích hợp
C. Dùng constexpr cho hàm đủ điều kiện
D. Dùng co_return khi định nghĩa hàm thích hợp
Đáp án đúng: C

Trong C++14, muốn một lambda nhận đối số thuộc nhiều kiểu mà không viết overload riêng, cú pháp nào đúng?
A. Dùng auto làm tham số của lambda
B. Dùng decltype(auto) làm tên kiểu cho lớp
C. Dùng requires trong tham số của lambda
D. Dùng template export trên lambda thường
Đáp án đúng: A

C++14 cung cấp hàm thư viện nào để tạo unique_ptr mà không viết new trực tiếp?
A. Dùng std::make_shared khi tạo đối tượng
B. Dùng std::make_optional khi tạo đối tượng
C. Dùng std::make_unique khi tạo đối tượng
D. Dùng std::make_any khi tạo đối tượng
Đáp án đúng: C

Khi di chuyển hàm constexpr từ C++11 sang C++14, thay đổi ngôn ngữ đáng chú ý là gì?
A. Buộc mọi hàm constexpr phải trả về void
B. Buộc mọi hàm constexpr chỉ có một return
C. Cho phép vòng lặp trong hàm constexpr
D. Cấm mọi biến cục bộ trong hàm constexpr
Đáp án đúng: C

Trong C++17, muốn tách các trường của std::pair thành hai biến bằng một khai báo, dùng gì?
A. Dùng structured bindings với auto [a, b]
B. Dùng std::tie bắt buộc trong cùng khai báo
C. Dùng std::bind để trích từng field riêng
D. Dùng std::apply để tạo hai biến cùng lúc
Đáp án đúng: A

Template C++17 cần chọn nhánh theo điều kiện compile-time mà không biên dịch nhánh bị loại; dùng gì?
A. Dùng if thông thường với điều kiện hằng
B. Dùng if constexpr với điều kiện hằng
C. Dùng switch runtime với điều kiện hằng
D. Dùng std::function với điều kiện hằng
Đáp án đúng: B

Trong C++17, trường kết quả tìm kiếm có thể không tồn tại nhưng không phải lỗi; kiểu nào phù hợp?
A. Dùng std::variant<T> cho dữ liệu có thể vắng
B. Dùng std::any cho dữ liệu có thể vắng
C. Dùng std::optional<T> khi có thể vắng
D. Dùng std::string_view cho dữ liệu có thể vắng
Đáp án đúng: C

Giá trị nghiệp vụ C++17 có thể là một trong ba kiểu xác định trước; chọn kiểu nào an toàn kiểu tĩnh?
A. Dùng std::optional cho tập kiểu thay thế
B. Dùng std::variant cho tập kiểu thay thế
C. Dùng std::any cho tập kiểu thay thế
D. Dùng std::tuple cho tập kiểu thay thế
Đáp án đúng: B

Một hàm C++17 trả std::string_view trỏ vào std::string local vừa bị hủy; rủi ro chính là gì?
A. string_view không sở hữu dữ liệu đã hủy
B. string_view tự sao chép chuỗi sang vùng heap
C. string_view tự kéo dài lifetime của chuỗi local
D. string_view tự sở hữu bộ nhớ như std::string
Đáp án đúng: A

Ứng dụng C++17 cần ghép và kiểm tra đường dẫn tệp đa nền tảng; thư viện chuẩn nào phù hợp?
A. Dùng std::chrono::path và các phép toán
B. Dùng std::filesystem::path và các phép toán
C. Dùng std::ranges::path và các phép toán
D. Dùng std::locale::path và các phép toán
Đáp án đúng: B

Variadic template C++17 muốn cộng các tham số mà không cần đệ quy template; dùng tính năng nào?
A. Dùng reflection expression để gộp pack
B. Dùng fold expression để rút gọn pack
C. Dùng coroutine expression để gộp pack
D. Dùng expansion statement để gộp pack
Đáp án đúng: B

Trong thư viện chỉ có header, C++17 hỗ trợ cách nào định nghĩa biến static dùng chung mà tránh nhiều definition?
A. Dùng global variable thường trong mọi header
B. Dùng extern variable kèm giá trị ở mỗi header
C. Dùng thread_local thường trong mọi header
D. Dùng inline variable trong header của lớp
Đáp án đúng: D

C++20 muốn giới hạn tham số template chỉ chấp nhận kiểu thỏa một tập yêu cầu; dùng gì?
A. Dùng constexpr và decltype để diễn đạt ràng buộc
B. Dùng co_await và co_return để diễn đạt ràng buộc
C. Dùng concepts và requires để diễn đạt ràng buộc
D. Dùng modules và import để diễn đạt ràng buộc
Đáp án đúng: C

C++20 thêm giao diện thuật toán nhận range trực tiếp, như sắp xếp vector; tên phù hợp là gì?
A. Dùng std::views::sort trên range hợp lệ
B. Dùng std::span::sort trên range hợp lệ
C. Dùng std::ranges::sort trực tiếp trên range
D. Dùng std::tuple::sort trên range hợp lệ
Đáp án đúng: C

Một API C++20 chỉ đọc một đoạn liên tiếp do người gọi sở hữu; loại nào biểu diễn view không sở hữu?
A. Dùng std::vector<T> cùng ownership riêng
B. Dùng std::array<T> cùng ownership riêng
C. Dùng std::unique_ptr<T> cùng ownership riêng
D. Dùng std::span<T> cùng ràng buộc lifetime
Đáp án đúng: D

Trong C++20, một worker cần tự join khi hủy và có thể nhận yêu cầu dừng hợp tác; dùng gì?
A. Dùng std::thread và std::future_token
B. Dùng std::async và std::cancel_token
C. Dùng std::promise và std::stop_future
D. Dùng std::jthread và std::stop_token
Đáp án đúng: D

Khi C++20 có từ khóa co_await, nhận định nào đúng về coroutine được tạo từ hàm?
A. Coroutine tự khởi chạy thêm một thread mới
B. Cần kiểu trả về đáp ứng giao thức coroutine
C. Coroutine tự tạo event loop cho mọi hàm
D. Coroutine tự cấp lịch CPU riêng ngoài runtime
Đáp án đúng: B

Một thư viện dùng C++20 modules để chia API, việc chỉ bật -std=c++20 vẫn chưa đủ vì sao?
A. Mọi module đều có thể import từ header C++98
B. Mọi compiler tự tạo binary module chung ABI
C. Mọi thư viện có thể bỏ build dependency graph
D. Cần build system xử lý module artifacts
Đáp án đúng: D

Khi nâng cấp kiểu Value để so sánh tổng quát trong C++20, toán tử ngôn ngữ nào liên quan?
A. Dùng operator<=> để so sánh ba chiều
B. Dùng operator== để so sánh ba chiều
C. Dùng operator< để so sánh ba chiều
D. Dùng operator!= để so sánh ba chiều
Đáp án đúng: A

Một hàm C++20 bắt buộc được đánh giá tại compile time ở nơi được gọi; từ khóa nào phù hợp?
A. Dùng constexpr để luôn buộc compile time
B. Dùng consteval cho immediate function
C. Dùng constinit cho mọi hàm trả về số
D. Dùng const để luôn buộc compile time
Đáp án đúng: B

Muốn dùng std::format khi nâng thư viện lên C++20, nhóm cần kiểm chứng gì ngoài flag ngôn ngữ?
A. Chỉ kiểm tra compiler có nhận cú pháp auto
B. Chỉ kiểm tra CPU có hỗ trợ SIMD hardware
C. Chỉ kiểm tra linker hỗ trợ một flag tối ưu
D. Kiểm tra stdlib có <format> thực thi
Đáp án đúng: D

Trong C++23, API trả về hoặc giá trị hoặc thông tin lỗi có cấu trúc; kiểu thư viện chuẩn nào phù hợp?
A. Dùng std::optional<T> cho result hoặc error
B. Dùng std::expected<T, E> cho kết quả/lỗi
C. Dùng std::any<T, E> cho result hoặc error
D. Dùng std::tuple<T, E> cho result hoặc error
Đáp án đúng: B

Nâng công cụ in console lên C++23 bằng std::print, cần header thư viện nào khi toolchain hỗ trợ?
A. Dùng header <format> cho std::print
B. Dùng header <iostream> cho std::print
C. Dùng header <cstdio> cho std::print
D. Dùng header <print> cho std::print
Đáp án đúng: D

C++23 có explicit object parameter để giảm overload theo const/reference của method; cách viết dùng khái niệm nào?
A. Dùng implicit capture với tham số self ngầm
B. Dùng deducing this để khai báo self
C. Dùng virtual this với tham số self động
D. Dùng typedef this với tham số self cố định
Đáp án đúng: B

Một pipeline range C++23 cần biến view thành std::vector; tính năng thư viện nào phù hợp nếu đã hỗ trợ?
A. Dùng std::views::to<std::vector> để tạo container
B. Dùng std::span::to<std::vector> để tạo container
C. Dùng std::ranges::to<std::vector> để chuyển view
D. Dùng std::tuple::to<std::vector> để tạo container
Đáp án đúng: C

Một nhóm nâng thư viện từ C++03 qua các mốc 11, 14, 17, 20 rồi 23; quy trình nào giúp phát hiện sớm lỗi tương thích?
A. Chỉ đổi mọi file sang extension mới trước deploy
B. Chỉ build ở mốc cuối và bỏ thử thư viện phụ
C. Chỉ chạy định dạng code cho toàn bộ lịch sử
D. Build/test từng mốc chuẩn và rà cảnh báo
Đáp án đúng: D

Compiler báo hỗ trợ C++23 nhưng std::print chưa có; cách xác định hỗ trợ thư viện nào đáng tin cậy hơn?
A. Kiểm __cpp_lib_* trong <version> và compile thử
B. Chỉ kiểm __cplusplus rồi xem như đã có mọi API
C. Chỉ kiểm tên nhà cung cấp compiler trong PATH
D. Chỉ kiểm phiên bản hệ điều hành máy build
Đáp án đúng: A

Một nhóm thử pack indexing của C++26 trên bộ công cụ mục tiêu; cách đánh giá tính sẵn có nào phù hợp?
A. Chỉ bật -O3 rồi xem như đã có pack indexing
B. Kiểm __cpp_pack_indexing và compile thử
C. Chỉ kiểm std::vector biên dịch trong C++20
D. Chỉ kiểm version của CMake trên máy phát triển
Đáp án đúng: B

Muốn thử chỉ thị tiền xử lý #embed của C++26, cần xác minh gì trước khi đưa vào thư viện?
A. Kiểm __cpp_pp_embed và compile thử với tệp
B. Chỉ kiểm macro __cpp_lib_ranges đã được định nghĩa
C. Chỉ kiểm header <vector> có thể được include
D. Chỉ chạy unit test trên binary C++17 đã xây
Đáp án đúng: A
