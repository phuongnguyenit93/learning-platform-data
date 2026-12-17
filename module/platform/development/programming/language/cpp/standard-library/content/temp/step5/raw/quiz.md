Một ứng dụng cần truy cập phần tử theo chỉ số thường xuyên và thêm ở cuối; container nào hợp lý?
A. Dùng std::list với các nút liên kết.
B. Dùng std::vector với phần tử liên tiếp.
C. Dùng std::map với khóa được sắp.
D. Dùng std::set với phần tử duy nhất.
Đáp án đúng: B

Khi vector push_back vượt capacity đang có, điều gì xảy ra với iterator cũ?
A. Chỉ iterator tới phần tử cuối bị vô hiệu.
B. Không iterator cũ nào bị vô hiệu hóa.
C. Chỉ iterator begin() bị vô hiệu hóa.
D. Mọi iterator cũ đều bị vô hiệu hóa.
Đáp án đúng: D

Vector đã reserve đủ và push_back không cấp phát lại; iterator nào vẫn mất hiệu lực?
A. Mọi iterator tới phần tử đã có.
B. Iterator begin() cũ của vector đó.
C. Iterator end() cũ của vector đó.
D. Mọi reference tới phần tử đã có.
Đáp án đúng: C

Với vector đang có size 5, gọi reserve(20) thành công tạo tác động nào?
A. Tăng size thành 20, giữ capacity cũ.
B. Đưa size về 0 và capacity thành 20.
C. Thay năm phần tử bằng giá trị mặc định.
D. Tăng capacity ít nhất 20, giữ size 5.
Đáp án đúng: D

Với vector đang có size 5, gọi resize(8) tạo tác động nào?
A. Capacity đúng 8, size vẫn bằng 5.
B. Size bằng 5, chừa thêm ba phần tử.
C. Size thành 8, thêm ba phần tử mới.
D. Xóa ba phần tử cũ, size còn 2.
Đáp án đúng: C

Cần chèn nhiều phần tử giữa danh sách nhưng giữ tham chiếu tới node khác; chọn gì?
A. Dùng std::vector có bộ nhớ liên tiếp.
B. Dùng std::list có các node ổn định.
C. Dùng std::array có kích thước cố định.
D. Dùng std::basic_string chứa ký tự.
Đáp án đúng: B

Một chương trình phải tra cứu theo khóa và duyệt khóa tăng dần; container nào hợp lý?
A. Dùng std::map có thứ tự theo khóa.
B. Dùng std::unordered_map có khóa băm.
C. Dùng std::queue có thứ tự chèn.
D. Dùng std::stack có thứ tự ngược.
Đáp án đúng: A

Trong std::map<K,V>, operator[] được gọi với khóa chưa có; điều gì có thể xảy ra?
A. Trả iterator end() mà không thay đổi map.
B. Ném out_of_range mà không thay đổi map.
C. Thêm phần tử với V được khởi tạo giá trị.
D. Trả std::nullopt mà không thay đổi map.
Đáp án đúng: C

Muốn lấy value từ std::map nhưng không thêm key nếu vắng mặt; chọn hàm nào?
A. Gọi operator[] và xử lý out_of_range.
B. Gọi insert() và xử lý out_of_range.
C. Gọi at() và xử lý out_of_range.
D. Gọi clear() và xử lý out_of_range.
Đáp án đúng: C

Một std::map insert thêm khóa mới; iterator tới phần tử đã có bị ảnh hưởng thế nào?
A. Mọi iterator trong map bị vô hiệu.
B. Iterator của phần tử cũ vẫn hợp lệ.
C. Chỉ iterator begin() bị vô hiệu.
D. Chỉ iterator end() bị vô hiệu.
Đáp án đúng: B

Cần thêm hoặc xóa dữ liệu thường xuyên ở cả đầu và cuối; chọn container nào?
A. Dùng std::deque hỗ trợ hai đầu.
B. Dùng std::set chỉ theo khóa.
C. Dùng std::map chỉ theo khóa.
D. Dùng std::priority_queue theo heap.
Đáp án đúng: A

Một std::queue xử lý job theo FIFO; pop() xóa phần tử ở đâu?
A. Xóa phần tử đang ở cuối queue.
B. Xóa phần tử đang ở đầu queue.
C. Xóa phần tử lớn nhất của queue.
D. Xóa phần tử nhỏ nhất của queue.
Đáp án đúng: B

Cần một mảng cố định N phần tử và dùng begin()/end(); kiểu nào phù hợp?
A. Dùng std::vector<T> có N cố định.
B. Dùng std::list<T> có N cố định.
C. Dùng std::array<T,N> có N cố định.
D. Dùng std::deque<T> có N cố định.
Đáp án đúng: C

C++20 cần view của vùng bộ nhớ liên tiếp mà không sở hữu dữ liệu; chọn gì?
A. Dùng std::vector<T> cấp phát sở hữu.
B. Dùng std::span<T> trên vùng có sẵn.
C. Dùng std::array<T,N> lưu độc lập.
D. Dùng std::list<T> với các node riêng.
Đáp án đúng: B

Vector erase(pos) tại giữa; iterator từ pos trở đi chịu tác động nào?
A. Giữ hợp lệ nếu không reallocate.
B. Chỉ begin() bị vô hiệu hóa.
C. Chỉ iterator trước pos bị vô hiệu.
D. Bị vô hiệu, bao gồm end() cũ.
Đáp án đúng: D

Trong vòng lặp xóa vector, erase(iterator) trả về gì?
A. Iterator tới phần tử vừa bị xóa.
B. Chỉ số nguyên của phần tử bị xóa.
C. Tổng số phần tử đang được di chuyển.
D. Iterator tới phần tử tiếp theo hợp lệ.
Đáp án đúng: D

std::list::erase(pos) gây mất hiệu lực cho iterator nào?
A. Tất cả iterator sau node bị xóa.
B. Tất cả iterator thuộc std::list.
C. Iterator trỏ tới node vừa bị xóa.
D. Chỉ iterator end() của std::list.
Đáp án đúng: C

unordered_map::erase(iterator) gây mất hiệu lực cho iterator nào?
A. Iterator trỏ phần tử vừa bị xóa.
B. Mọi iterator nằm trong cùng bucket.
C. Mọi iterator trong toàn bộ bảng băm.
D. Mọi iterator sau phần tử bị xóa.
Đáp án đúng: A

Sau khi std::sort một vector, iterator không mất hiệu lực nhưng điều gì thay đổi?
A. Địa chỉ của mọi phần tử trong vector đổi.
B. Số phần tử của vector luôn giảm.
C. Dung lượng capacity của vector luôn tăng.
D. Giá trị tại vị trí được trỏ có thể đổi.
Đáp án đúng: D

Muốn lấy iterator kế tiếp từ std::list mà không sửa iterator gốc; dùng gì?
A. Dùng std::advance(it,1) lấy iterator mới.
B. Dùng std::distance(it,1) lấy iterator mới.
C. Dùng std::next(it) lấy iterator mới.
D. Dùng std::prev(it) lấy iterator mới.
Đáp án đúng: C

std::advance trên iterator của std::list k bước thường có chi phí nào?
A. Hằng số theo số bước cần đi.
B. Logarithmic theo số bước đi.
C. Tuyến tính theo số bước cần đi.
D. Bình phương theo số bước đi.
Đáp án đúng: C

Với iterator random access của vector, std::distance(first,last) có chi phí nào?
A. Tuyến tính vì phải đi qua mọi node.
B. Logarithmic vì dùng một cây tìm.
C. Bình phương vì dùng hai vòng lặp.
D. Hằng số nhờ phép trừ các iterator.
Đáp án đúng: D

Thuật toán chỉ đọc dãy lần lượt một lượt cần category iterator tối thiểu nào?
A. Bidirectional iterator mới đọc được.
B. Random-access iterator mới đọc được.
C. Input iterator đáp ứng lượt đọc.
D. Contiguous iterator mới đọc được.
Đáp án đúng: C

Muốn duyệt std::list theo chiều ngược mà không copy container; dùng gì?
A. Dùng begin() và end() của list.
B. Dùng rbegin() và rend() của list.
C. Dùng cbegin() và cend() của list.
D. Dùng data() và size() của list.
Đáp án đúng: B

Dùng iterator std::map rồi cố sửa it->first; vì sao không phù hợp?
A. Khóa trong value_type của map là const.
B. Value trong value_type của map là const.
C. Mọi iterator của map đều const_iterator.
D. Map không lưu cặp khóa và giá trị.
Đáp án đúng: A

Muốn range-for đọc phần tử tránh sao chép và không cho sửa; nên dùng gì?
A. Dùng auto cho biến phần tử mọi nơi.
B. Dùng auto&& và sửa mọi giá trị.
C. Dùng auto* cho mọi container chuẩn.
D. Dùng const auto& cho biến phần tử.
Đáp án đúng: D

Một string_view trỏ tới std::string cục bộ được return từ hàm; nguy cơ gì?
A. View tự cấp phát giữ dữ liệu sống.
B. View tự sao chép khi return từ hàm.
C. View bị dangling khi string bị hủy.
D. View tự chuyển thành string sở hữu.
Đáp án đúng: C

Một span trỏ vào vector rồi vector reallocate; điều gì cần kiểm tra?
A. Span tự trỏ tới vùng vector mới.
B. Span tự tăng capacity vector nguồn.
C. Span có thể trỏ vào bộ nhớ hết hạn.
D. Span tự trở thành std::array.
Đáp án đúng: C

Một iterator vector đã vô hiệu sau chèn; cách sửa vòng lặp nào an toàn?
A. Tăng iterator cũ thêm một đơn vị.
B. Lấy lại iterator hợp lệ sau khi chèn.
C. Giảm iterator cũ đi một đơn vị.
D. So sánh iterator cũ với end() rồi dùng.
Đáp án đúng: B

Bạn muốn đổi trực tiếp giá trị mà iterator std::set đang trỏ tới; nên làm gì?
A. Xóa rồi chèn giá trị mới vào set.
B. Gán trực tiếp *it bằng giá trị mới.
C. Gán trực tiếp it->first thành giá trị.
D. Gọi reserve trước khi đổi khóa.
Đáp án đúng: A

Một iterator lấy từ cbegin() của vector bảo đảm gì qua iterator này?
A. Không thể đổi size vector tại bất cứ đâu.
B. Không thể có thread khác sửa vector.
C. Không thể sửa phần tử qua iterator đó.
D. Không thể tạo iterator mới của vector.
Đáp án đúng: C

Cần sắp xếp vector tăng dần bằng thư viện chuẩn; chọn gì?
A. Dùng std::sort trên khoảng iterator.
B. Dùng std::merge trên khoảng iterator.
C. Dùng std::rotate trên khoảng iterator.
D. Dùng std::unique trên khoảng iterator.
Đáp án đúng: A

Một std::list không có random access; muốn sắp xếp nó thì dùng gì?
A. Dùng std::sort(list.begin(),list.end()).
B. Dùng std::partial_sort cho list iterator.
C. Dùng member function list.sort().
D. Dùng std::nth_element cho list iterator.
Đáp án đúng: C

Nhiều bản ghi có cùng key và cần giữ thứ tự tương đối sau sort; chọn gì?
A. Dùng std::sort với comparator.
B. Dùng std::partition với comparator.
C. Dùng std::make_heap với comparator.
D. Dùng std::stable_sort với comparator.
Đáp án đúng: D

Comparator của std::sort phải mô tả quan hệ nào?
A. Strict weak ordering trên giá trị.
B. Quan hệ đối xứng trên mọi cặp.
C. Quan hệ lớn hơn hoặc bằng ở mọi cặp.
D. Quan hệ tùy ý thay đổi qua các lần gọi.
Đáp án đúng: A

Muốn tìm value trong vector chưa sắp xếp; chọn thuật toán nào?
A. Dùng std::binary_search trên khoảng.
B. Dùng std::find trên khoảng iterator.
C. Dùng std::lower_bound trên khoảng.
D. Dùng std::equal_range trên khoảng.
Đáp án đúng: B

Dãy tăng dần cần vị trí đầu tiên không nhỏ hơn x; chọn gì?
A. Dùng std::lower_bound để lấy iterator.
B. Dùng std::upper_bound để lấy iterator.
C. Dùng std::min_element để lấy iterator.
D. Dùng std::adjacent_find để lấy iterator.
Đáp án đúng: A

Trong dãy đã sắp, upper_bound(x) trả về iterator tới đâu?
A. Phần tử đầu tiên lớn hoặc bằng x.
B. Phần tử đầu tiên lớn hơn x.
C. Phần tử cuối nhỏ hơn hoặc bằng x.
D. Phần tử đầu tiên khác x.
Đáp án đúng: B

Trong C++20, muốn xóa mọi phần tử bằng x khỏi vector; hàm nào gọn?
A. Dùng std::erase(vec,x) trực tiếp.
B. Dùng std::remove(vec,x) trực tiếp.
C. Dùng std::unique(vec,x) trực tiếp.
D. Dùng std::partition(vec,x) trực tiếp.
Đáp án đúng: A

Vector áp dụng std::remove_if nhưng chưa erase; size của nó ra sao?
A. Size không đổi, giá trị được dồn lại.
B. Size giảm đúng số phần tử bị loại.
C. Size tăng thêm phần tử từ buffer.
D. Size trở thành không xác định.
Đáp án đúng: A

Muốn tính tổng bằng std::accumulate và nhận long long; cần chú ý gì?
A. Dùng giá trị khởi tạo kiểu int.
B. Bỏ giá trị khởi tạo khi gọi hàm.
C. Thêm comparator cho phép tính.
D. Dùng giá trị khởi tạo kiểu long long.
Đáp án đúng: D

std::count_if trả về đại lượng nào cho một predicate?
A. Iterator đầu tiên có predicate true.
B. Iterator cuối cùng có predicate true.
C. Index đầu tiên có predicate true.
D. Số phần tử mà predicate trả true.
Đáp án đúng: D

Muốn biết mọi phần tử đều đạt điều kiện và có thể dừng khi thấy sai; chọn gì?
A. Dùng std::any_of với predicate.
B. Dùng std::none_of với predicate.
C. Dùng std::all_of với predicate.
D. Dùng std::for_each với predicate.
Đáp án đúng: C

Muốn biết có ít nhất một phần tử đáp ứng predicate; chọn gì?
A. Dùng std::any_of với predicate.
B. Dùng std::all_of với predicate.
C. Dùng std::none_of với predicate.
D. Dùng std::find_if_not với predicate.
Đáp án đúng: A

Muốn xáo trộn vector bằng generator ngẫu nhiên đúng giao diện; chọn gì?
A. Dùng std::sort với generator.
B. Dùng std::rotate với generator.
C. Dùng std::merge với generator.
D. Dùng std::shuffle với generator.
Đáp án đúng: D

Hai dãy đã sắp cần trộn thành một dãy sắp xếp; chọn gì?
A. Dùng std::merge với output iterator.
B. Dùng std::unique với output iterator.
C. Dùng std::rotate với output iterator.
D. Dùng std::remove với output iterator.
Đáp án đúng: A

Muốn lấy phần giao của hai dãy đã sắp cùng quy tắc; thuật toán nào phù hợp?
A. Dùng std::set_union trên hai dãy.
B. Dùng std::set_intersection trên hai dãy.
C. Dùng std::set_difference trên hai dãy.
D. Dùng std::set_symmetric_difference.
Đáp án đúng: B

Muốn đưa phần tử thỏa predicate lên trước và không cần giữ thứ tự ban đầu; chọn gì?
A. Dùng std::stable_sort với predicate.
B. Dùng std::find_if với predicate.
C. Dùng std::partition với predicate.
D. Dùng std::adjacent_find với predicate.
Đáp án đúng: C

Sau std::nth_element ở index k, bảo đảm chính nào được giữ?
A. Phần tử k như ở vị trí sau sort đủ.
B. Mọi phần tử trước k đều đã sắp xếp.
C. Mọi phần tử sau k đều đã sắp xếp.
D. Dãy luôn tăng dần sau thuật toán.
Đáp án đúng: A

Chỉ cần k phần tử đầu nhỏ nhất đã được sắp xếp; thuật toán nào hữu ích?
A. Dùng std::nth_element để sort đầu.
B. Dùng std::partition với middle.
C. Dùng std::partial_sort với middle.
D. Dùng std::stable_partition với middle.
Đáp án đúng: C

Muốn lấy iterator đến phần tử nhỏ nhất của container; dùng gì?
A. Dùng std::min để lấy iterator.
B. Dùng std::lower_bound trên dãy bất kỳ.
C. Dùng std::sort rồi lấy iterator cuối.
D. Dùng std::min_element trên phạm vi.
Đáp án đúng: D

Đưa std::list vào std::ranges::sort có điểm giới hạn nào?
A. Thuật toán chỉ đòi input iterator.
B. Thuật toán đòi random-access iterator.
C. Thuật toán chỉ đòi output iterator.
D. Thuật toán chỉ đòi forward iterator.
Đáp án đúng: B

C++20 cần lọc số chẵn mà chưa materialize vector mới; chọn adapter nào?
A. Dùng std::views::transform với predicate.
B. Dùng std::views::filter với predicate.
C. Dùng std::views::reverse với predicate.
D. Dùng std::views::drop với predicate.
Đáp án đúng: B

Muốn biến mỗi phần tử range thành bình phương theo kiểu lazy; chọn adapter nào?
A. Dùng std::views::transform với hàm.
B. Dùng std::views::filter với hàm.
C. Dùng std::views::take với hàm.
D. Dùng std::views::common với hàm.
Đáp án đúng: A

Một filter_view chưa được duyệt; đánh giá nào thường đúng?
A. Mọi phần tử đã được copy vào vector.
B. Mọi phần tử nguồn đã bị xóa khỏi range.
C. Mọi phần tử đã được sort theo predicate.
D. Phần lớn lọc được thực hiện lúc duyệt.
Đáp án đúng: D

Một range cần lấy tối đa ba phần tử đầu khi duyệt; dùng gì?
A. Dùng std::views::drop(3) trong pipeline.
B. Dùng std::views::take(3) trong pipeline.
C. Dùng std::views::split(3) trong pipeline.
D. Dùng std::views::reverse(3) trong pipeline.
Đáp án đúng: B

Một range cần bỏ qua năm phần tử đầu khi duyệt; dùng gì?
A. Dùng std::views::take(5) trong pipeline.
B. Dùng std::views::all(5) trong pipeline.
C. Dùng std::views::reverse(5) trong pipeline.
D. Dùng std::views::drop(5) trong pipeline.
Đáp án đúng: D

Filter view giữ tham chiếu tới vector đã bị destroy; nguy cơ nào?
A. View có thể trỏ tới vùng đã hết lifetime.
B. View tự giữ vùng vector còn sống.
C. View tự copy tất cả phần tử vào heap.
D. View tự đổi thành std::list sở hữu.
Đáp án đúng: A

Muốn tìm x trong vector bằng thuật toán ranges nhận range; dùng gì?
A. Dùng std::views::find(vec,x).
B. Dùng std::ranges::search(x,vec).
C. Dùng std::views::count(vec,x).
D. Dùng std::ranges::find(vec,x).
Đáp án đúng: D

Một view tham chiếu vector và vector reallocate sau khi tạo iterator của view; cần làm gì?
A. Tiếp tục dùng iterator vì view tự cập nhật.
B. Tạo lại iterator theo vùng dữ liệu mới.
C. Gọi erase bằng iterator cũ của view.
D. Gọi move lên iterator đã vô hiệu.
Đáp án đúng: B

Một transform view phụ thuộc biến bên ngoài đổi theo thời gian; hệ quả nào?
A. Giá trị tính được có thể đổi khi duyệt lại.
B. View luôn snapshot toàn bộ giá trị đầu ra.
C. View tự khóa các biến được capture.
D. View luôn sinh ra const std::vector.
Đáp án đúng: A

Cần trả chuỗi còn hợp lệ sau khi buffer nguồn bị hủy; kiểu nào nên sở hữu dữ liệu?
A. Dùng std::string để sở hữu ký tự.
B. Dùng std::string_view để sở hữu.
C. Dùng const char* để sở hữu ký tự.
D. Dùng std::span<char> để sở hữu.
Đáp án đúng: A

Một hàm chỉ đọc chuỗi còn sống và tránh copy dữ liệu; kiểu nào phù hợp?
A. Dùng std::string tạo bản sao bắt buộc.
B. Dùng std::ostringstream chứa ký tự.
C. Dùng std::string_view cho vùng ký tự.
D. Dùng std::filesystem::path cho ký tự.
Đáp án đúng: C

Trong C++20, std::string::substr(pos,count) trả về gì?
A. Một std::string mới chứa chuỗi con.
B. Một std::string_view trỏ vào nguồn.
C. Một iterator đến vị trí pos trong nguồn.
D. Một std::span<char> tham chiếu nguồn.
Đáp án đúng: A

string_view được tạo từ temporary std::string; rủi ro gì?
A. View tự tăng reference count string.
B. View tự cấp phát ký tự trên heap.
C. View tự khóa vùng nhớ tránh bị free.
D. View không kéo dài lifetime của string.
Đáp án đúng: D

from_chars chỉ parse một tiền tố hợp lệ; kết quả có thông tin nào?
A. Con trỏ vị trí dừng và mã lỗi parse.
B. Iterator đầu cùng vector token mới.
C. Chuỗi dư được cấp phát riêng.
D. Exception chứa thông tin mã lỗi.
Đáp án đúng: A

std::string::find không thấy chuỗi con; kết quả trả về là gì?
A. Trả về std::string::end() báo không thấy.
B. Trả về std::string::npos báo không thấy.
C. Trả về nullptr báo không thấy.
D. Trả về std::nullopt báo không thấy.
Đáp án đúng: B

std::string::at(i) với index ngoài phạm vi có hành vi nào?
A. Trả ký tự zero khi i không hợp lệ.
B. Tự mở rộng string đến index i.
C. Luôn có UB giống operator[] ngoài phạm vi.
D. Ném std::out_of_range khi i không hợp lệ.
Đáp án đúng: D

Con trỏ lấy từ string::data() sẽ ra sao nếu string reallocate?
A. Con trỏ cũ luôn theo vùng nhớ mới.
B. Con trỏ cũ có thể mất hiệu lực.
C. Con trỏ cũ tự sở hữu vùng cũ.
D. Con trỏ cũ được cập nhật tự động.
Đáp án đúng: B

std::string chứa byte '\0' giữa các ký tự; size() xử lý gì?
A. Dừng đếm tại byte zero đầu.
B. Bỏ qua tất cả byte zero ở giữa.
C. Đếm byte đó trong độ dài chuỗi.
D. Đếm từ byte zero cuối về sau.
Đáp án đúng: C

Muốn chuyển giá trị int thành string bằng tiện ích chuẩn; chọn gì?
A. Dùng std::to_string với số nguyên.
B. Dùng std::from_chars với số nguyên.
C. Dùng std::stoi với số nguyên.
D. Dùng std::strtok với số nguyên.
Đáp án đúng: A

Muốn đo thời gian trôi qua mà tránh đồng hồ hệ thống đổi; chọn clock nào?
A. Dùng std::chrono::system_clock.
B. Dùng std::chrono::file_clock.
C. Dùng std::chrono::local_t.
D. Dùng std::chrono::steady_clock.
Đáp án đúng: D

Muốn lấy mốc thời gian theo đồng hồ lịch hệ thống; chọn clock nào?
A. Dùng std::chrono::steady_clock.
B. Dùng std::chrono::high_resolution_clock.
C. Dùng std::chrono::duration_clock.
D. Dùng std::chrono::system_clock.
Đáp án đúng: D

Hai time_point của cùng clock cần tính thời lượng; thao tác nào?
A. Lấy start + end để được duration.
B. Lấy end - start để được duration.
C. Lấy end / start để được duration.
D. Lấy start * end để được duration.
Đáp án đúng: B

Cần chuyển duration microseconds nguyên sang milliseconds nguyên; dùng gì?
A. Dùng duration_cast sang milliseconds.
B. Dùng time_point_cast sang milliseconds.
C. Dùng system_clock sang milliseconds.
D. Dùng steady_clock sang milliseconds.
Đáp án đúng: A

Muốn biểu diễn thời lượng 250 mili giây; kiểu nào đúng?
A. Dùng std::chrono::milliseconds{250}.
B. Dùng std::chrono::seconds{250}.
C. Dùng std::chrono::minutes{250}.
D. Dùng std::chrono::hours{250}.
Đáp án đúng: A

duration_cast từ 1500ms sang seconds kiểu nguyên trả count() nào?
A. Trả 2 vì làm tròn lên.
B. Trả 0 vì chưa đủ hai giây.
C. Trả 1 vì bỏ phần giây lẻ.
D. Trả 1500 vì vẫn dùng ms.
Đáp án đúng: C

Với C++14 chrono literals, ngủ thread trong 200ms thì dùng gì?
A. Dùng std::this_thread::yield_for(200ms).
B. Dùng std::chrono::sleep_for(200ms).
C. Dùng std::this_thread::sleep_for(200ms).
D. Dùng std::future::sleep_for(200ms).
Đáp án đúng: C

Cần đọc dữ liệu văn bản từ tệp qua iostream; chọn class nào?
A. Dùng std::ofstream để mở tệp đọc.
B. Dùng std::ostringstream để mở tệp đọc.
C. Dùng std::istringstream để mở tệp đọc.
D. Dùng std::ifstream để mở tệp đọc.
Đáp án đúng: D

Cần ghi nội dung vào tệp bằng luồng C++ chuẩn; chọn class nào?
A. Dùng std::ifstream để mở tệp ghi.
B. Dùng std::istringstream để mở tệp ghi.
C. Dùng std::ofstream để mở tệp ghi.
D. Dùng std::ostringstream để mở tệp ghi.
Đáp án đúng: C

Muốn ghi nối thêm cuối file thay vì cắt nội dung cũ; cờ nào phù hợp?
A. Dùng std::ios::trunc trong open mode.
B. Dùng std::ios::app trong open mode.
C. Dùng std::ios::ate trong open mode.
D. Dùng std::ios::in trong open mode.
Đáp án đúng: B

Ghi binary bytes ra file và muốn tránh biến đổi kiểu text; cờ nào phù hợp?
A. Dùng std::ios::app trong open mode.
B. Dùng std::ios::trunc trong open mode.
C. Dùng std::ios::binary trong open mode.
D. Dùng std::ios::ate trong open mode.
Đáp án đúng: C

Một chương trình đọc số bằng operator>> rồi getline, vì sao có thể nhận dòng rỗng?
A. getline tự gọi clear() trước khi đọc dòng.
B. operator>> tự xóa tất cả khoảng trắng.
C. getline tự bỏ qua dòng đầu mỗi lần.
D. Ký tự xuống dòng vẫn còn ở input stream.
Đáp án đúng: D

Muốn đọc cả dòng kể cả dấu cách từ istream vào string; chọn gì?
A. Dùng stream >> line lấy mọi dấu cách.
B. Dùng std::getline(stream,line) phù hợp.
C. Dùng stream.get() gán thẳng vào string.
D. Dùng stream.peek() gán thẳng vào string.
Đáp án đúng: B

Một lần trích số qua operator>> gặp ký tự không thể parse; trạng thái nào thường được bật?
A. eofbit luôn bật dù dữ liệu vẫn còn.
B. failbit biểu thị phép trích xuất thất bại.
C. badbit luôn báo tệp đã bị xóa.
D. goodbit luôn bật khi không throw.
Đáp án đúng: B

Muốn kiểm tra phép đọc số vừa thành công trước khi dùng value; mẫu nào đúng?
A. Dùng if (stream.good()) trước đọc.
B. Dùng if (stream.eof()) trước đọc.
C. Dùng if (stream.is_open()) trước đọc.
D. Dùng if (stream >> value) kiểm tra.
Đáp án đúng: D

Sau lỗi parse, muốn tiếp tục dùng istringstream với input mới; bước nào cần có?
A. Gọi flush() để xóa trạng thái lỗi.
B. Gọi peek() để xóa trạng thái lỗi.
C. Gọi clear() để xóa trạng thái lỗi.
D. Gọi tellg() để xóa trạng thái lỗi.
Đáp án đúng: C

Muốn đổi vị trí đọc của ifstream đến offset hợp lệ; gọi gì?
A. Dùng seekp() để đặt vị trí đọc.
B. Dùng seekg() để đặt vị trí đọc.
C. Dùng tellp() để đặt vị trí đọc.
D. Dùng flush() để đặt vị trí đọc.
Đáp án đúng: B

Một output stream cần đẩy dữ liệu đang đệm ngay; chọn thao tác nào?
A. Dùng std::ws với output stream.
B. Dùng std::quoted với output stream.
C. Dùng std::flush với output stream.
D. Dùng std::hex với output stream.
Đáp án đúng: C

std::endl khác ký tự '\n' ở hành vi nào khi ghi stream?
A. Nó tự xóa file sau khi xuống dòng.
B. Nó flush bên cạnh việc xuống dòng.
C. Nó chuyển stream sang binary mode.
D. Nó reset mọi format flag về mặc định.
Đáp án đúng: B

Muốn in bool thành true/false thay vì 1/0 qua stream; dùng gì?
A. Dùng std::fixed trên stream.
B. Dùng std::boolalpha trên stream.
C. Dùng std::hex trên stream.
D. Dùng std::showbase trên stream.
Đáp án đúng: B

Muốn đặt chiều rộng tối thiểu cho lần xuất tiếp vào stream; chọn gì?
A. Dùng std::setw với độ rộng phù hợp.
B. Dùng std::setfill với độ rộng phù hợp.
C. Dùng std::setprecision với độ rộng phù hợp.
D. Dùng std::setbase với độ rộng phù hợp.
Đáp án đúng: A

Muốn parse hai token từ string trong RAM qua interface luồng; chọn gì?
A. Dùng getline trên std::ofstream.
B. Dùng operator<< trên std::ifstream.
C. Dùng operator>> trên std::istringstream.
D. Dùng seekp trên std::ostringstream.
Đáp án đúng: C

Một std::ofstream ra khỏi scope và destructor chạy; kết quả thường là gì?
A. File luôn mở cho tới khi process kết thúc.
B. File đã ghi sẽ tự bị xóa khi hết scope.
C. Một bản sao stream sẽ tiếp tục ghi.
D. File stream được đóng theo cơ chế RAII.
Đáp án đúng: D

Muốn ghép tên file vào đường dẫn thư mục theo path API; chọn gì?
A. Dùng operator+ trên std::filesystem::path.
B. Dùng operator* trên std::filesystem::path.
C. Dùng operator/ trên std::filesystem::path.
D. Dùng operator% trên std::filesystem::path.
Đáp án đúng: C

Muốn duyệt nội dung trực tiếp của thư mục, không đi sâu; chọn gì?
A. Dùng std::filesystem::directory_iterator.
B. Dùng std::filesystem::recursive_directory_iterator.
C. Dùng std::istream_iterator<std::string>.
D. Dùng std::back_insert_iterator<std::string>.
Đáp án đúng: A

Muốn duyệt thư mục và các thư mục con theo đệ quy; chọn gì?
A. Dùng directory_iterator chỉ duyệt một cấp.
B. Dùng ostream_iterator để đi vào thư mục.
C. Dùng reverse_iterator để đi vào thư mục.
D. Dùng recursive_directory_iterator phù hợp.
Đáp án đúng: D

Thao tác filesystem có thể lỗi và cần nhận std::error_code thay vì exception; chọn gì?
A. Dùng overload luôn trả std::optional.
B. Dùng overload nhận std::error_code&.
C. Dùng overload chỉ nhận std::exception.
D. Dùng overload nhận chrono::duration.
Đáp án đúng: B

Muốn đọc phần đuôi mở rộng từ filesystem::path; method nào?
A. Dùng path.filename() để lấy đuôi.
B. Dùng path.extension() để lấy đuôi.
C. Dùng path.parent_path() để lấy đuôi.
D. Dùng path.root_name() để lấy đuôi.
Đáp án đúng: B

Muốn xóa một tệp mà không xóa cả cây thư mục; chọn gì?
A. Dùng std::filesystem::remove(path).
B. Dùng std::filesystem::remove_all(path).
C. Dùng std::filesystem::copy_file(path).
D. Dùng std::filesystem::create_directories(path).
Đáp án đúng: A

Nếu file bị sửa sau khi exists() trả true nhưng trước open(), vấn đề nào xảy ra?
A. Exists giữ khóa file đến cuối hàm caller.
B. Có race giữa bước kiểm tra và dùng file.
C. Exists lưu snapshot toàn bộ dữ liệu file.
D. Exists tự mở file để ngăn thay đổi.
Đáp án đúng: B

Muốn lấy kích thước tệp thường bằng filesystem; dùng gì?
A. Dùng std::filesystem::status(path).
B. Dùng std::filesystem::exists(path).
C. Dùng std::filesystem::is_empty(path).
D. Dùng std::filesystem::file_size(path).
Đáp án đúng: D

Cần biểu diễn có hoặc không có giá trị kiểu T mà không dùng con trỏ sở hữu; chọn gì?
A. Dùng std::optional<T> theo hợp đồng.
B. Dùng std::shared_ptr<T> bắt buộc.
C. Dùng std::variant<T> với một type.
D. Dùng std::function<T> để chứa T.
Đáp án đúng: A

Một giá trị có thể là int hoặc string và muốn type-safe access; chọn gì?
A. Dùng std::any<int,std::string>.
B. Dùng std::variant<int,std::string>.
C. Dùng std::optional<int,std::string>.
D. Dùng std::tuple<int,std::string>.
Đáp án đúng: B

Một vector chứa unique_ptr và cần chuyển sở hữu sang vector khác; dùng gì?
A. Dùng std::copy cho phần tử cần chuyển.
B. Dùng std::ref cho phần tử cần chuyển.
C. Dùng std::as_const cho phần tử chuyển.
D. Dùng std::move cho phần tử cần chuyển.
Đáp án đúng: D

Một object cần sở hữu duy nhất tài nguyên heap; smart pointer nào?
A. Dùng std::unique_ptr cho quyền sở hữu.
B. Dùng std::shared_ptr cho quyền sở hữu.
C. Dùng std::weak_ptr cho quyền sở hữu.
D. Dùng std::function cho quyền sở hữu.
Đáp án đúng: A

Một future từ tác vụ async cần lấy kết quả và phát lại exception của tác vụ; gọi gì?
A. Dùng future.wait() để nhận kết quả hoặc lỗi.
B. Dùng future.valid() để nhận kết quả hoặc lỗi.
C. Dùng future.share() để nhận kết quả hoặc lỗi.
D. Dùng future.get() để nhận kết quả hoặc lỗi.
Đáp án đúng: D

Một vector đã xóa phần tử rồi gọi shrink_to_fit; bảo đảm nào đúng?
A. Capacity chắc chắn trở thành size hiện tại.
B. Size sẽ trở thành capacity cũ của vector.
C. Đây là yêu cầu giảm capacity không bắt buộc.
D. Mọi iterator chắc chắn được giữ hợp lệ.
Đáp án đúng: C
