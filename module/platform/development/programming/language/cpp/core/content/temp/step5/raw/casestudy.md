Một nhóm chuyển chương trình C đang chạy sang C++ và gặp lỗi khi biên dịch các tệp nguồn với trình biên dịch C++ mới, bạn xác định những khác biệt về kiểu, khai báo và tính tương thích cần kiểm tra trước khi sửa mã như thế nào?
Ứng dụng C++ dùng cú pháp ngôn ngữ mới nhưng bản build trên máy CI thất bại còn máy phát triển chạy bình thường, bạn kiểm tra phiên bản compiler, cờ chuẩn ngôn ngữ và thư viện tiêu chuẩn theo trình tự nào?
Một dự án gồm nhiều tệp .cpp biên dịch riêng đều thành công nhưng bước liên kết báo không tìm thấy định nghĩa của một hàm, bạn truy vết phần khai báo, tệp triển khai và cấu hình liên kết như thế nào?
Sau khi đưa định nghĩa một hàm thông thường vào header được include bởi nhiều tệp .cpp, dự án xuất hiện lỗi multiple definition, bạn phân biệt khai báo, định nghĩa và quy tắc một định nghĩa để tổ chức lại mã ra sao?
Hai thư viện định nghĩa lớp có cùng tên trong phạm vi toàn cục khiến mã ứng dụng chọn nhầm kiểu, bạn lựa chọn namespace và quy tắc đặt tên để tránh xung đột như thế nào?
Một header được include trực tiếp và gián tiếp nhiều lần, gây lỗi định nghĩa lại struct trong cùng translation unit, bạn kiểm tra cơ chế bảo vệ include và cách đặt phụ thuộc giữa các header ra sao?
Một nhóm dùng macro để khai báo hằng số kích thước buffer, khiến macro thay thế cả tên biến trong thư viện khác, bạn đánh giá cách thay thế bằng hằng số có kiểu và phạm vi phù hợp như thế nào?
Một bản Release tối ưu hóa cao cho kết quả khác bản Debug dù cùng dữ liệu đầu vào, bạn xác định các trường hợp hành vi không xác định và thiết kế phép tái hiện độc lập như thế nào?
Một phép tính số lượng hàng tồn dùng biến unsigned nhưng so sánh với số âm từ API nhập liệu, khiến điều kiện kiểm tra luôn có kết quả bất ngờ, bạn phân tích phép chuyển kiểu và thiết kế validation ra sao?
Một ứng dụng tính tổng doanh thu bằng int 32-bit và đôi khi cho số âm khi dữ liệu lớn, bạn kiểm tra phạm vi kiểu số, nguy cơ tràn và cách lựa chọn kiểu tích lũy như thế nào?
Một chương trình tính tỷ lệ hoàn thành từ hai biến nguyên nhưng luôn nhận 0 khi tiến độ dưới 100%, bạn xác định cách C++ thực hiện phép chia và vị trí chuyển kiểu phù hợp như thế nào?
Một hệ thống tiền tệ so sánh trực tiếp hai giá trị double và thỉnh thoảng báo khác nhau dù đều hiển thị cùng số tiền, bạn xác định sai số dấu phẩy động và quy tắc biểu diễn phù hợp nghiệp vụ ra sao?
Một bộ đọc file nhị phân cần kích thước số nguyên cố định trên nhiều nền tảng nhưng mã dùng long cho mọi trường, bạn đánh giá độ rộng kiểu theo ABI và hợp đồng định dạng file như thế nào?
Một ứng dụng dùng enum thông thường cho cả trạng thái đơn và mức ưu tiên, khiến có thể truyền nhầm giá trị giữa hai nhóm, bạn cân nhắc enum class và phạm vi chuyển đổi kiểu thế nào?
Chương trình gán giá trị kích thước tệp kiểu size_t cho biến int rồi cấp phát theo kết quả, nhưng file lớn cho kích thước âm, bạn kiểm tra chuyển đổi thu hẹp và giới hạn đầu vào như thế nào?
Một nhà phát triển dùng auto suy luận kiểu cho kết quả một biểu thức cộng số nguyên và số thực, sau đó lưu vào trường nguyên làm mất phần lẻ, bạn xác định kiểu từng biểu thức và quy tắc chuyển đổi như thế nào?
Một biến đếm được khai báo trong khối if nhưng được tham chiếu ở ngoài khối trong phần ghi log, bạn xác định cách tổ chức phạm vi biến để vừa biên dịch được vừa hạn chế thời gian sống ra sao?
Một vòng lặp đọc dữ liệu dùng biến chưa được khởi tạo làm cờ kết thúc, khiến hành vi thay đổi theo máy, bạn kiểm tra luồng gán giá trị trước khi đọc và xây ca kiểm thử nào?
Một hàm xử lý hóa đơn có các trường hợp điều kiện lồng nhau và bỏ qua kiểm tra trạng thái hợp lệ ở một nhánh, bạn cấu trúc lại điều kiện và dùng guard clause để bảo toàn bất biến như thế nào?
Một switch xử lý trạng thái thiết bị vô tình rơi từ nhánh lỗi sang nhánh thành công, bạn kiểm tra fallthrough có chủ đích và cơ chế cảnh báo compiler như thế nào?
Một vòng for dùng điều kiện nhỏ hơn hoặc bằng số phần tử của mảng làm đọc vượt phần tử cuối, bạn xác định miền chỉ số hợp lệ và ca thử giới hạn bằng cách nào?
Một ứng dụng dùng vòng lặp đệ quy để duyệt cấu trúc dữ liệu do người dùng cung cấp nhưng dữ liệu quá sâu làm tràn stack, bạn cân nhắc giới hạn độ sâu và cách duyệt lặp thay thế như thế nào?
Hai hàm cùng tên xử lý thời gian theo số giây và theo mili giây nhưng lời gọi với hằng số nguyên chọn overload không mong muốn, bạn phân tích thứ tự chuyển đổi và thiết kế API tránh nhập nhằng thế nào?
Một hàm khai báo tham số mặc định trong nhiều header với giá trị khác nhau, khiến các tệp gọi cùng hàm mang kết quả không nhất quán, bạn tổ chức khai báo công khai và cấu hình mặc định ra sao?
Một thao tác tính điểm nhận vector lớn theo giá trị dù không sửa dữ liệu, làm ứng dụng sao chép nhiều lần, bạn quyết định truyền const reference hay giá trị theo ràng buộc nào?
Một hàm lấy danh sách tạm thời rồi trả tham chiếu đến một phần tử cục bộ, khiến bên gọi đọc dữ liệu không còn tồn tại, bạn xác định thời gian sống của đối tượng được tham chiếu và thiết kế kiểu trả về thế nào?
Một API cho phép bên gọi truyền con trỏ null để yêu cầu dùng cấu hình mặc định, nhưng triển khai giải tham chiếu trước khi kiểm tra, bạn thiết kế hợp đồng tham số và quy tắc kiểm tra null ra sao?
Một hàm nhận tham chiếu để cập nhật trạng thái đối tượng nhưng bên gọi lại muốn biết liệu hàm có quyền lưu giữ địa chỉ sau khi trả về, bạn phân biệt tham chiếu mượn với chuyển giao quyền sở hữu như thế nào?
Một nhóm dùng con trỏ chưa khởi tạo làm đối số cho hàm ghi kết quả, gây lỗi ngẫu nhiên, bạn thiết kế quy ước khởi tạo và kiểm tra điều kiện vùng nhớ hợp lệ trước khi ghi ra sao?
Một thư viện nhận con trỏ đầu mảng nhưng không nhận chiều dài, sau đó suy số phần tử bằng sizeof trên tham số, bạn xác định cơ chế suy biến mảng thành con trỏ và sửa hợp đồng hàm như thế nào?
Một ứng dụng cấp phát mảng bằng new[] nhưng giải phóng bằng delete, lỗi chỉ lộ trên một số máy, bạn xác định cặp thao tác cấp phát và giải phóng tương ứng như thế nào?
Một chương trình cấp phát động trong vòng lặp và gặp exception giữa chừng, khiến vùng nhớ vừa cấp không được thu hồi, bạn chọn mô hình quản lý tài nguyên theo vòng đời để tránh rò rỉ ra sao?
Hai object giữ cùng một con trỏ do sao chép mặc định một class rồi cả hai destructor cùng delete, bạn xác định quy tắc sở hữu và các thao tác copy/move cần định nghĩa hoặc cấm như thế nào?
Một vector lưu con trỏ tới các phần tử của chính nó, sau thao tác push_back tăng dung lượng các con trỏ cũ có thể không còn hợp lệ, bạn thiết kế cách tham chiếu phần tử ổn định như thế nào?
Một hàm lấy const char* từ c_str của std::string rồi giữ lại sau khi chuỗi bị sửa hoặc hủy, khiến dữ liệu đọc bị lỗi, bạn kiểm tra phạm vi hiệu lực của con trỏ và phương án lưu giữ an toàn ra sao?
Một ứng dụng duyệt phần tử trong vector đồng thời xóa phần tử hiện tại và tiếp tục tăng iterator cũ, gây bỏ sót hoặc crash, bạn xác định quy tắc iterator invalidation và vòng lặp xóa phù hợp như thế nào?
Một hàm sao chép tên người dùng từ chuỗi vào mảng char kích thước cố định và đôi khi thiếu byte kết thúc, bạn thiết kế kiểm tra sức chứa và quy tắc mã hóa chuỗi C an toàn ra sao?
Một dự án thao tác std::string có dấu tiếng Việt nhưng tính chiều dài bằng số byte rồi dùng để cắt theo ký tự hiển thị, khiến văn bản bị tách sai, bạn phân biệt mã hóa UTF-8, byte và ký tự theo cách nào?
Một hàm nhận con trỏ đến vùng nhớ do đối tượng khác sở hữu nhưng tự gọi delete khi xử lý xong, gây hỏng heap, bạn thiết kế API phân biệt sở hữu và chỉ mượn vùng nhớ như thế nào?
Một đối tượng mở file trong constructor nhưng nhánh lỗi sau đó ném exception trước khi hoàn tất khởi tạo, bạn tổ chức thành viên quản lý tài nguyên để được dọn tự động như thế nào?
Một bộ xử lý dữ liệu trả về con trỏ tới đối tượng có thời gian sống tự động bên trong hàm, thỉnh thoảng chương trình vẫn chạy ở Debug, bạn xác định lỗi dangling pointer và cách trả kết quả an toàn ra sao?
Một lớp cần giữ tham chiếu tới cấu hình bên ngoài nhưng bên gọi thường truyền đối tượng tạm, khiến tham chiếu trở nên treo, bạn thiết kế yêu cầu thời gian sống hoặc sở hữu bản sao như thế nào?
Một đoạn mã chuyển địa chỉ đối tượng qua reinterpret_cast để đọc kiểu struct khác, cho kết quả sai trên bộ biên dịch mới, bạn kiểm tra yêu cầu bố trí, căn chỉnh và quy tắc aliasing ra sao?
Một ứng dụng quản lý thiết bị dùng struct công khai và cho phép sửa trực tiếp mọi trường, khiến trạng thái bật nguồn nhưng không có địa chỉ giao tiếp, bạn dùng class và tính đóng gói để bảo vệ bất biến như thế nào?
Một lớp tài khoản ngân hàng có setter số dư cho phép nhập số âm dù nghiệp vụ cấm, bạn thiết kế phương thức thao tác và kiểm tra điều kiện lớp thay vì chỉ che trường private ra sao?
Một class có trường const và trường tham chiếu nhưng constructor cố gán chúng trong phần thân hàm, gây lỗi biên dịch, bạn tổ chức member initializer list và khởi tạo đúng thời điểm như thế nào?
Các trường thành viên của một lớp được khai báo theo thứ tự khác với danh sách khởi tạo, dẫn tới sử dụng giá trị chưa khởi tạo khi một trường phụ thuộc trường khác, bạn kiểm tra quy tắc thứ tự khởi tạo ra sao?
Một lớp dùng constructor mặc định để tạo trạng thái đối tượng chưa hợp lệ và chờ gọi init sau đó, nhưng nhiều nơi quên gọi init, bạn thiết kế constructor bảo đảm bất biến hoặc factory có kiểm tra lỗi như thế nào?
Một lớp quản lý kết nối có nhiều constructor nhận tham số tương tự nhau, khiến nhầm cổng với timeout, bạn đánh giá explicit constructor và kiểu tham số thể hiện ý nghĩa nghiệp vụ như thế nào?
Một lớp tạo đối tượng tạm qua constructor một tham số và trình biên dịch cho phép chuyển đổi ngầm ngoài dự kiến trong lời gọi hàm, bạn cân nhắc explicit để quản lý chuyển đổi như thế nào?
Một lớp sở hữu mảng động và constructor sao chép mặc định chỉ sao chép địa chỉ, khiến thay đổi ở một bản làm thay đổi bản kia, bạn thiết kế thao tác deep copy và quản lý lỗi cấp phát ra sao?
Một class quản lý buffer cấp phát động hỗ trợ operator= nhưng gán một object cho chính nó khiến dữ liệu bị giải phóng trước khi sao chép, bạn kiểm tra self-assignment và tính an toàn ngoại lệ như thế nào?
Một lớp lưu một tài nguyên độc quyền nhưng vẫn cho phép sao chép mặc định, khiến hai đối tượng cùng sở hữu một tài nguyên, bạn quyết định xóa copy constructor và copy assignment trong hợp đồng lớp ra sao?
Một chương trình cần chuyển quyền sở hữu một vùng nhớ lớn từ object tạm sang object nhận, nhưng hiện sao chép toàn bộ mảng, bạn đánh giá move constructor và trạng thái hợp lệ của đối tượng nguồn sau khi chuyển ra sao?
Một lớp có destructor tự định nghĩa để giải phóng dữ liệu nhưng không khai báo các hàm copy/move, gây kết quả khác dự kiến khi đưa vào vector, bạn đánh giá quy tắc thiết kế các thao tác đặc biệt và lựa chọn sử dụng RAII như thế nào?
Một đối tượng chứa std::vector và std::string nhưng nhóm phát triển tự viết destructor cùng copy constructor để giải phóng các trường bằng tay, bạn xác định trách nhiệm thực tế của thành viên RAII và đơn giản hóa lớp ra sao?
Một class sử dụng unique_ptr để quản lý một kết nối, nhưng chức năng sao chép lớp không còn biên dịch, bạn xác định có cần deep clone, chuyển giao bằng move hay chia sẻ tài nguyên có kiểm soát như thế nào?
Một ứng dụng giữ shared_ptr giữa hai object cha và con theo hai chiều khiến destructor của cả hai không được gọi, bạn chẩn đoán chu trình sở hữu và chọn cạnh tham chiếu yếu theo cách nào?
Một class có phương thức getter đánh dấu const nhưng bên trong lại sửa trạng thái nghiệp vụ chính, bạn phân biệt tính bất biến quan sát được và trường cache nội bộ khi thiết kế const correctness như thế nào?
Một phương thức không sửa object nhưng bị khai báo thiếu const, khiến không gọi được từ hàm nhận const reference, bạn xác định những giao diện đọc nào phải được đánh dấu const và lợi ích ra sao?
Một lớp có static member đếm số đối tượng đang sống, nhưng kết quả bị sai khi copy và move object, bạn xác định những sự kiện vòng đời cần ghi nhận cùng phép thử nào?
Một class có constructor khởi tạo thành công hai thành viên tài nguyên rồi thành viên thứ ba ném exception, bạn xác định thành viên nào sẽ được hủy tự động và tài nguyên nào cần được bọc RAII như thế nào?
Một bộ xử lý tệp mở nhiều tài nguyên và ghi dữ liệu rồi có nhiều nhánh return sớm, khiến một nhánh quên đóng tệp, bạn thiết kế scope guard hoặc đối tượng quản lý tài nguyên để bao phủ mọi đường đi như thế nào?
Một ứng dụng dùng hàm kế thừa để mở rộng loại hình thanh toán nhưng lớp con được truyền vào hàm nhận đối tượng base theo giá trị, khiến dữ liệu và hành vi lớp con bị mất, bạn phân tích object slicing ra sao?
Một lớp cơ sở được sử dụng qua con trỏ base để quản lý đối tượng derived, nhưng delete con trỏ base làm tài nguyên riêng của derived không được thu hồi, bạn xác định vai trò của virtual destructor như thế nào?
Một class Derived có phương thức cùng tên nhưng sai const so với base nên không override như mong đợi, bạn sử dụng override và kiểm tra chữ ký hàm để phát hiện lỗi ra sao?
Một phương thức base là virtual, lớp con định nghĩa lại nhưng con trỏ base vẫn gọi phiên bản base vì lớp con vô tình khác danh sách tham số, bạn phân biệt override và overload trong chẩn đoán như thế nào?
Một nhóm tạo lớp base có nhiều phương thức chung nhưng lớp derived giấu toàn bộ overload của base khi thêm một hàm trùng tên, bạn xác định name hiding và phương án khai báo giao diện ra sao?
Một dự án mô hình hóa mọi thiết bị bằng lớp cơ sở có phương thức đo dữ liệu không có triển khai hợp lý, bạn sử dụng pure virtual và hợp đồng lớp trừu tượng như thế nào?
Một lớp derived phải cung cấp cách tính phí riêng, nhưng nhóm phát triển quên triển khai một pure virtual function và không thể tạo object, bạn xác định nơi đặt hợp đồng và trách nhiệm triển khai như thế nào?
Một cơ chế callback gọi phương thức virtual từ constructor của base với kỳ vọng chạy logic ở derived, nhưng kết quả luôn theo base, bạn giải thích giai đoạn xây dựng đối tượng và thời điểm phù hợp để gọi hành vi đa hình ra sao?
Một ứng dụng dùng dynamic_cast để xác định subtype trước khi xử lý mọi loại thiết bị, tạo một dãy if dài tăng theo mỗi lớp mới, bạn đánh giá cách thiết kế virtual interface để giảm phụ thuộc vào kiểu cụ thể như thế nào?
Một dự án coi Printer là một loại NetworkConnection nên kế thừa kết nối chỉ để dùng lại hai hàm trợ giúp, bạn phân biệt quan hệ is-a với composition trong thiết kế mô hình lớp ra sao?
Một hệ thống giao diện lớp cơ sở cung cấp thao tác mà chỉ một số lớp con thực hiện được, dẫn đến nhiều override ném lỗi Không hỗ trợ, bạn đánh giá chia nhỏ interface và nguyên tắc thay thế được như thế nào?
Hai lớp trung gian cùng kế thừa một lớp thông tin thiết bị làm lớp cuối chứa hai bản sao của base, bạn đánh giá cấu trúc kim cương và khi nào cần virtual inheritance ra sao?
Một lớp dùng private inheritance để tái sử dụng code của thư viện nhưng người gọi hiểu nhầm rằng nó có thể thay thế lớp base, bạn phân biệt nghĩa của kế thừa không public và phương án composition như thế nào?
Một API nhận Base& để gọi phương thức virtual, nhưng bên gọi tạo một Derived tạm và giữ tham chiếu sau khi biểu thức kết thúc, bạn kiểm tra thời gian sống và quyền lưu tham chiếu ra sao?
Một hệ thống lưu đối tượng đa hình bằng vector<Base> và phát hiện hành vi riêng của lớp con biến mất khi thêm vào danh sách, bạn xác định cấu trúc lưu giữ bảo toàn dynamic type mà vẫn quản lý sở hữu ra sao?
Một ứng dụng có nhiều lớp kế thừa cùng định nghĩa phương thức serialize nhưng không thống nhất quy ước lỗi và định dạng trả về, bạn xác định hợp đồng virtual interface để các triển khai có thể thay thế được ra sao?
Một callback được lưu bằng std::function và lambda bắt tham chiếu tới biến cục bộ, sau khi hàm tạo callback trả về thì callback vẫn chạy, bạn xác định nguy cơ dangling capture và cách lưu dữ liệu như thế nào?
Một lambda được tạo để xử lý sự kiện sau một giây nhưng bắt this của object có thể bị hủy trước đó, bạn thiết kế kiểm tra vòng đời hoặc cơ chế giữ sở hữu phù hợp như thế nào?
Một lớp overload operator+ để sửa trực tiếp toán hạng trái thay vì tạo kết quả mới, khiến mã sử dụng biểu thức cho kết quả ngoài dự kiến, bạn thiết kế ngữ nghĩa toán tử nhất quán với kỳ vọng người dùng ra sao?
Một lớp thời gian cho phép so sánh và sắp xếp nhưng operator< không bảo đảm quan hệ thứ tự nghiêm ngặt trong một số trạng thái, bạn kiểm tra bất biến so sánh và hệ quả lên container có thứ tự như thế nào?
Một ứng dụng cần phân loại lỗi mở file, lỗi định dạng và lỗi mạng trong cùng quy trình C++, nhưng mọi exception bị bắt rồi thay thành thông báo chung, bạn thiết kế ranh giới ném và bắt lỗi để giữ bối cảnh như thế nào?
Một hàm ném exception giữa lúc đang cập nhật hai trường dữ liệu của object, khiến object còn ở trạng thái không nhất quán khi bên gọi bắt lỗi, bạn thiết kế strong exception safety cho thao tác cập nhật như thế nào?
Một bộ xử lý dữ liệu bắt exception bằng giá trị lớp base, khiến thông tin lỗi riêng ở các lớp con bị mất, bạn thay đổi cách bắt và xác định cơ chế đa hình phù hợp như thế nào?
Một hàm wrapper bắt exception rồi ném lại bằng cách tạo đối tượng exception base mới, làm mất kiểu gốc và vị trí lỗi, bạn xác định cách rethrow giữ nguyên exception đang xử lý như thế nào?
Một hàm được khai báo noexcept nhưng vẫn có đường đi ném exception từ thao tác cấp phát, khiến ứng dụng bị kết thúc đột ngột, bạn xác định vị trí áp dụng noexcept và xử lý lỗi phù hợp như thế nào?
Một destructor ném exception khi đang đóng tài nguyên, trong lúc stack đang được unwinding vì lỗi khác, khiến chương trình chấm dứt, bạn thiết kế destructor không phát sinh ngoại lệ ra sao?
Một constructor ném exception sau khi cấp tài nguyên thủ công nhưng chưa gán vào thành viên quản lý, khiến tài nguyên rò rỉ, bạn thiết kế khởi tạo theo RAII để xử lý nhánh thất bại như thế nào?
Một tác vụ đọc ba file liên tiếp và gặp lỗi ở file thứ hai nhưng chương trình vẫn phải giải phóng file thứ nhất và không mở file thứ ba, bạn tổ chức phạm vi tài nguyên và xử lý exception theo từng giai đoạn ra sao?
Một hàm thư viện C++ được gọi qua API C và exception thoát qua ranh giới extern C không được phía C dự kiến xử lý, bạn xác định cách chuyển ngoại lệ thành kết quả lỗi trong wrapper như thế nào?
Một ứng dụng ném exception chứa thông tin đường dẫn riêng tư rồi in nguyên message cho người dùng cuối, bạn thiết kế phân tầng thông tin chẩn đoán và thông báo lỗi công khai như thế nào?
Một parser C++ dùng std::stoi với dữ liệu nhập không tin cậy và gặp chuỗi không hợp lệ hoặc số vượt phạm vi, bạn xác định cách phân loại lỗi và bảo đảm không dùng kết quả chưa có như thế nào?
Một hệ thống tính toán bắt mọi lỗi trong hàm sâu rồi tiếp tục trả số 0, khiến bên gọi nhầm lỗi thành dữ liệu hợp lệ, bạn thiết kế hợp đồng kết quả và vị trí bắt lỗi theo trách nhiệm như thế nào?
Một lớp tải plugin có nhiều thao tác khởi tạo tuần tự, nếu bước cuối lỗi thì dữ liệu cấu hình đã cập nhật một phần trên object, bạn chọn cơ chế dựng trạng thái tạm rồi commit thay đổi ra sao?
Một công cụ dòng lệnh đọc tham số từ argv nhưng truy cập argv[2] khi người dùng chỉ đưa một tham số, bạn thiết kế kiểm tra argc, thông báo cách dùng và thử nghiệm đầu vào biên như thế nào?
Một chương trình nhập số bằng cin rồi đọc tên bằng getline nhưng getline nhận chuỗi rỗng do ký tự xuống dòng còn trong bộ đệm, bạn kiểm tra trạng thái stream và cách xử lý chuyển giữa các kiểu đọc ra sao?
Một chương trình đọc file cấu hình qua ifstream nhưng không phân biệt file không tồn tại, lỗi quyền truy cập và lỗi phân tích nội dung, bạn thiết kế phản hồi lỗi và kiểm tra trạng thái stream như thế nào?
Một dự án lưu các hàm triển khai của thư viện trong header và include vào nhiều translation unit, khiến biên dịch tăng chậm và phát sinh lỗi liên kết, bạn quyết định phần nào cần ở header và phần nào nên ở tệp cpp như thế nào?
Một template function được khai báo trong header nhưng định nghĩa chỉ có trong một tệp cpp, khiến các lời gọi với kiểu mới lỗi liên kết, bạn tổ chức vị trí định nghĩa hoặc explicit instantiation ra sao?
Một dự án dùng cùng tên hàm helper ở nhiều tệp cpp và vô tình tạo xung đột biểu tượng lúc link, bạn xác định internal linkage, namespace ẩn danh và phạm vi giao diện công khai như thế nào?
Một ứng dụng sử dụng một biến toàn cục có constructor đọc biến toàn cục ở tệp khác, nhưng thứ tự khởi tạo thay đổi giữa các bản build, bạn giảm phụ thuộc thứ tự khởi tạo tĩnh bằng cách nào?
Một nhóm thay đổi layout của class công khai trong thư viện C++ nhưng chỉ rebuild một DLL mà không rebuild ứng dụng sử dụng, khiến dữ liệu trao đổi bị lỗi, bạn đánh giá ABI và yêu cầu tương thích bản build như thế nào?
Một lớp thư viện cho phép đối tượng giữ con trỏ tới buffer của người gọi, nhưng tài liệu không nói ai chịu trách nhiệm giải phóng, bạn thiết kế hợp đồng ownership, thời gian sống và test khi đối tượng bị hủy ra sao?
Một chương trình phải bàn giao object giữa hai API có cơ chế cấp phát tài nguyên khác nhau, khiến giải phóng sai module gây lỗi heap, bạn thiết kế cặp hàm tạo-hủy và ranh giới allocator như thế nào?
Một bài unit test lớp đa hình chỉ gọi trực tiếp phương thức trên Derived, nên không phát hiện sai virtual dispatch qua Base&, bạn xây phép kiểm thử tương tác qua kiểu cơ sở và hủy qua con trỏ ra sao?
Một lỗi chỉ xuất hiện khi đọc quá biên vùng đệm đã giải phóng hoặc sau phép move, còn unit test chức năng bình thường vẫn xanh, bạn bổ sung sanitizer và tình huống vòng đời nào để khoanh vùng nguyên nhân?
Một nhóm muốn nâng cấp dự án C++ cũ từ cấp phát thủ công sang lớp quản lý tài nguyên nhưng chưa biết thứ tự sửa, bạn lập kế hoạch refactor theo rủi ro sở hữu, giao diện công khai và kiểm thử hồi quy như thế nào?
