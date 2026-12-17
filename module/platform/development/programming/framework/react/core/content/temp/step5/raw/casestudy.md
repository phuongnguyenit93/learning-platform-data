Một trang thương mại điện tử có ba thẻ sản phẩm gần giống nhau nhưng nhóm viết ba khối JSX riêng biệt; khi thêm nhãn giảm giá, chỉ hai thẻ được cập nhật, nhóm cần phân tích cách chia component, truyền props và quản lý khác biệt giữa các thẻ.
Một nhóm chuyển biểu mẫu HTML cũ sang JSX và thấy thuộc tính class, for cùng một số thuộc tính SVG không hoạt động như mong đợi, nhóm cần xác định quy ước JSX và các điểm khác biệt với HTML thuần trước khi chuyển toàn bộ giao diện.
Một component ProfileCard nhận dữ liệu từ API nhưng đôi khi tên người dùng là null và ảnh đại diện trống; màn hình hiện chuỗi lạ hoặc ảnh bị vỡ, nhóm cần xác định cách biểu diễn dữ liệu thiếu và xử lý nhánh render.
Một trang dashboard dựng một component lớn chứa bộ lọc, biểu đồ, thông báo và hộp thoại; mỗi thay đổi nhỏ làm lỗi khó truy vết, nhóm cần xác định ranh giới component theo trách nhiệm và dữ liệu phải chia sẻ.
Một thư viện UI xây Button nhận nhãn, icon, trạng thái loading và callback; hai màn dùng chung Button nhưng có hành vi khác nhau, nhóm cần thiết kế hợp đồng props mà không giấu logic nghiệp vụ vào component trình bày.
Một component sản phẩm nhận object qua props rồi sửa trực tiếp thuộc tính để đánh dấu yêu thích; sau thao tác, danh sách khác hiển thị dữ liệu bất thường, nhóm cần truy nguyên tác động của mutation trên dữ liệu được chia sẻ.
Một component Alert cần hiển thị nội dung gồm liên kết, tiêu đề và văn bản định dạng nhưng API component chỉ nhận chuỗi message; nhóm cần xem xét cách thiết kế composition và children để tránh phải ghép HTML động.
Một trang hướng dẫn đưa nội dung HTML từ dịch vụ ngoài vào giao diện rồi phát hiện đoạn script lạ xuất hiện trong nguồn dữ liệu, nhóm cần đánh giá ranh giới tin cậy khi render chuỗi so với các phần tử JSX.
Một danh sách người dùng render bằng map nhưng thiếu key, console cảnh báo và trạng thái ô nhập ở từng hàng bị hoán đổi khi sắp xếp, nhóm cần điều tra cách React đối chiếu danh tính phần tử qua các lần render.
Một danh sách việc làm dùng index làm key, sau khi xóa mục đầu thì checkbox mục tiếp theo mang trạng thái của hàng cũ, nhóm cần tái hiện bằng việc thêm, xóa, sắp xếp và lựa chọn ID ổn định.
Một bảng giá tạo key ngẫu nhiên mỗi lần render, khiến ô nhập mất focus và animation mở rộng chạy lại khi cha thay state, nhóm cần xác định vì sao component bị tạo mới thay vì giữ trạng thái cũ.
Một màn có hai nhánh hiển thị cùng component Form nhưng đại diện hai khách hàng khác nhau; khi đổi khách hàng, trường nhập vẫn giữ thông tin người trước, nhóm cần phân tích vị trí component trong cây và quy tắc reset state.
Một trang quản lý có tab Hồ sơ và Bảo mật, mỗi tab được conditionally render; khi quay lại tab Hồ sơ, bản nháp chưa lưu biến mất, nhóm cần xác định trạng thái nào phải được giữ qua unmount và trạng thái nào cần đặt lại.
Một form chỉnh sửa nhận customer mới qua props nhưng vẫn giữ giá trị state đã khởi tạo từ customer đầu; tên hiển thị và dữ liệu lưu bị lệch nhau, nhóm cần xác định đâu là bản nháp và đâu là dữ liệu nguồn.
Một bảng dữ liệu dùng cùng object cấu hình cho tất cả row, callback sửa màu một row làm màu các row khác đổi theo, nhóm cần kiểm tra tính độc lập của dữ liệu và việc tạo props cho từng phần tử.
Một component có nhiều nhánh JSX dùng toán tử điều kiện với giá trị số, đôi lúc in chữ số 0 lên màn hình khi danh sách rỗng, nhóm cần đánh giá biểu thức render và ý nghĩa của các giá trị falsy.
Một layout được xây bằng CSS grid, nhóm thêm div wrapper chỉ để chứa hai phần tử trả về từ component khiến các ô lưới lệch hàng, nhóm cần xem xét cấu trúc DOM và phương án nhóm phần tử trong React.
Một danh sách đánh giá người dùng cần đưa biểu tượng tương tác vào từng bình luận, nhưng sau khi tách thành component chung, callback vẫn luôn nhận ID của bình luận đầu, nhóm cần kiểm tra closure và cách truyền props trong map.
Một component hiển thị ảnh sản phẩm bị thay đổi props khi người dùng chọn biến thể, nhưng ảnh cũ vẫn hiển thị do dữ liệu phụ được chép vào state và không cập nhật, nhóm cần xác định nguồn dữ liệu cần phản ánh trực tiếp.
Hai danh sách cùng dùng component Item, nhưng khi một mục được chuyển từ cột trái sang cột phải thì ô nhập của mục bị reset, nhóm cần phân tích danh tính component theo vị trí trong cây React.
Một trang hồ sơ đặt state màu nền và tên người dùng ở các component anh em, nên khi lưu một thay đổi thì component còn lại vẫn hiển thị giá trị cũ, nhóm cần xác định nơi nâng state và hợp đồng callback.
Một component bộ đếm gọi setCount ba lần trong một handler và kỳ vọng tăng ba đơn vị nhưng chỉ tăng một, nhóm cần phân tích snapshot của state trong lần render và cách React xử lý hàng đợi cập nhật.
Một nút thêm số lượng sản phẩm dùng count từ closure hiện tại, khi người dùng bấm nhanh hoặc có nhiều callback cập nhật liên tiếp tổng bị mất một phần, nhóm cần kiểm tra các cập nhật phụ thuộc giá trị trước.
Một form hồ sơ giữ object user trong state rồi sửa trực tiếp user.name trước khi gọi setter bằng cùng tham chiếu, UI không cập nhật ổn định, nhóm cần điều tra quy tắc bất biến dữ liệu và nhận diện thay đổi.
Một danh sách được lưu trong state và handler dùng sort trực tiếp trên array cũ, những lần render khác nhau cho thứ tự không dự đoán được, nhóm cần phân tích ảnh hưởng của mutation đến dữ liệu và component con.
Một màn điểm danh giữ cả danh sách học viên đã chọn và số lượng được chọn trong hai state riêng; sau thao tác chọn tất cả các giá trị lệch nhau, nhóm cần đánh giá dữ liệu nguồn và giá trị dẫn xuất.
Một danh sách sản phẩm giữ danh sách gốc, kết quả lọc và số lượng kết quả trong ba state được cập nhật ở nhiều handler, UI đôi lúc không nhất quán, nhóm cần xác định mô hình state tránh đồng bộ thủ công thừa.
Một form nhận shippingFee qua props và chép vào state khi mount, sau khi người dùng đổi địa chỉ phí trên form vẫn cũ, nhóm cần xác định khi nào state cục bộ cần tách khỏi dữ liệu phản ánh props.
Một component dùng biến local để đếm lượt click, log hiển thị số tăng nhưng giao diện luôn về giá trị ban đầu sau render, nhóm cần phân biệt vòng đời biến trong thân hàm với state được React lưu.
Một ứng dụng đổi cách xem bảng và lưới bằng state, component danh sách bị tháo rồi tạo lại nên lựa chọn dòng không giữ được, nhóm cần xác định phạm vi state mong muốn qua các chế độ xem.
Một dialog chỉnh sửa được đóng bằng Cancel và mở lại cùng bản ghi nhưng vẫn giữ dữ liệu người dùng đã nhập; nhóm cần định nghĩa khi nào bản nháp được duy trì và khi nào phải xóa theo danh tính phiên chỉnh sửa.
Một form có hàng chục trường và nhiều chuyển trạng thái liên quan nhau, nhóm sử dụng nhiều setter độc lập làm các bước cập nhật mâu thuẫn, nhóm cần đánh giá khả năng tổ chức state theo hành động có kiểm soát.
Một reducer xử lý sửa và xóa phần tử nhưng nhánh sửa trực tiếp object hiện tại rồi trả lại cùng state, khiến React không phản ánh thay đổi như mong đợi, nhóm cần kiểm tra tính thuần và bất biến của reducer.
Một màn chọn sản phẩm muốn hỗ trợ Undo nhiều lần, nhưng mỗi phiên bản history cùng tham chiếu tới array bị sửa trực tiếp, nhóm cần xác định cách biểu diễn snapshot độc lập để hoàn tác chính xác.
Một biểu mẫu có các cờ loading, loaded, error và success được đặt riêng, đôi khi cả loading lẫn success đều true sau lỗi mạng, nhóm cần phân tích các trạng thái hợp lệ và quy tắc chuyển trạng thái.
Một component khởi tạo state từ initialValue nhưng khi cha đổi initialValue con không cập nhật, nhóm cần xác định ý nghĩa của dữ liệu khởi tạo và sự khác nhau giữa giữ state và tái tạo component.
Một nhóm gọi useState trong nhánh if vì tính năng chỉ bật với tài khoản quản trị, sau khi quyền người dùng đổi component báo lỗi thứ tự hook, nhóm cần xác định cách cấu trúc component để quy tắc gọi hook không bị phá vỡ.
Một form xây các trường từ danh sách động và gọi hook ngay trong vòng lặp map, sau khi thêm trường mới ứng dụng render lỗi, nhóm cần phân tích ranh giới component và cách bảo toàn thứ tự gọi hook.
Một button dùng onClick={handleSave()} nên lệnh lưu chạy ngay khi giao diện xuất hiện thay vì chờ bấm, nhóm cần kiểm tra sự khác nhau giữa truyền hàm xử lý và gọi hàm khi tạo JSX.
Một danh sách nút Delete được tạo trong map nhưng callback của mọi nút dùng cùng biến id bị ghi đè bên ngoài, người dùng xóa sai mục, nhóm cần phân tích cách closure gắn dữ liệu với từng hàng.
Một nút Save nằm trong form và được gắn onClick, khi người dùng bấm trình duyệt tải lại trang sau khi request gửi đi, nhóm cần phân biệt click với submit mặc định và các hiệu ứng của sự kiện.
Một form đăng ký chỉ xử lý onClick của nút Save nên nhấn Enter trong input bỏ qua validation, nhóm cần xác định cách đưa cả hai hành động qua cùng quy trình submit và quản lý loading.
Một danh sách có thẻ cha onClick mở chi tiết và nút Delete bên trong; bấm Delete đồng thời mở màn chi tiết, nhóm cần điều tra sự kiện bubbling và thiết kế tương tác lồng nhau.
Một nút trong modal dùng preventDefault để ngăn chuyển trang nhưng handler ở component cha vẫn chạy, nhóm cần xác định sự khác biệt giữa ngăn hành vi mặc định và ngăn lan truyền sự kiện.
Một component nhận prop callback từ parent nhưng dùng kết quả thực thi callback thay vì truyền hàm, khiến lệnh xóa gửi ngay lúc render, nhóm cần kiểm tra hợp đồng props và hành vi trong giai đoạn render.
Một trang thanh toán có nút xác nhận được bấm liên tục khi mạng chậm, API nhận hai yêu cầu tạo đơn, nhóm cần xác định trách nhiệm khóa thao tác ở UI và xử lý trùng lặp ở hệ thống ngoài.
Một ô tìm kiếm có onChange nhưng chỉ cập nhật value sau khi API phản hồi, khiến ký tự người dùng gõ biến mất rồi xuất hiện muộn, nhóm cần phân biệt trạng thái ô nhập với kết quả tìm kiếm từ xa.
Một textarea dùng value cố định từ props nhưng onChange chỉ ghi log, người dùng không thể thay đổi nội dung, nhóm cần phân tích hợp đồng controlled input và đường cập nhật state.
Một ô nhập ban đầu không có value nhưng sau khi API trả dữ liệu nhận value từ state, xuất hiện cảnh báo chuyển uncontrolled sang controlled, nhóm cần kiểm tra cách biểu diễn giá trị ban đầu của form.
Một biểu mẫu có nhiều checkbox và một nút chọn tất cả, mã dùng DOM query để sửa trạng thái checkbox nhưng số lượng được chọn trong React vẫn cũ, nhóm cần xác định nguồn dữ liệu và đường cập nhật.
Một input số lượng dùng state kiểu number nhưng người dùng xóa hết ký tự trước khi nhập số mới, giao diện tự điền số 0 trở lại, nhóm cần phân tích sự khác biệt giữa trạng thái chuỗi nhập và giá trị đã xác minh.
Một ô nhập địa chỉ được điền từ props qua dữ liệu server, sau khi người dùng sửa thủ công phản hồi API đến muộn và ghi đè bản nháp, nhóm cần thiết kế quy tắc sở hữu và ưu tiên nguồn dữ liệu.
Một form khảo sát gồm nhiều bước, mỗi bước render một component riêng và khi quay lại câu trước câu trả lời biến mất, nhóm cần xác định vị trí giữ state trong cây component.
Một trường nhập mật khẩu có nút hiện/ẩn, mã lưu hai bản sao của mật khẩu trong state và chỉ cập nhật một bản khi gõ, nhóm cần phân tích nguồn dữ liệu nào thực sự cần giữ và giá trị nào thuộc phần trình bày.
Một bộ lọc nhiều tiêu chí gọi setter rồi lập tức đọc state để tạo request, request không mang giá trị tiêu chí vừa thay, nhóm cần phân tích snapshot state trong handler và hợp đồng của thao tác lọc.
Một form cần dùng id ổn định để gắn label với input, nhưng mã sinh id bằng số ngẫu nhiên trong mỗi lần render và làm thuộc tính liên kết thay đổi, nhóm cần xác định cách quản lý định danh DOM.
Một màn danh sách giữ currentPage ở component con, khi cha thay bộ lọc còn ba trang nhưng UI vẫn đứng ở trang số mười, nhóm cần đánh giá phụ thuộc giữa bộ lọc và trang hiện tại.
Một ứng dụng truyền theme và locale qua sáu tầng component chỉ để tới một nút cuối, làm các component trung gian nhận props không dùng tới, nhóm cần đánh giá cân bằng giữa truyền props rõ ràng và chia sẻ dữ liệu bằng Context.
Một app dùng ThemeContext nhưng một component con lấy biến theme từ module scope thay vì giá trị context, sau khi đổi theme chỉ một phần UI cập nhật, nhóm cần xác định đường truyền dữ liệu và phạm vi Provider.
Một Context.Provider nhận value object được tạo mới mỗi khi parent render, khiến nhiều component tiêu thụ render lại khi state không liên quan đổi, nhóm cần xác định cách đo chi phí và đánh giá tham chiếu của value.
Một giao diện quản lý nhiều tenant có Provider lồng nhau, nhưng vùng quản trị tenant B hiển thị dữ liệu của tenant A, nhóm cần điều tra vị trí Provider và quy tắc component lấy giá trị gần nhất.
Một nhóm đặt mọi trạng thái dashboard trong một Context, mỗi ký tự gõ ở ô tìm kiếm khiến toàn bộ biểu đồ render lại, nhóm cần thiết kế lại phạm vi dữ liệu dùng chung và ảnh hưởng lên các consumer.
Một component gọi useContext ở cùng cấp JSX nơi chính nó trả về Provider mong muốn, nhưng lại đọc giá trị mặc định, nhóm cần xem xét vị trí component trong cây và thời điểm lookup Context.
Một custom hook xử lý form được gọi ở hai component khác nhau, nhóm tưởng hai component tự chia sẻ state vì dùng cùng hook nên dữ liệu không khớp, nhóm cần xác định phạm vi instance của hook và nơi sở hữu state chung.
Một custom hook khai báo useEffect đăng ký lắng nghe sự kiện trên window rồi được dùng ở năm component, mỗi lần thao tác có năm callback chạy, nhóm cần xác định phạm vi subscription và cách tránh công việc trùng.
Một custom hook gọi useState theo điều kiện enableFeature, khi bật tính năng trong lúc app chạy lỗi thứ tự hook xuất hiện, nhóm cần phân tích quy tắc gọi hook và cấu trúc API tùy chọn.
Một reducer điều khiển form nhiều bước nhận action NEXT dù dữ liệu bước hiện tại chưa hợp lệ, dẫn đến state bất nhất giữa UI và tiến trình, nhóm cần xác định các transition hợp lệ và cách kiểm thử hành động.
Một component cha truyền callback từ state cũ tới con lưu nó trong event listener dài hạn, sau khi đổi người dùng callback vẫn thao tác trên tài khoản trước, nhóm cần xác định vấn đề closure và vòng đời tham chiếu.
Một trang quản lý danh sách có nút sắp xếp và checkbox chọn dòng; sau khi chuyển thứ tự, checkbox đi theo vị trí chứ không theo bản ghi, nhóm cần xác định tương tác giữa key, dữ liệu lựa chọn và state của component con.
Một component điều khiển tab gọi hai setter trong một event nhưng xử lý logic ngay giữa hai lệnh theo giả định render đã cập nhật, khiến tab và tiêu đề không tương ứng, nhóm cần phân tích thứ tự dữ liệu trong callback.
Một widget đếm lượt xem gọi setter trong useEffect không khai báo dependency array, khiến mỗi render lại kích hoạt effect và giao diện cập nhật liên tục, nhóm cần phân tích quan hệ render, commit và điều kiện chạy effect.
Một màn chat tạo WebSocket trong effect rồi đăng ký listener, nhưng mỗi ký tự nhập làm mở thêm một kết nối, nhóm cần kiểm tra dependency của effect và thời điểm hủy subscription.
Một component lắng nghe window.resize nhưng không gỡ listener khi unmount, sau nhiều lần chuyển màn một thao tác resize tạo hàng chục callback, nhóm cần điều tra vòng đời effect và cleanup.
Một thư viện biểu đồ được khởi tạo bằng effect mỗi khi dữ liệu đổi nhưng không hủy instance cũ; sau nhiều lần lọc biểu đồ bị vẽ chồng, nhóm cần xác định ranh giới khởi tạo, cập nhật và giải phóng đối tượng.
Một màn tìm kiếm gọi API theo query trong effect, người dùng gõ nhanh ba từ khóa nhưng phản hồi chậm của từ khóa đầu ghi đè kết quả cuối, nhóm cần tái hiện thứ tự phản hồi và kiểm tra tính hợp lệ trước khi cập nhật state.
Một màn chi tiết tải dữ liệu theo productId, khi người dùng đổi nhanh sản phẩm kết quả tải của ID cũ xuất hiện trên màn mới, nhóm cần đánh giá dependency, hủy tác vụ và tiêu chí sử dụng response.
Một effect phụ thuộc vào object options được tạo trong body, mỗi render làm object có tham chiếu mới nên effect gửi nhiều request dù giá trị không đổi, nhóm cần xác định nguồn thực của dependency.
Một effect dùng dependency array rỗng nhưng vẫn đọc selectedTeam từ props, sau khi người dùng đổi team listener tiếp tục xử lý team ban đầu, nhóm cần điều tra stale closure và hợp đồng đồng bộ.
Một bộ đếm dùng setInterval trong effect và callback giữ count tại thời điểm mount, sau một giây giao diện tăng một rồi đứng, nhóm cần xác định cách callback timer đọc state và thời điểm cập nhật.
Một nhóm dùng effect để chép dữ liệu từ props vào state mỗi lần props đổi, khiến form render một nhịp với giá trị cũ rồi cập nhật lại, nhóm cần phân biệt dữ liệu dẫn xuất với trạng thái cần lưu riêng.
Một trang hiển thị trạng thái mạng bằng navigator.onLine đọc lúc mount, sau khi thiết bị mất kết nối UI vẫn báo online, nhóm cần xác định cách lắng nghe sự kiện hệ thống và bảo đảm cleanup.
Một thư viện bản đồ bên ngoài React có thể thay đổi viewport từ cả props lẫn thao tác kéo, khi người dùng pan map có vòng lặp cập nhật khiến bản đồ giật, nhóm cần phân định nguồn dữ liệu và sự kiện cần đồng bộ.
Một ứng dụng ghi analytics trong effect khi màn hình xuất hiện, ở môi trường phát triển sự kiện đôi lúc được ghi nhận hai lần, nhóm cần phân tích phép kiểm tra của StrictMode và tính an toàn của thao tác ghi.
Một màn chat đổi roomId nhưng effect chỉ cleanup khi đóng cả trang, khiến tin nhắn từ phòng cũ vẫn xuất hiện, nhóm cần xác định mốc teardown tương ứng với thay đổi tham số kết nối.
Một nút Send chuyển state submitted thành true và effect theo dõi state này để gửi email, khi component được khôi phục hoặc state bị đồng bộ lại lệnh gửi có nguy cơ lặp, nhóm cần phân biệt sự kiện người dùng và effect.
Một ô nhập cập nhật error bằng effect sau khi value đổi, khiến thông báo lỗi xuất hiện trễ một nhịp, nhóm cần xem xét dữ liệu validation có thể được tính lúc render hay cần đồng bộ bên ngoài.
Hai màn dùng effect để đổi document.title, khi đóng màn sau tiêu đề vẫn giữ của màn đã đóng, nhóm cần xác định quyền sở hữu tài nguyên toàn cục và hành vi khi nhiều effect cùng ghi.
Một danh sách vô hạn tạo IntersectionObserver theo ref của ô cuối, nhưng khi ô cuối được thay node mới observer vẫn theo dõi node cũ, nhóm cần xác định vòng đời observer và ranh giới danh tính DOM.
Một component dùng ResizeObserver đo chiều rộng container rồi thay class CSS theo số đo, đôi lúc gây vòng lặp thay đổi kích thước, nhóm cần xác định quan hệ layout–đo đạc–state.
Một màn có hai request độc lập cùng set loading=true rồi khi một request hoàn tất đặt loading=false, spinner biến mất dù request còn lại chưa xong, nhóm cần xác định mô hình quản lý trạng thái tải.
Một toast có effect đặt timeout tự ẩn, khi xuất hiện toast mới thì timeout từ toast trước làm mất toast hiện tại, nhóm cần kiểm tra dependency của timer và điều kiện hủy đúng khi dữ liệu đổi.
Một màn yêu cầu quyền truy cập lịch thiết bị ngay trong effect khi mount, người dùng từ chối và mỗi lần quay lại trang lại bị hỏi, nhóm cần phân biệt quyền truy cập theo hành động với đồng bộ dữ liệu.
Một biểu mẫu dùng một effect đọc localStorage và effect khác ghi state vào localStorage lúc khởi tạo, đôi khi dữ liệu đã lưu bị thay bằng form trống, nhóm cần phân tích thứ tự khởi tạo và nguồn giá trị ban đầu.
Một giỏ hàng đồng bộ localStorage, người dùng mở hai tab cùng cập nhật và kết quả trong hai tab không khớp, nhóm cần xem xét giới hạn của state riêng và cơ chế thông báo thay đổi ngoài React.
Một đồng hồ số cập nhật bằng timer mỗi giây, khi tab trình duyệt bị đưa vào nền timer bị giãn và giờ trên màn hình lệch, nhóm cần xác định nguồn thời gian thực và chiến lược đồng bộ khi tab hoạt động lại.
Một dialog đo kích thước nội dung qua effect thông thường nhưng người dùng thấy layout nhảy sau khi mở, nhóm cần xác định yêu cầu đo DOM tương đối với quá trình paint và tác động lên trải nghiệm.
Một custom hook useSearch được viết để trả kết quả và trạng thái tải, nhưng lại đặt state ngay trong thân hook khi render, tạo vòng render liên tục, nhóm cần kiểm tra tính thuần của hook và tác dụng phụ.
Một custom hook quản lý WebSocket được hai component cùng gọi, tạo hai kết nối đến cùng một room dù team muốn dùng chung, nhóm cần xác định phạm vi mỗi lần gọi hook và nơi sở hữu subscription.
Một custom hook trả về callback reload mới mỗi lần render; component tiêu thụ dùng callback trong dependency khiến effect tải lại liên tục, nhóm cần kiểm tra ranh giới tham chiếu và kỳ vọng của API hook.
Một bộ component copy cùng đoạn effect đăng ký phím tắt, nhưng một component không cleanup và ba component cùng phản ứng với một phím, nhóm cần xác định yêu cầu dùng chung và phạm vi đăng ký.
Một trang báo cáo bị chậm do gọi request trực tiếp trong thân component để lấy thống kê, mỗi lần state phụ thay đổi lại phát request, nhóm cần xác định ranh giới render thuần và cơ chế đồng bộ ngoài.
Một trình phát video ngoài React nhận URL mới qua props nhưng mỗi lần đổi âm lượng component tái tạo player làm phát lại từ đầu, nhóm cần thiết kế vòng đời instance và cách cập nhật thuộc tính.
Một ứng dụng mở modal và gọi effect để focus trường đầu nhưng hai modal có thể mở cùng lúc, focus liên tục nhảy qua lại, nhóm cần xác định quyền sở hữu thao tác focus và điều kiện kích hoạt effect.
Một ứng dụng đăng ký document.visibilitychange trong effect để tạm dừng xử lý media, nhưng sau khi chuyển trang listener vẫn chạy và gọi đến object đã hủy, nhóm cần kiểm tra teardown và tham chiếu tới instance ngoài.
Một component thêm listener vào đối tượng API bên ngoài, callback giữ giá trị userId cũ sau khi user đăng xuất đăng nhập lại, nhóm cần phân tích việc tái đăng ký subscription và thông tin dùng tại thời điểm phát sự kiện.
Một tác vụ fetch được khởi tạo từ effect và chỉ xử lý nhánh thành công, sau khi component unmount request lỗi vẫn ghi log như lỗi giao diện hiện hành, nhóm cần phân biệt yêu cầu bị hủy, lỗi mạng và thông báo cho người dùng.
Một form nhập mã OTP cần tự focus ô kế tiếp, nhưng khi số ô đổi theo cấu hình các ref theo vị trí không còn trỏ tới node đúng, nhóm cần xác định cách quản lý danh sách node DOM thay đổi.
Một component gọi ref.current.focus trong lúc render trước khi ô nhập xuất hiện, nên đôi lúc ref là null, nhóm cần phân tích thời điểm React gắn DOM node và mốc được phép thao tác imperative.
Một widget lưu số lần gọi API trong useRef, developer mong thay đổi giá trị ref sẽ làm giao diện cập nhật nên màn hình vẫn đứng yên, nhóm cần phân biệt ref với state và trách nhiệm của render.
Một thư viện đồ họa được giữ trong ref nhưng mỗi lần component render vẫn tạo instance mới, gây tăng tài nguyên và đối tượng không được hủy, nhóm cần xác định nơi khởi tạo và tuổi thọ tham chiếu.
Một custom hook giữ callback mới nhất trong ref cho listener lâu dài nhưng callback vẫn đọc selectedItem cũ, nhóm cần kiểm tra thời điểm cập nhật ref và quan hệ với snapshot của lần render.
Một component Button tùy chỉnh được dùng bởi parent muốn focus bằng ref nhưng ref chưa tới được node button thật, nhóm cần xác định hợp đồng truyền ref phù hợp phiên bản React và giới hạn truy cập DOM.
Một modal cần cho parent gọi hành động focusFirstInvalidField nhưng không muốn công khai toàn bộ cấu trúc DOM, nhóm cần xác định giao diện imperative tối thiểu và cách kiểm thử qua ref.
Một trang theo dõi scrollTop bằng ref nhưng dựa trực tiếp vào giá trị đó để hiện nút Back to top, kết quả UI không đổi khi cuộn, nhóm cần xác định dữ liệu nào phải được đưa vào quá trình render.
Một ứng dụng có ba modal giống nhau, code dùng document.querySelector theo class toàn cục để focus và luôn chọn input ở modal đầu, nhóm cần tìm ranh giới DOM theo component và phương án tham chiếu ổn định.
Một vùng cuộn đo chiều cao header để tính kích thước phần thân, nhưng phép đo xảy ra khi header bị ẩn nên giá trị bằng không, nhóm cần xác định thời điểm đo và phản ứng khi layout thay đổi.
Một ứng dụng chat tự focus ô nhập sau mỗi tin nhắn mới, khiến con trỏ của người dùng đang chỉnh sửa thông điệp khác bị di chuyển, nhóm cần xác định khi nào focus là hành vi có chủ đích.
Một danh sách 3.000 hàng mỗi hàng có component Row, khi gõ vào ô tìm kiếm mọi hàng đều render dù dữ liệu chưa đổi, nhóm cần đo nguyên nhân render và đánh giá ranh giới tối ưu.
Một component Row được React.memo nhưng vẫn render khi cha thay state vì prop options là object mới mỗi lần, nhóm cần kiểm tra tham chiếu của props và yêu cầu thực sự về memoization.
Một nhóm bọc toàn bộ callback trong useCallback dù không có component con nào cần tham chiếu ổn định, code phức tạp nhưng thời gian render không giảm, nhóm cần xác định phép đo nào chứng minh lợi ích.
Một dashboard tính thống kê nặng từ dữ liệu sản phẩm trong từng render dù đầu vào không đổi, nhóm cần đánh giá chi phí tính toán và trường hợp useMemo có thể có ý nghĩa.
Một biểu đồ dùng useMemo cho cấu hình nhưng thiếu một dependency, sau khi người dùng đổi màu đường biểu đồ vẫn dùng màu cũ, nhóm cần tái hiện lỗi và xác định dữ liệu thực sự chi phối giá trị memo.
Một danh sách dùng memoization cho filteredItems nhưng truyền callback mới tới hàng con mỗi lần parent render, nhóm cần tách chi phí tính toán khỏi chi phí cập nhật component.
Một component React.memo đọc dữ liệu ThemeContext thay đổi thường xuyên và vẫn render khi theme đổi, team tưởng memo phải chặn mọi render, nhóm cần kiểm tra giới hạn của memo với Context.
Một trang tính số tiền từ danh sách hàng và mã giảm giá nhưng lưu tổng tiền trong state cập nhật ở một số handler, khi API thay giá tổng bị sai, nhóm cần phân biệt dữ liệu dẫn xuất với state có thẩm quyền.
Một bộ lọc lớn dùng useTransition để ưu tiên phản hồi nhập liệu, nhưng ô nhập vẫn phản hồi chậm vì cập nhật value cũng nằm trong transition, nhóm cần xác định các cập nhật nào cần phản hồi tức thì.
Một màn tìm kiếm dùng useDeferredValue cho danh sách nặng, người dùng đổi từ khóa và tạm thời thấy kết quả cũ, nhóm cần xác định cách diễn đạt trạng thái kết quả đang chờ để tránh hiểu nhầm.
Một component tạo màu avatar từ Math.random trong thân render, màu của cùng người dùng thay đổi sau mỗi thao tác không liên quan, nhóm cần xác định yêu cầu về render thuần và định danh nhất quán.
Một nhóm profiling giao diện trong chế độ development rồi kết luận một phép memo làm tăng CPU, nhưng kết quả khác khi build release, nhóm cần thiết kế phép đo và hiểu tác động kiểm tra của môi trường phát triển.
Một thư viện bên thứ ba sửa innerHTML của một node mà React cũng điều khiển, sau khi state đổi nội dung bị ghi đè hoặc xuất hiện lỗi, nhóm cần phân tích ranh giới sở hữu DOM giữa hai hệ thống.
Một component tích hợp trình phát video bên ngoài React, khi parent ẩn component thì âm thanh vẫn phát vì đối tượng media chưa hủy, nhóm cần xác định hành vi cleanup và thử cả unmount lẫn thay props.
Một ứng dụng dùng portal để hiển thị modal trong document.body, nhưng click bên trong modal vẫn gọi handler của component cha trong React tree, nhóm cần phân tích sự khác biệt giữa cây DOM và cây sự kiện React.
Một modal render qua portal nhưng một số style dựa vào CSS ancestor của màn chính không còn tác dụng, nhóm cần phân biệt Context truyền trong React tree với kiểu dáng phụ thuộc vị trí DOM.
Một danh sách ảo hóa tái sử dụng DOM row khi cuộn, các ô nhập mất bản nháp vì state nằm trong row bị unmount, nhóm cần xác định nơi sở hữu dữ liệu chỉnh sửa và danh tính mục.
Một ứng dụng render dữ liệu từ store ngoài React nhưng chỉ đọc biến toàn cục trong body, khi store thay đổi không có render mới, nhóm cần phân tích cơ chế subscription và snapshot nhất quán.
Một component dùng useSyncExternalStore để đọc trạng thái trực tuyến nhưng subscribe không dọn listener khi unmount, các lần quay lại màn làm tăng callback, nhóm cần kiểm tra hợp đồng subscribe và cleanup.
Một màn chat thêm tin nhắn mới lên đầu, đang dùng index làm key nên menu mở rộng và ô phản hồi của tin cũ chuyển sang tin khác, nhóm cần kiểm thử reorder, insert và delete với state theo hàng.
Một test React chỉ kiểm tra snapshot component Counter ở lần mount đầu; sau khi thêm tính năng tăng liên tiếp lỗi cập nhật state không bị phát hiện, nhóm cần thiết kế phép thử tương tác quan sát kết quả hiển thị.
Một test form gọi trực tiếp hàm handler nên không phát hiện việc bấm Enter kích hoạt submit mặc định và tải lại trang, nhóm cần xác định cách tái hiện sự kiện như hành vi người dùng.
Một test danh sách thêm mục vào đầu và kiểm tra chỉ text mới, không kiểm tra checkbox của mục cũ đã bị chuyển trạng thái vì key theo index, nhóm cần thêm tình huống kiểm tra danh tính.
Một test custom hook giả định useEffect setup đúng một lần, sau khi bật StrictMode trong môi trường phát triển test thất bại, nhóm cần xác định hành vi bất biến thực sự của subscription.
Một đội chuẩn bị bàn giao các component và custom hook React nhưng chưa mô tả props nào thay đổi, state do ai sở hữu và effect nào cần cleanup, nhóm cần xác định tài liệu hợp đồng và kịch bản kiểm thử hồi quy.
