1. Trong khai báo template<class T> struct Box của C++ hiện đại, thay class bằng typename ở vị trí tham số T tạo thay đổi nào?
A. Biến T thành một tham số giá trị nguyên
B. Giữ cùng ý nghĩa khai báo tham số kiểu T
C. Chỉ cho phép T là kiểu do người dùng tạo
D. Buộc T phải là một lớp có constructor
Đáp án đúng: B

2. Với template<class T> void f(T), truyền một biến const int x bằng giá trị thì T được suy luận thành kiểu nào?
A. Kiểu int, do suy luận theo giá trị bỏ const
B. Kiểu const int&, vì đối số là lvalue
C. Kiểu int&&, vì đối số được truyền vào f
D. Kiểu const int, giữ nguyên mọi cv qualifier
Đáp án đúng: A

3. Với template<class T> void f(T&), gọi f(x) khi x là const int lvalue thì T được suy luận thành kiểu nào?
A. Kiểu int&&, tham số trở thành rvalue ref
B. Kiểu const int, tham số nhận const int&
C. Kiểu int, tham số nhận một int& thường
D. Kiểu const int&, tham số gộp hai dấu &
Đáp án đúng: B

4. Với template<class T> void f(const T&), gọi f(x) khi x là const int lvalue thì T được suy luận thành gì?
A. T là const int, rồi tham số thêm const nữa
B. T là const int&, suy luận gồm cả dấu &
C. T là int, const thuộc kiểu tham số hàm
D. T là int&&, vì hàm có tham chiếu
Đáp án đúng: C

5. Trong C++17, khai báo const int source = 3; auto copy = source; tạo ra biến copy với kiểu nào?
A. Kiểu const int&, tham chiếu tới source
B. Kiểu int&&, liên kết tạm với source
C. Kiểu int, không giữ const ở cấp ngoài
D. Kiểu const int, giữ cả qualifier gốc
Đáp án đúng: C

6. Trong C++17, khai báo const int source = 3; auto& ref = source; thì ref có kiểu được suy luận như thế nào?
A. Kiểu const int&, vì auto& bảo toàn const
B. Kiểu int&&, chỉ nhận một rvalue int
C. Kiểu int&, bỏ const khỏi biến source
D. Kiểu const int, tạo bản sao theo giá trị
Đáp án đúng: A

7. Khi khai báo const int item = 4;, biểu thức decltype(item) trong C++17 cho ra kiểu nào?
A. Kiểu const int&, vì item là một lvalue
B. Kiểu int, vì decltype luôn bỏ const
C. Kiểu const int, đúng theo khai báo item
D. Kiểu int&&, vì item dùng làm biểu thức
Đáp án đúng: C

8. Khi khai báo const int item = 4;, biểu thức decltype((item)) với thêm một cặp ngoặc cho ra kiểu nào?
A. Kiểu const int&, do biểu thức là lvalue
B. Kiểu int&, vì ngoặc loại bỏ const gốc
C. Kiểu const int&&, do tạo một đối tượng tạm
D. Kiểu const int, bỏ qua dấu ngoặc thêm
Đáp án đúng: A

9. Với int n = 5;, lệnh decltype(auto) r = (n); làm cho r thuộc kiểu nào trong C++17?
A. Kiểu const int&, vì deduce tự thêm const
B. Kiểu int&, vì (n) là biểu thức lvalue
C. Kiểu int, vì dùng khai báo ban đầu của n
D. Kiểu int&&, vì ngoặc tạo một rvalue
Đáp án đúng: B

10. Một hàm trả về decltype(auto) có câu lệnh return (local); với local là biến int trong thân hàm; nguy cơ chính là gì?
A. Trả tham chiếu treo tới biến local đã hết đời
B. Trả bản sao int, tránh mọi vấn đề vòng đời
C. Trả int&& kéo dài vòng đời của biến local
D. Trả const int và không cho người gọi sửa
Đáp án đúng: A

11. Trong C++17, với auto x{1}; mà không dùng dấu bằng, x được suy luận thành kiểu nào theo quy tắc direct-list initialization?
A. Kiểu int&, vì biểu thức khởi tạo là lvalue
B. Kiểu array<int,1> do dùng ngoặc nhọn
C. Kiểu initializer_list<int> trong mọi trường hợp
D. Kiểu int, từ phần tử duy nhất trong ngoặc
Đáp án đúng: D

12. Trong C++17, với auto x = {1, 2}; gồm các phần tử cùng kiểu, kiểu của x được suy luận như thế nào?
A. Kiểu std::vector<int> do chứa hai số
B. Kiểu std::array<int,2> do khởi tạo bằng list
C. Kiểu int[2] như mảng cục bộ C++ thuần
D. Kiểu std::initializer_list<int> từ list
Đáp án đúng: D

13. Khai báo template<auto N> struct ConstVal trong C++17 cho phép compiler suy luận thông tin nào từ đối số không kiểu?
A. Chỉ giá trị N; kiểu luôn cố định là int
B. Suy luận được cả kiểu lẫn giá trị tham số N
C. Chỉ kiểu N; giá trị chỉ có khi chạy
D. Tự tạo tham số kiểu T cho mọi chuyên biệt
Đáp án đúng: B

14. Trong một variadic template có pack Ts gồm bốn kiểu, biểu thức sizeof...(Ts) mang giá trị nào khi biên dịch?
A. Kích thước byte của kiểu lớn nhất pack
B. Số lượng tham số hàm đang truyền vào
C. Kích thước byte tổng cộng của bốn kiểu
D. Giá trị 4, đếm số phần tử trong pack
Đáp án đúng: D

15. Hàm cộng variadic dùng fold expression (0 + ... + xs) ở C++17; với pack xs rỗng, điều gì xảy ra?
A. Tạo một initializer_list rỗng thay phép cộng
B. Bắt buộc lỗi biên dịch vì thiếu toán hạng
C. Kết quả là 1 vì danh sách rỗng hợp lệ
D. Kết quả 0 do init 0 của fold expression
Đáp án đúng: D

16. Một fold expression (... && flags) dùng toàn toán hạng bool trong C++17; khi flags rỗng kết quả là gì?
A. Giá trị false theo đơn vị phép AND
B. Giá trị true theo đơn vị của phép AND
C. Không biên dịch nếu không có init bên trái
D. Một giá trị bool chưa được khởi tạo
Đáp án đúng: B

17. Trong template có if constexpr kiểm tra điều kiện phụ thuộc T, nhánh không được chọn xử lý thế nào khi tạo một chuyên biệt hợp lệ?
A. Nhánh bị loại vẫn phải sinh mã thực thi
B. Điều kiện được kiểm tra khi chương trình chạy
C. Hai nhánh đều chạy trước khi chọn kết quả
D. Không instantiate mã phụ thuộc ở nhánh bị loại
Đáp án đúng: D

18. Một hàm khai báo constexpr hợp lệ được gọi với tham số không phải hằng biên dịch; khi ấy đặc điểm nào đúng?
A. Hàm vẫn có thể được thực thi lúc runtime
B. Hàm không được gọi ngoài static_assert
C. Mọi lời gọi đều bắt buộc tính lúc biên dịch
D. Hàm được chuyển tự động thành hàm consteval
Đáp án đúng: A

19. Trong C++20, một hàm consteval nhận tham số int và được gọi với biến chỉ biết giá trị khi chạy; điều gì cần kiểm tra?
A. Lời gọi sẽ tự hạ cấp thành constexpr runtime
B. Lời gọi phải là biểu thức hằng hợp lệ
C. Lời gọi luôn tạo bản sao constexpr của biến
D. Lời gọi chỉ giới hạn ở translation unit
Đáp án đúng: B

20. Biến có static storage duration được khai báo constinit trong C++20; cam kết chính của constinit là gì?
A. Bắt buộc constant initialization của biến
B. Bắt biến phải là một biểu thức consteval
C. Tạo biến cục bộ trong mỗi lời gọi hàm
D. Làm biến bất biến suốt thời gian chương trình
Đáp án đúng: A

21. Trong một biểu thức được đánh giá rõ ràng lúc biên dịch, std::is_constant_evaluated() dùng để xác định điều gì?
A. Phát hiện compiler có hỗ trợ C++20 hay không
B. Đang ở ngữ cảnh thực sự được đánh giá hằng
C. Đo xem chương trình đã bật tối ưu -O2 chưa
D. Kiểm tra số lượng constant trong chương trình
Đáp án đúng: B

22. Trong thư viện traits, std::integral_constant<int, 3> đại diện cho thông tin gì có thể dùng khi biên dịch?
A. Một tham chiếu int trỏ tới số 3 runtime
B. Một mảng gồm ba phần tử kiểu int
C. Một kiểu tự đổi thành bool khi chạy
D. Một kiểu có giá trị hằng static là 3
Đáp án đúng: D

23. Với std::conditional_t<true, A, B> và A, B đều là kiểu hợp lệ, alias được chọn là gì?
A. Một kiểu std::variant chứa A và B
B. Một cặp std::pair gói cả hai kiểu
C. Kiểu B vì B đứng ở nhánh cuối cùng
D. Kiểu A vì điều kiện là true
Đáp án đúng: D

24. Trong detection idiom dùng std::void_t<decltype(expr)> tại ngữ cảnh thay thế template, tác dụng thường là gì?
A. Tạo bản sao đối tượng expr trong hàm
B. Biến biểu thức kiểu hợp lệ thành kiểu void
C. Buộc mọi expr hợp lệ phải trả về void
D. Tự chuyển lỗi runtime thành ngoại lệ void
Đáp án đúng: B

25. Một overload template dùng std::enable_if_t theo trait của T; khi trait false trong giai đoạn substitution thì điều gì xảy ra?
A. Ứng viên đó bị loại theo cơ chế SFINAE
B. Compiler luôn báo lỗi trước khi xét overload
C. Hàm được chọn nhưng trả về nullptr lúc chạy
D. Tự thay đổi kiểu T sang một loại hợp lệ
Đáp án đúng: A

26. Trong C++20, std::integral<bool> được đánh giá thế nào theo định nghĩa concept trong thư viện chuẩn?
A. False, vì concept chỉ nhận signed integer
B. True chỉ khi bool chuyển thành số nguyên
C. True, vì bool thuộc nhóm kiểu integral
D. False, vì bool không hỗ trợ phép cộng
Đáp án đúng: C

27. Với overload bị ràng buộc bởi std::integral<T> và overload bởi std::signed_integral<T>, gọi bằng int chọn phiên bản nào khi các yếu tố khác tương đương?
A. Phiên bản signed_integral do ràng buộc chặt
B. Compiler bỏ qua concept khi chọn overload
C. Phiên bản integral vì khai báo tổng quát hơn
D. Cả hai luôn mơ hồ dù có subsumption
Đáp án đúng: A

28. Trong C++20, requires(T x) { x.size(); } dùng làm điều kiện mẫu nhằm kiểm tra đặc điểm nào của T?
A. Giá trị x.size() phải lớn hơn không
B. Hàm size() phải chạy được tại biên dịch
C. Kiểm tra x.size() có tạo biểu thức hợp lệ
D. Mọi đối tượng T đều chứa dữ liệu động
Đáp án đúng: C

29. Một requires-expression có nested requirement requires (sizeof(T) > 4); kiểm tra điều gì khi xét chuyên biệt của T?
A. Kiểu T tự chuyển thành std::size_t&
B. Ràng buộc hằng sizeof(T) > 4 phải đúng
C. Hàm mẫu luôn tạo đối tượng T mới
D. Giá trị sizeof(T) được so lúc runtime
Đáp án đúng: B

30. Trong requires-expression, compound requirement { *it } -> std::same_as<int&>; áp điều kiện lên loại nào của phép giải tham chiếu?
A. Kiểu của decltype((*it)) phải là int&
B. Kiểu trả về runtime đã bỏ cv qualifier
C. Kiểu int sau khi decay mọi tham chiếu
D. Kiểu con trỏ int* của chính biến it
Đáp án đúng: A

31. Một hàm template có requires std::integral<T> nhận đối số double, trong khi có overload khác phù hợp; ứng viên constrained thường được xử lý ra sao?
A. Được chọn rồi ép double về int lúc chạy
B. Tự chuyển double thành một kiểu integral T
C. Luôn sinh lỗi cho toàn bộ tập overload
D. Không khả thi khi T không thỏa constraint
Đáp án đúng: D

32. Với std::remove_cvref_t<const int&>, alias kết quả có kiểu gì khi biên dịch theo C++20?
A. Kiểu int sau khi bỏ const và &
B. Kiểu int&, chỉ loại bỏ const
C. Kiểu const int&, giữ nguyên toàn bộ
D. Kiểu const int, chỉ loại tham chiếu
Đáp án đúng: A

33. Với std::decay_t<int[5]>, kết quả mang kiểu nào do quy tắc decay khi làm việc với mảng?
A. Kiểu int&, trỏ tới phần tử đầu mảng
B. Kiểu int[5], giữ nguyên mảng tĩnh
C. Kiểu int*, vì mảng suy biến thành pointer
D. Kiểu std::array<int,5> tương ứng mảng
Đáp án đúng: C

34. Với std::common_type_t<int, double>, kiểu chung của hai đối số số học là gì theo quy tắc thông thường?
A. Kiểu int, vì int đứng ở vị trí đầu
B. Kiểu long double, do chọn độ rộng lớn nhất
C. Kiểu std::variant<int,double> giữ cả hai
D. Kiểu double, phù hợp cả hai toán hạng
Đáp án đúng: D

35. Trong một trait dùng decltype(std::declval<T&>().foo()), std::declval có vai trò chính gì tại ngữ cảnh hợp lệ?
A. Cấp phát động một đối tượng T để kiểm tra
B. Mô phỏng biểu thức T& khi không đánh giá
C. Ép một đối tượng T đã có thành giá trị hằng
D. Tạo một đối tượng T mặc định ở runtime
Đáp án đúng: B

36. Trong generic library, std::invoke_result_t<F, int> được dùng nhằm xác định thông tin nào về callable F?
A. Kiểu kết quả khi gọi F với đối số int
B. Kiểu tham số thứ nhất do F tự khai báo
C. Kiểu đối tượng chứa callable F tại runtime
D. Số lượng lần F có thể được gọi đồng thời
Đáp án đúng: A

37. Với template<class T> void relay(T&& arg) và đối số x là biến int lvalue, T được suy luận thế nào?
A. T là int, tham số sau collapse thành int&&
B. T là const int, tham số thành const int&&
C. T là int&, tham số thành int& sau gộp
D. T là int&&, tham số cuối là int&&
Đáp án đúng: C

38. Với template<class T> void relay(T&& arg) và đối số truyền vào là int rvalue, T được suy luận thế nào?
A. T là const int, tham số thêm dấu &&
B. T là int&&, tham số tự collapse int&
C. T là int&, tham số sẽ trở thành int&
D. T là int, kiểu tham số cuối cùng là int&&
Đáp án đúng: D

39. Với template<class T> void g(const T&&) và T suy luận qua lời gọi, tại sao tham số này không là forwarding reference?
A. Chỉ forwarding reference với kiểu std::string
B. Tham số là rvalue reference nên tự bị cấm
C. Có const trước T&& nên không phải T&& thuần
D. Chỉ forwarding reference trong class template
Đáp án đúng: C

40. Biến int&& rr đã bind vào một giá trị tạm hợp lệ; khi dùng tên rr như biểu thức trong hàm thì category là gì?
A. Lvalue, vì tên rr là biểu thức lvalue
B. Xvalue, vì kiểu khai báo là int&&
C. Prvalue, vì giá trị ban đầu là tạm
D. Lvalue chỉ khi rr được khai báo const
Đáp án đúng: A

41. Khi gọi std::move(x) với x là đối tượng đã có tên, hành động trực tiếp của std::move là gì theo C++?
A. Hủy đối tượng x trước khi tạo bản mới
B. Chuyển biến x sang bộ nhớ stack khác
C. Ép biểu thức sang xvalue mà không gọi move
D. Gọi luôn move constructor của đối tượng x
Đáp án đúng: C

42. Trong wrapper nhận forwarding reference T&& arg, lời gọi std::forward<T>(arg) nhằm bảo toàn thông tin nào?
A. Bảo đảm mọi kiểu T phải có move constructor
B. Luôn ép mọi đối số thành lvalue để dùng lại
C. Luôn sao chép một đối tượng trước khi chuyển
D. Giữ value category theo T suy luận cho đối số
Đáp án đúng: D

43. Nếu một alias mẫu tạo biểu thức kiểu int& && thông qua reference collapsing, kiểu kết quả sau gộp tham chiếu là gì?
A. Kiểu int&&, vì dấu && xuất hiện cuối
B. Kiểu int&, vì lvalue ref chi phối kết quả
C. Kiểu int, vì hai tham chiếu bị triệt tiêu
D. Không thể tạo kiểu hợp lệ qua template alias
Đáp án đúng: B

44. Trong C++17, với int x = 0; auto&& r = x; thì kiểu suy luận cuối cùng của biến r là gì?
A. Kiểu int, vì auto bỏ mọi tham chiếu
B. Kiểu const int&, vì r tự thêm const
C. Kiểu int&&, vì cú pháp có &&
D. Kiểu int&, do x là đối số lvalue
Đáp án đúng: D

45. Với template<class T> void f(std::vector<T>&&), tại sao tham số này không nhận int lvalue như một forwarding reference?
A. Vì vector<T> không thể dùng ở template
B. Vì vector<T>&& không phải forwarding reference T&&
C. Vì mọi class template đều cấm rvalue refs
D. Vì T chỉ được suy luận từ giá trị runtime
Đáp án đúng: B

46. Với int x = 1;, biểu thức x, std::move(x), và số nguyên literal 7 có value categories theo thứ tự nào?
A. Prvalue, xvalue, lvalue tương ứng
B. Lvalue, prvalue, xvalue tương ứng
C. Lvalue, xvalue, prvalue tương ứng
D. Xvalue, lvalue, prvalue tương ứng
Đáp án đúng: C

47. Có hai overload void f(int&) và void f(int&&); với biến int x, gọi f(std::move(x)) chọn overload nào?
A. Cả hai đều mơ hồ cho mọi đối số kiểu int
B. f(int&&), vì std::move(x) là xvalue
C. Không overload nào nhận được std::move(x)
D. f(int&), vì x ban đầu là biến có tên
Đáp án đúng: B

48. Có hai overload void f(int) và void f(double); gọi f(1.0f) trong C++ chọn overload nào nếu chỉ xét chuyển kiểu số học?
A. f(double), do float promotion sang double
B. Không hàm nào nhận được đối số kiểu float
C. f(int), vì float được promotion thành int
D. Hai overload có conversion cùng mức và mơ hồ
Đáp án đúng: A

49. Nếu có void f(int) và template<class T> void f(T), gọi f(1) thì overload nào được ưu tiên khi cả hai khớp chính xác?
A. Hàm thường f(int) được ưu tiên
B. Hàm template f<int> được ưu tiên hơn
C. Hai hàm luôn mơ hồ dù cùng exact match
D. Chọn ngẫu nhiên theo thứ tự khai báo
Đáp án đúng: A

50. Trong chương trình có void f(int) = delete; và void f(long);, gọi f(1) gây kết quả nào khi overload resolution?
A. Tự ép literal 1 về long trước khi chọn
B. Không có overload nào tham gia xét chọn
C. Chọn f(int), sau đó báo lỗi deleted
D. Chọn f(long) do bỏ qua hàm bị delete
Đáp án đúng: C

51. Với void f(int*) và void f(int), gọi f(nullptr) chọn hàm nào khi không có overload khác?
A. f(int*), vì nullptr phù hợp con trỏ
B. Không hàm nào nhận nullptr trong C++
C. f(int), vì nullptr là số nguyên zero
D. Cả hai cùng exact match và trở nên mơ hồ
Đáp án đúng: A

52. Với void f(int*) và void f(int), gọi f(0) trong C++ chọn hàm nào khi không có overload khác?
A. f(int*), vì 0 luôn ưu tiên null pointer
B. f(int), do literal 0 khớp int
C. Cả hai cùng exact match và trở nên mơ hồ
D. Không hàm nào nhận literal số nguyên 0
Đáp án đúng: B

53. Trong C++17, khai báo int x{3.5}; với braced initialization cho biến nguyên thường dẫn tới điều gì?
A. Chấp nhận và đổi x thành kiểu double
B. Tự tạo một initializer_list<double> cho x
C. Tự làm tròn 3.5 thành 4 trong mọi trường hợp
D. Lỗi narrowing conversion tại lúc biên dịch
Đáp án đúng: D

54. Trong C++17, std::vector<int> v{3, 4}; có nội dung nào khi constructor initializer_list phù hợp tồn tại?
A. Một phần tử mang giá trị số nguyên 34
B. Ba phần tử đều mang giá trị 4
C. Hai phần tử mang giá trị 3 rồi 4
D. Bốn phần tử đều mang giá trị 3
Đáp án đúng: C

55. Với std::pair p(1, 2.0); trong C++17, CTAD thường suy luận kiểu của p là gì?
A. std::pair<double,double> sau promotion
B. std::pair<int,int> do đối số đầu là int
C. std::pair<int,double> theo CTAD
D. std::pair<auto,auto> giữ auto lúc chạy
Đáp án đúng: C

56. Trong C++, yêu cầu tạo chuyên biệt cho một nhóm tham số T* của một function template; cơ chế nào được ngôn ngữ hỗ trợ thay cho function partial specialization?
A. Dùng partial specialization của một hàm bình thường
B. Viết một overload function template phù hợp T*
C. Cấm tạo overload khi tham số chứa con trỏ
D. Định nghĩa function template partial specialization
Đáp án đúng: B

57. Với template<class T> struct Holder và phiên bản Holder<T*> riêng, tính năng nào của C++ cho phép định nghĩa phiên bản thứ hai?
A. Explicit instantiation cho tất cả con trỏ
B. Function template partial specialization
C. Implicit conversion giữa mọi lớp template
D. Class template partial specialization
Đáp án đúng: D

58. Trong C++17, khi dùng kiểu phụ thuộc T::value_type trong một alias, cú pháp nào giúp compiler hiểu tên này là kiểu?
A. Dùng template T::value_type để đánh dấu kiểu
B. Dùng typename T::value_type tại tên phụ thuộc
C. Dùng decltype(T::value_type) trong mọi trường hợp
D. Bỏ mọi từ khóa và buộc tên là biến
Đáp án đúng: B

59. Trong một template C++17, obj có kiểu phụ thuộc T và member get là member template; cú pháp nào chỉ rõ get<int> là template-id?
A. Viết obj.get<int>() với dấu < luôn là phép so
B. Viết obj.constexpr get<int>() ở lời gọi
C. Viết obj.template get<int>() ở lời gọi
D. Viết obj.typename get<int>() ở lời gọi
Đáp án đúng: C

60. Trong two-phase lookup của C++ template, thời điểm tìm tên không phụ thuộc template argument thường là lúc nào?
A. Lúc định nghĩa, trước khi instantiate
B. Sau khi compiler chọn nhánh if constexpr
C. Chỉ khi gọi hàm chuyên biệt ở runtime
D. Khi linker đã liên kết xong mọi object file
Đáp án đúng: A

61. Hàm generic nhận callable và tuple muốn gọi callable bằng các phần tử tuple làm đối số riêng; tiện ích nào của C++17 phù hợp?
A. std::invoke_result chỉ gọi hàm và lưu kết quả
B. std::tuple_size tự gọi callable nhiều lần
C. std::apply bung tuple làm đối số gọi hàm
D. std::get thực hiện mở rộng mọi phần tử tuple
Đáp án đúng: C

62. Trong C++17, std::index_sequence_for<A,B,C> tạo ra chuỗi chỉ số kiểu nào để hỗ trợ mở rộng parameter pack?
A. Chuỗi số theo sizeof của A, B, C
B. Chuỗi có giá trị theo thứ tự ASCII của tên
C. Chuỗi std::index_sequence<0,1,2>
D. Chuỗi std::index_sequence<1,2,3> của ba kiểu
Đáp án đúng: C

63. Trong thư viện generic, std::is_invocable_v<F, Args...> giúp kiểm tra đặc điểm nào tại compile time?
A. F có chạy trong constexpr context hay không
B. F có trả về bool trong mọi lời gọi hay không
C. F có tự động chuyển thành function pointer không
D. Có thể gọi F với các kiểu Args... hay không
Đáp án đúng: D

64. Khi một tham số mẫu có kiểu std::type_identity_t<T> bên cạnh tham số khác suy luận T, mục đích thường dùng là gì?
A. Bắt T phải là một kiểu không có const
B. Tự chọn chung kiểu giữa các đối số
C. Buộc T tạo được đối tượng bằng constructor
D. Ngăn deduce T từ type_identity_t<T>
Đáp án đúng: D

65. Một wrapper variadic muốn chuyển mọi đối số Args&& args tới callable mà không đánh mất value category; biểu thức nào phù hợp?
A. std::forward<Args>(args)... cho toàn bộ pack
B. args... như đối số lvalue cho mọi biến
C. std::decay_t<Args>(args)... sao chép hết pack
D. std::move(args)... cho toàn bộ pack bất kể loại
Đáp án đúng: A
