Bạn sẽ mô tả từng giai đoạn tiền xử lý, biên dịch, hợp dịch và liên kết một chương trình C nhiều tệp như thế nào, và bạn kiểm tra lỗi ở từng giai đoạn bằng thông tin nào?
Khi hai tệp nguồn C dùng chung một hàm nhưng một bên khai báo sai kiểu tham số trong header, bạn sẽ phân tích rủi ro và tổ chức khai báo hàm thống nhất ra sao?
Một nhóm khai báo biến toàn cục trong header rồi include header từ ba tệp nguồn và gặp lỗi định nghĩa trùng khi liên kết; bạn sẽ giải thích nguyên nhân và cách phân chia khai báo với định nghĩa như thế nào?
Bạn sẽ so sánh internal linkage, external linkage và trường hợp không có linkage của định danh trong C như thế nào khi thiết kế các hàm và biến dành riêng cho từng tệp nguồn?
Khi một hàm được đánh dấu static ở tệp triển khai nhưng tệp khác cố gọi thông qua khai báo extern, bạn sẽ chẩn đoán lỗi linker và xác định phạm vi công khai của hàm ra sao?
Một chương trình C biên dịch từng tệp thành object thành công nhưng báo undefined reference ở bước liên kết; bạn sẽ khoanh vùng nguyên nhân từ symbol, object file và thư viện như thế nào?
Khi xây thư viện C dùng lại cho nhiều ứng dụng, bạn sẽ chọn nội dung public header, private header và tệp triển khai theo tiêu chí nào để giảm phụ thuộc và tránh lộ chi tiết nội bộ?
Bạn sẽ giải thích tác dụng của include guard hoặc pragma once đối với tệp header như thế nào, và vì sao chúng không thay thế được quy tắc một định nghĩa biến ở bước liên kết?
Một macro tính bình phương gây hành vi bất ngờ khi đối số có toán tử tăng hoặc biểu thức phức tạp; bạn sẽ phân tích tác dụng phụ và lựa chọn thay thế bằng hàm như thế nào?
Khi mã nguồn cần biên dịch trên GCC, Clang và MSVC, bạn sẽ thiết kế cấu hình compiler, warning level và kiểm soát phần mở rộng không chuẩn ra sao?
Một build chỉ hỏng trên một máy vì thứ tự include header khác nhau, trong khi từng tệp tự biên dịch được trên máy khác; bạn sẽ làm gì để phát hiện phụ thuộc include ẩn và kiểm tra header độc lập?
Bạn sẽ xác định tiêu chí dùng thư viện tĩnh và thư viện động cho một ứng dụng C cần cập nhật bảo mật và phân phối trên nhiều hệ điều hành như thế nào?
Khi triển khai thư viện C cung cấp API callback cho mã ứng dụng, bạn sẽ thiết kế kiểu con trỏ hàm, dữ liệu ngữ cảnh và quy tắc thời gian sống của callback ra sao?
Bạn sẽ giải thích khác biệt giữa truyền tham số theo giá trị và truyền địa chỉ qua con trỏ trong C như thế nào khi cần một hàm thay đổi nhiều kết quả đầu ra?
Một hàm trả về con trỏ tới mảng cục bộ trên stack, khiến dữ liệu hoạt động lúc đầu nhưng sai sau một lời gọi khác; bạn sẽ đánh giá lifetime và thiết kế lại hợp đồng trả kết quả như thế nào?
Khi một hàm đệ quy xử lý cây dữ liệu có độ sâu không giới hạn, bạn sẽ đánh giá giới hạn stack, điều kiện dừng và phương án duyệt lặp như thế nào?
Một API hàm C nhận số lượng tham số thay đổi theo format string; bạn sẽ mô tả cách sử dụng cơ chế variadic và những kiểm tra cần có để tránh lệch kiểu đối số ra sao?
Bạn sẽ phân biệt ý nghĩa của const ở dữ liệu được trỏ tới và ở bản thân con trỏ như thế nào khi xây chữ ký hàm chỉ đọc hoặc thay đổi bộ đệm?
Một hàm xử lý mảng nhận hai con trỏ có thể trỏ chồng vùng nhớ; bạn sẽ cân nhắc điều kiện dùng restrict và hệ quả của việc vi phạm cam kết không alias như thế nào?
Bạn sẽ giải thích vì sao tham số mảng trong hàm thường được điều chỉnh thành kiểu con trỏ, và điều đó ảnh hưởng đến sizeof cùng việc truyền độ dài mảng như thế nào?
Một vòng lặp ghi vào vị trí đúng bằng số phần tử của mảng làm chương trình đôi khi chạy được, đôi khi hỏng; bạn sẽ phân tích giới hạn mảng và hành vi không xác định như thế nào?
Bạn sẽ mô tả phạm vi hợp lệ của phép toán cộng trừ trên con trỏ trong cùng một mảng, kể cả con trỏ one-past-end, và các thao tác nào không được thực hiện ra sao?
Khi cần tính khoảng cách giữa hai phần tử của cùng mảng rồi truyền kết quả qua API, bạn sẽ lựa chọn ptrdiff_t, size_t hay kiểu số nguyên khác và lý giải thế nào?
Một hàm xử lý chuỗi nhận mảng ký tự không có byte kết thúc null nhưng lại gọi strlen, dẫn đến đọc vượt giới hạn; bạn sẽ thiết kế hợp đồng buffer và độ dài đầu vào như thế nào?
Khi đọc một dòng văn bản từ stdin vào bộ đệm có giới hạn, bạn sẽ so sánh fgets với scanf và xử lý trường hợp dòng dài hơn bộ đệm ra sao?
Một chương trình dùng mảng hai chiều có kích thước cột xác định lúc chạy, nhưng lời gọi hàm bị khai báo kiểu con trỏ không tương thích; bạn sẽ phân tích representation và kiểu tham số cần có như thế nào?
Bạn sẽ đánh giá việc dùng variable length array trong chương trình cần chuyển giữa trình biên dịch và phiên bản chuẩn C khác nhau như thế nào, gồm cả nguy cơ cấp phát trên stack?
Khi một struct chứa flexible array member ở cuối để lưu payload có độ dài thay đổi, bạn sẽ thiết kế kích thước cấp phát, quyền sở hữu và kiểm tra giới hạn như thế nào?
Một struct được ghi thẳng ra file rồi đọc trên máy khác và sai dữ liệu do padding, alignment hoặc kiến trúc; bạn sẽ thiết kế định dạng serialize ổn định như thế nào?
Bạn sẽ so sánh designated initializer với khởi tạo theo vị trí cho một struct thường xuyên bổ sung trường mới, và những lỗi tương thích nào cần kiểm thử ra sao?
Một API tính toán nhận struct rất lớn theo giá trị trong nhiều vòng lặp, nhưng caller cũng không được sửa dữ liệu gốc; bạn sẽ cân nhắc truyền theo giá trị hay con trỏ const như thế nào?
Khi enum trạng thái được ghi vào dữ liệu lâu dài hoặc truyền qua mạng, bạn sẽ đánh giá nguy cơ thay đổi giá trị enum và thiết kế mapping phiên bản ra sao?
Bạn sẽ phân biệt typedef alias với struct tag khi thiết kế public header C, và cách chọn tên thế nào để tránh xung đột và bảo đảm người dùng hiểu kiểu dữ liệu?
Một union lưu nhiều dạng bản tin nhưng mã ứng dụng đọc nhầm thành viên vừa không được ghi, bạn sẽ tổ chức trường phân biệt loại và kiểm tra quyền truy cập như thế nào?
Khi dùng bit-field trong struct cho cờ trạng thái rồi gửi trực tiếp các byte qua giao thức mạng, bạn sẽ phân tích các yếu tố implementation-defined và cách mã hóa thay thế ra sao?
Bạn sẽ kiểm tra endianness, kích thước kiểu nguyên thủy và alignment khi trao đổi dữ liệu nhị phân giữa hai nền tảng như thế nào mà không phụ thuộc trực tiếp bố cục bộ nhớ?
Một chương trình nhận số phần tử từ người dùng rồi gọi malloc theo phép nhân số lượng với kích thước phần tử; bạn sẽ kiểm tra tràn số và giới hạn cấp phát trước khi sử dụng con trỏ ra sao?
Bạn sẽ so sánh malloc, calloc và realloc về nội dung khởi tạo, thay đổi kích thước và hợp đồng khi cấp phát thất bại như thế nào trong một thư viện xử lý mảng động?
Một chương trình gán trực tiếp kết quả realloc vào con trỏ duy nhất đang quản lý bộ đệm, khiến bộ nhớ cũ bị mất nếu realloc trả null; bạn sẽ thiết kế lại quy trình mở rộng an toàn như thế nào?
Khi ứng dụng gọi malloc với kích thước bằng không, bạn sẽ giải thích các hành vi được chuẩn cho phép và cách viết mã không phụ thuộc kết quả riêng của thư viện như thế nào?
Một hàm trả con trỏ trỏ vào bộ đệm đã được free trong nhánh xử lý lỗi, khiến lỗi chỉ xuất hiện khi chạy tải cao; bạn sẽ phát hiện và ngăn tình trạng use-after-free bằng quy tắc nào?
Hai thành phần cùng tin rằng mình sở hữu một con trỏ được cấp phát động và đều gọi free khi kết thúc; bạn sẽ thiết kế hợp đồng quyền sở hữu để tránh double-free như thế nào?
Một chương trình đọc hàng triệu dòng từ file nhưng mức sử dụng RAM cứ tăng dù xử lý từng dòng; bạn sẽ điều tra đường đi cấp phát, các nhánh lỗi và vị trí giải phóng bộ nhớ ra sao?
Khi API C trả về bộ đệm heap cho caller, bạn sẽ mô tả rõ ai có trách nhiệm giải phóng, allocator tương ứng và cách ứng xử khi caller bỏ dở thao tác như thế nào?
Một struct chứa con trỏ tới chuỗi được copy bằng phép gán struct, sau đó một bản ghi sửa nội dung hoặc free chuỗi; bạn sẽ phân tích shallow copy, deep copy và nguy cơ alias như thế nào?
Bạn sẽ so sánh thời gian sống của biến automatic, static storage duration và vùng nhớ được cấp phát động khi một con trỏ thoát khỏi phạm vi hàm như thế nào?
Một hàm lưu địa chỉ của compound literal được tạo trong block và dùng lại sau khi block kết thúc; bạn sẽ xác định thời gian sống đối tượng và cách giữ dữ liệu hợp lệ ra sao?
Khi dữ liệu cần căn chỉnh theo yêu cầu của SIMD hoặc thiết bị, bạn sẽ xác minh alignment của vùng nhớ và lựa chọn cơ chế cấp phát phù hợp với nền tảng như thế nào?
Một thư viện nhúng lưu địa chỉ thiết bị trong kiểu số nguyên rồi chuyển sang con trỏ trên hệ máy khác, khiến chương trình lỗi; bạn sẽ đánh giá tính portability của phép chuyển đổi và kiểu dữ liệu liên quan ra sao?
Khi cần đọc cùng bốn byte dưới góc nhìn số thực hoặc số nguyên, bạn sẽ phân tích strict aliasing, object representation và phương án thao tác hợp lệ để tránh hành vi không xác định như thế nào?
Một biến cục bộ không được khởi tạo vẫn được đưa vào phép tính, nhưng bản debug có vẻ đúng còn bản tối ưu trả kết quả ngẫu nhiên; bạn sẽ giải thích rủi ro và quy trình phát hiện ra sao?
Khi cộng hai số nguyên có dấu từ dữ liệu đầu vào có thể vượt phạm vi biểu diễn, bạn sẽ phân biệt undefined behavior với kiểm tra tràn an toàn trước phép cộng như thế nào?
Bạn sẽ mô tả các tính chất của số nguyên không dấu khi cộng hoặc nhân vượt miền biểu diễn và cách tránh nhầm lẫn giữa wraparound hợp lệ với lỗi logic nghiệp vụ như thế nào?
Một parser chuyển size_t lớn sang int rồi dùng làm độ dài bộ đệm, khiến giá trị âm hoặc bị cắt cụt trên kiến trúc khác; bạn sẽ kiểm tra chuyển kiểu và giới hạn như thế nào?
Khi thực hiện phép toán giữa char, short, int và unsigned int, bạn sẽ giải thích integer promotions và usual arithmetic conversions ảnh hưởng đến so sánh kết quả ra sao?
Một thuật toán xử lý bit dịch trái một giá trị có dấu lấy từ input, đôi khi tạo kết quả lạ dưới tối ưu hóa; bạn sẽ kiểm tra kiểu toán hạng, số bit dịch và giới hạn biểu diễn thế nào?
Bạn sẽ so sánh memcpy với memmove khi nguồn và đích có khả năng chồng lấn trong cùng bộ đệm, đồng thời thiết kế kiểm thử biên cho thao tác dịch mảng như thế nào?
Một hàm dùng strncpy để sao chép tên người dùng nhưng chuỗi đích đôi khi không có null terminator; bạn sẽ phân tích hợp đồng của hàm và chọn chiến lược sao chép ra sao?
Khi dùng snprintf để ghi thông báo vào buffer cố định, bạn sẽ xử lý giá trị trả về, phát hiện cắt cụt và tính kích thước cần thiết cho lần cấp phát lại như thế nào?
Một chương trình đọc chuỗi số từ file và dùng atoi, khiến ký tự rác cùng tình trạng vượt miền không được phân biệt; bạn sẽ thiết kế parser với strtol và kiểm tra lỗi thế nào?
Bạn sẽ kiểm tra số lượng trường được scanf gán thành công, độ rộng định dạng và ký tự còn trong input như thế nào khi xử lý dữ liệu nhập từ terminal?
Một vòng đọc file dùng điều kiện feof trước khi thực hiện fread và xử lý thêm một bản ghi không hợp lệ cuối file; bạn sẽ giải thích vì sao lỗi xảy ra và thiết kế vòng đọc đúng ra sao?
Khi fgets trả null trong quá trình đọc file cấu hình, bạn sẽ phân biệt kết thúc file với lỗi I/O bằng feof, ferror và trạng thái stream như thế nào?
Một lệnh fopen thất bại trên môi trường production do thiếu quyền hoặc đường dẫn không tồn tại; bạn sẽ lấy và lưu thông tin errno có ý nghĩa để chẩn đoán mà không làm mất lỗi gốc ra sao?
Một tác vụ fwrite trả số phần tử ghi ít hơn yêu cầu nhưng chương trình vẫn báo lưu thành công; bạn sẽ thiết kế vòng xử lý ghi thiếu, lỗi và retry an toàn như thế nào?
Khi cần bảo đảm dữ liệu log đã được đẩy khỏi bộ đệm stdio trước khi thoát, bạn sẽ phân biệt fflush, fclose và khả năng bảo đảm bền vững trên thiết bị lưu trữ ra sao?
Một ứng dụng cần duyệt file nhị phân lớn hơn giới hạn kiểu long trên một số nền tảng; bạn sẽ đánh giá fseek, ftell và API vị trí file phù hợp với hệ thống triển khai như thế nào?
Một chương trình lưu trực tiếp struct vào file rồi đọc sau khi đổi compiler, khiến trường sai do padding và kích thước kiểu thay đổi; bạn sẽ xây định dạng file độc lập biểu diễn bộ nhớ ra sao?
Khi đọc CSV có dấu phẩy nằm trong chuỗi được trích dẫn và các trường có thể xuống dòng, bạn sẽ thiết kế state machine parser và báo lỗi cú pháp theo vị trí như thế nào?
Một chương trình xử lý số thập phân từ dữ liệu trao đổi giữa các quốc gia bị ảnh hưởng bởi locale của tiến trình; bạn sẽ tách định dạng giao thức khỏi định dạng hiển thị như thế nào?
Khi viết công cụ dòng lệnh nhận tên file, kích thước buffer và cờ chế độ xử lý qua argv, bạn sẽ kiểm tra thiếu tham số, giá trị không hợp lệ và thông báo usage ra sao?
Một tiện ích C cần trả mã lỗi cho shell và thông điệp lỗi chi tiết cho người vận hành nhưng đang in tất cả lên stdout; bạn sẽ phân tách stdout, stderr và exit status như thế nào?
Khi một dự án C17 muốn thử biên dịch theo C23 trên nhiều compiler, bạn sẽ lập ma trận compiler/version, cờ chọn chuẩn và tiêu chí chấp nhận như thế nào để tránh nhầm phần mở rộng với tính năng chuẩn?
Bạn sẽ kiểm tra macro phiên bản chuẩn như __STDC_VERSION__ và các phép thử khả năng hỗ trợ tính năng ra sao khi thư viện phải duy trì đồng thời bản build C17 và C23?
Khi chuyển một codebase từ C17 sang C23, bạn sẽ rà soát việc dùng bool, true, false và header stdbool.h như thế nào để xử lý thay đổi từ macro sang từ khóa mà không phá tương thích?
Một API C cũ dùng 0, NULL và con trỏ void trong nhiều chỗ truyền tham số; bạn sẽ đánh giá khả năng dùng nullptr của C23 và rủi ro tương thích với compiler cũ ra sao?
Bạn sẽ so sánh khởi tạo đối tượng và mảng bằng dấu ngoặc rỗng trong C23 với cách khởi tạo tương đương trong C17, đồng thời thiết kế kiểm thử các trường hợp cần giá trị mặc định như thế nào?
Khi đọc một tệp cấu hình chứa mặt nạ bit được viết bằng literal nhị phân và dấu phân tách chữ số, bạn sẽ xác định phần nào được hỗ trợ bởi C23 và cách duy trì bản C17 ra sao?
Bạn sẽ đánh giá việc dùng typeof hoặc typeof_unqual của C23 trong macro generic như thế nào so với _Generic, đặc biệt về khả năng mang sang compiler và chế độ chuẩn khác?
Một thuật toán mã hóa cần số nguyên có độ rộng bit không trùng với các kiểu chuẩn thông thường; bạn sẽ đánh giá _BitInt của C23 về giới hạn hỗ trợ, phép toán và ABI ra sao?
Khi một nhóm muốn thay macro hằng số bằng đối tượng có thể dùng trong constant expression, bạn sẽ phân tích khả năng của constexpr trong C23 cùng cách triển khai tương thích C17 như thế nào?
Bạn sẽ quyết định sử dụng thuộc tính chuẩn C23 như [[nodiscard]] hoặc [[maybe_unused]] ở public header ra sao khi cùng mã nguồn vẫn phải được compiler C17 biên dịch?
Khi codebase dùng _Static_assert trong nhiều header, bạn sẽ lên kế hoạch dùng dạng viết static_assert ở C23 thế nào và tổ chức kiểm tra compile-time trên cả hai chế độ chuẩn ra sao?
Một thư viện có cách khai báo alignment khác nhau giữa nhiều môi trường build; bạn sẽ đánh giá tên gọi alignas, alignof và các dạng tương đương giữa C17 với C23 như thế nào?
Khi dự án cần nhúng dữ liệu nhị phân vào executable, bạn sẽ so sánh chỉ thị #embed trong C23 với công cụ sinh mảng byte ở bước build về portability và kiểm soát kích thước ra sao?
Bạn sẽ kiểm tra compiler hỗ trợ các chỉ thị tiền xử lý được chuẩn hóa thêm ở C23 như #warning và #elifdef thế nào, và xây fallback cho nhánh C17 bằng nguyên tắc nào?
Một ứng dụng dùng thư viện từ bên thứ ba viết theo C17 nhưng phần chính muốn build C23, bạn sẽ kiểm tra source compatibility, binary ABI và các option compiler riêng cho từng thành phần ra sao?
Khi header công khai dùng cú pháp mới của C23 nhưng downstream client vẫn build bằng C17, bạn sẽ tổ chức lớp tương thích hoặc ranh giới API như thế nào để tránh ép mọi client nâng chuẩn?
Một hàm C cũ khai báo danh sách tham số rỗng trong header, và nhóm muốn chuyển sang khai báo prototype rõ ràng; bạn sẽ phân tích ngữ nghĩa trong C17 với C23 và kiểm tra caller như thế nào?
Bạn sẽ rà soát các tên biến hoặc macro trùng với từ khóa mới khi chuyển từ C17 sang C23 ra sao để phát hiện lỗi compile hoặc thay đổi cách phân tích cú pháp trước phát hành?
Khi một công cụ static analysis không nhận biết hết tính năng C23 mà compiler đã hỗ trợ, bạn sẽ lập quy trình kiểm chứng đa công cụ và xử lý false positive như thế nào?
Một thư viện C xử lý số nguyên 64 bit trên cả Windows và Linux nhưng ghi log bằng format không tương thích, bạn sẽ chọn kiểu cố định độ rộng cùng macro format từ inttypes.h ra sao?
Bạn sẽ so sánh tính bảo đảm về số bit và miền giá trị của int, long, size_t với các kiểu int32_t và uint64_t khi thiết kế dữ liệu phải đọc lại trên nền tảng khác như thế nào?
Một phép tính dấu phẩy động cho kết quả khác nhau giữa hai kiến trúc vì thứ tự phép toán và tối ưu hóa compiler; bạn sẽ phân tích độ chính xác, NaN, Inf và tiêu chí so sánh như thế nào?
Bạn sẽ kiểm tra việc truyền literal 0 làm con trỏ null với việc truyền số nguyên 0 trong chữ ký hàm C thế nào, đồng thời giải thích những điểm C23 giúp diễn đạt ý định rõ hơn ra sao?
Một biểu thức vừa thay đổi một biến vừa đọc biến đó ở các toán hạng có thứ tự đánh giá không được bảo đảm; bạn sẽ nhận diện nguy cơ unsequenced side effect và viết test sửa lỗi như thế nào?
Khi hai lời gọi hàm có tác dụng phụ được đặt trong cùng danh sách đối số, bạn sẽ giải thích điều gì về thứ tự đánh giá trong C và cách viết lại để kết quả không phụ thuộc compiler?
Một dịch vụ xử lý gói mạng bị crash do lỗi chỉ xuất hiện khi bật -O2, bạn sẽ kết hợp compiler warnings, sanitizers và công cụ kiểm tra hành vi không xác định để tìm nguyên nhân ra sao?
Khi tạo bộ fuzz test cho parser nhị phân viết bằng C, bạn sẽ thiết kế seed corpus, các bất biến đầu ra và tiêu chí theo dõi crash, treo hoặc đọc vượt vùng nhớ như thế nào?
Bạn sẽ tổ chức unit test cho các hàm C chỉ có đầu vào là mảng và độ dài như thế nào, bao gồm các trường hợp dữ liệu rỗng, độ dài biên và con trỏ không hợp lệ theo hợp đồng?
Một dự án chạy đúng trên bản build 64 bit nhưng lỗi trên máy 32 bit vì ép con trỏ sang int và nhân kích thước buffer; bạn sẽ lập ma trận kiểm thử kiến trúc và rà kiểu dữ liệu ra sao?
Bạn sẽ xác định những gì cần ghi lại để build C có thể tái lập, từ phiên bản compiler, flags, dependency đến script liên kết, nhất là khi so sánh bản C17 với C23 như thế nào?
Một chương trình đọc trạng thái thiết bị qua biến volatile nhưng nhóm cho rằng volatile cũng bảo đảm đồng bộ giữa các thread; bạn sẽ phân biệt visibility thiết bị và memory ordering của _Atomic như thế nào?
Khi hai thread đồng thời tăng cùng một biến đếm dùng chung, bạn sẽ phân tích data race và lựa chọn primitive atomic hoặc khóa phù hợp với yêu cầu nhất quán ra sao?
Bạn sẽ giải thích lựa chọn memory_order_relaxed so với acquire/release trong thao tác atomic C như thế nào khi cần đồng bộ một cờ báo dữ liệu đã sẵn sàng?
Một hàm thư viện dùng assert để kiểm tra dữ liệu nhập từ mạng rồi ứng dụng phát hành bật NDEBUG, khiến kiểm tra biến mất; bạn sẽ phân biệt invariant nội bộ và kiểm tra lỗi runtime ra sao?
Khi chuyển sang compiler C23, một số cảnh báo cũ biến mất nhưng test về I/O và bộ nhớ vẫn chưa đủ, bạn sẽ lập kế hoạch regression test, fuzzing và review hành vi thay đổi như thế nào?
Trong buổi đánh giá chuyển mã C17 sang C23, bạn sẽ phân chia tính năng mới thành nhóm áp dụng ngay, nhóm cần fallback và nhóm phải trì hoãn dựa trên toolchain, portability và kết quả kiểm thử ra sao?
