Một thư viện C trả về con trỏ tới tên thiết bị do hàm dò tìm tạo trên stack; ở bản debug tên còn đọc được nhưng trong bản tối ưu nội dung bị thay đổi sau khi hàm trả về.
Ứng dụng đọc gói tin nhị phân có trường độ dài do client gửi, sau đó sao chép từng byte vào buffer cấp phát theo một kích thước khác; khi trường độ dài lớn hơn dự kiến, dữ liệu của bản ghi kế bên bị ghi đè.
Một vòng lặp xử lý mảng dùng chỉ số cuối cùng bằng đúng số phần tử đã cấp phát, lỗi chỉ xuất hiện với dữ liệu sát biên và trình kiểm tra bộ nhớ báo truy cập ngoài vùng hợp lệ.
Một API nhận con trỏ đến phần tử đầu và số phần tử, nhưng caller truyền số byte thay vì số phần tử; khi đổi kiểu phần tử từ byte sang số nguyên, hàm đọc vượt bộ nhớ mà compiler không cảnh báo.
Một bộ phân tích giao thức nhận vùng dữ liệu và độ dài, nhưng dùng hàm xử lý chuỗi yêu cầu ký tự kết thúc NUL; dữ liệu nhị phân không có NUL khiến hàm tiếp tục đọc ra ngoài buffer.
Một thành phần tạo con trỏ chỉ đến vị trí ngay sau phần tử cuối của mảng để đánh dấu kết thúc, sau đó vô tình dereference nó trong nhánh xử lý input rỗng.
Một hàm xử lý ảnh nhận con trỏ tới pixel ở hàng thứ hai rồi so sánh với con trỏ thuộc một vùng cấp phát khác để tính số pixel còn lại; lỗi chỉ xảy ra khi các vùng nhớ nằm xa nhau.
Một ứng dụng nhận dữ liệu có kích thước rất lớn, cộng offset với length trước khi kiểm tra giới hạn; phép cộng size_t bị tràn rồi qua được kiểm tra mặc dù phạm vi đọc thực tế vượt buffer.
Một hàm lấy phần tử ở vị trí cuối dùng giá trị length trừ một khi mảng rỗng; với kiểu size_t, phép trừ tạo chỉ số lớn và quá trình truy cập làm chương trình lỗi.
Một thư viện lưu cặp pointer và length cho view dữ liệu, nhưng caller chỉ cập nhật pointer sau khi bỏ header; lần đọc sau vẫn dùng length cũ và vô tình đi quá điểm cuối của view.
Một bộ giải mã nhận dữ liệu từ mạng có thể chứa byte bằng không giữa payload; thành phần downstream coi nó là C string và xử lý ngắn hơn độ dài thực, làm sai checksum.
Một ứng dụng tạo vùng con bằng cách lấy offset từ đầu mảng nhưng chưa kiểm tra offset có nhỏ hơn tổng kích thước; input không tin cậy tạo con trỏ ngoài phạm vi hợp lệ trước khi xử lý.
Một bộ xử lý đa chiều dùng số cột để tính bước nhảy của từng hàng, nhưng ma trận thực được lưu có stride lớn hơn do padding; dữ liệu hàng sau được lấy nhầm từ giữa hàng trước.
Một hàm nhận con trỏ cùng capacity và số byte đã dùng, nhưng cập nhật số byte đã dùng trước khi kiểm tra số byte mới thêm; sau lỗi, metadata nói rằng buffer chứa nhiều dữ liệu hơn thực tế.
Một parser duyệt chuỗi UTF-8 bằng chỉ số byte nhưng hiển thị con trỏ cắt ở biên ký tự; một chuỗi có ký tự nhiều byte bị chia đôi và khối xử lý tiếp theo đọc dữ liệu không hợp lệ.
Một routine sao chép các phần tử trong cùng một mảng để xóa phần tử giữa, nhưng vùng nguồn và đích chồng lấn trong khi hàm sao chép được chọn không hỗ trợ overlap.
Một packet decoder dùng phép trừ giữa hai pointer để lấy độ dài payload, nhưng một pointer được xây từ dữ liệu của packet khác; kết quả không còn mô tả vùng mảng chung.
Một driver truyền con trỏ tới vùng nhớ DMA và độ dài buffer, nhưng tầng gọi bỏ qua yêu cầu căn chỉnh và kích thước cụ thể của thiết bị; lỗi chỉ xuất hiện trên một cấu hình phần cứng.
Một hàm nhận pointer vào byte đầu của cấu trúc rồi đọc nhiều byte như header đã định dạng, nhưng gói nhận ngắn hơn kích thước header; dữ liệu biên gây đọc vượt cuối vùng.
Một ứng dụng parse danh sách phần tử với số lượng lấy từ file, nhân count với kích thước mỗi phần tử để malloc; dữ liệu đầu vào lớn làm phép nhân tràn và vùng được cấp nhỏ hơn dự kiến.
Một API nhận output buffer do caller cấp và dung lượng tương ứng, nhưng không mô tả hành vi khi buffer quá nhỏ; hai caller khác nhau giả định kết quả trả về theo đơn vị khác nhau và dẫn đến ghi tràn.
Một hàm trả pointer tới biến cục bộ của một helper, con trỏ được lưu trong cấu trúc ứng dụng để dùng sau nhiều request; lỗi tồn tại dai dẳng nhưng không tái hiện ổn định.
Một parser dùng buffer cục bộ để dựng thông điệp lỗi rồi trả về con trỏ nội dung cho caller; log được ghi ở một bước khác sau khi stack frame đã biến mất.
Một API trả con trỏ tới buffer tĩnh nội bộ, hai lời gọi nối tiếp dùng chung vùng nhớ; caller giữ kết quả lần đầu và phát hiện nội dung thay đổi sau lời gọi thứ hai.
Một hàm dùng vùng nhớ do caller cấp để trả kết quả, nhưng chữ ký và tài liệu không nói kích thước tối thiểu; một caller sử dụng buffer trên stack quá ngắn và lỗi với đầu vào dài.
Một object cấu hình giữ borrowed pointer tới chuỗi đầu vào của caller; caller giải phóng chuỗi ngay sau khi tạo object vì cho rằng constructor đã tạo bản sao.
Một callback được đăng ký với context pointer tới một cấu trúc trên stack của hàm setup; callback được kích hoạt từ event loop sau khi hàm setup đã kết thúc.
Một hệ thống truyền con trỏ tới item trong mảng động cho nhiều thành phần; khi mảng tăng dung lượng và được chuyển chỗ, các con trỏ item cũ vẫn được sử dụng trong callback.
Một module lưu string view gồm pointer và độ dài vào payload đang nằm trong buffer tạm; buffer được tái sử dụng cho gói mạng tiếp theo và view cũ hiển thị dữ liệu gói mới.
Một API trả địa chỉ của một phần tử bên trong object có owner, nhưng không nói rằng địa chỉ sẽ hết hiệu lực khi object bị resize hoặc destroy; caller giữ pointer ngoài vòng đời của owner.
Một cấu trúc lưu con trỏ tới string literal rồi một routine chỉnh sửa chuỗi theo in-place; lỗi chỉ xuất hiện trên môi trường mà vùng chứa literal được bảo vệ chỉ đọc.
Một thư viện trả borrowed pointer tới dữ liệu của một bảng tra cứu nội bộ; caller gọi hàm giải phóng như với owned pointer, làm heap bị hỏng sau nhiều lần tra cứu.
Một ứng dụng lấy con trỏ tới dữ liệu do hàm getenv quản lý và sửa trực tiếp nội dung, đồng thời nhiều phần khác đọc biến môi trường; hành vi khác nhau giữa các runtime.
Một wrapper trả con trỏ tới phần đầu của một chuỗi được cấp phát, nhưng caller đổi pointer để bỏ prefix rồi free địa chỉ đã dịch thay vì địa chỉ gốc.
Một routine lưu pointer tới vùng nhớ của một đối tượng do thư viện ngoài quản lý, sau đó đóng thư viện trước khi hoàn tất xử lý; pointer trở thành dangling mà trạng thái chưa được đánh dấu.
Một object chứa con trỏ dữ liệu và độ dài được copy bằng phép gán cấu trúc, tạo hai object trỏ cùng vùng nhớ; cả hai destructor đều coi mình là chủ sở hữu độc lập.
Một cache giữ pointer tới từng thành phần con bên trong một cấu trúc lớn; lúc cấu trúc bị realloc do bổ sung trường, cache tiếp tục truy cập các địa chỉ cũ.
Một hàm nhận con trỏ có thể null để báo rằng không có dữ liệu, nhưng một đường thực thi kiểm tra length trước rồi dereference pointer mà không xác nhận trạng thái không có dữ liệu.
Một API yêu cầu caller giữ buffer sống đến lúc callback hoàn tất, nhưng caller đưa vào buffer stack và quay lại event loop; callback nhận dữ liệu hỏng khi công việc chạy chậm.
Một vùng nhớ được cấp phát trong một library và trả về cho ứng dụng chính, nhưng hai bên dùng cơ chế allocator khác nhau trên một nền tảng; caller giải phóng bằng hàm không tương ứng.
Một ứng dụng đặt con trỏ owned vào nhiều field của các object liên quan, sau đó chuyển quyền sở hữu mà không cập nhật field cũ; nhánh cleanup cuối giải phóng cùng vùng nhớ hai lần.
Một API C có thao tác lấy borrowed pointer vào nội dung string nhưng tài liệu không nói được phép dùng sau khi owner bị hủy; caller chuyển pointer sang thread nền.
Một hàm trả con trỏ tới một compound literal được tạo trong block ngắn, nhưng caller giữ con trỏ sau khi block kết thúc; lỗi khác nhau theo mức tối ưu compiler.
Một routine trả pointer tới data của mapping file rồi đóng mapping khi hàm kết thúc, khiến bộ xử lý phía sau chạm vào vùng địa chỉ không còn được map.
Một struct có flexible array member được cấp phát với phần dư cho payload, nhưng nhánh đọc dùng sizeof struct thay vì dung lượng thực để suy luận số byte có sẵn.
Một vùng nhớ được mở rộng bằng realloc khi cần thêm phần tử, nhưng code ghi đè ngay pointer gốc bằng kết quả mà không giữ khả năng cleanup nếu cấp phát thất bại.
Một ứng dụng dùng realloc cho mảng động trong khi lưu con trỏ tới từng phần tử; sau lần mở rộng thành công, con trỏ cũ vẫn được truyền cho hàm xử lý tiếp theo.
Một nhánh resize mảng tạo capacity mới bằng phép nhân đôi, nhưng không kiểm tra tràn số hoặc giới hạn kích thước allocator; khi dữ liệu lớn, chương trình cấp vùng nhỏ bất thường.
Một container C tăng size trước rồi gọi realloc; khi cấp phát trả lỗi, dữ liệu cũ vẫn còn nhưng size đã mô tả nhiều phần tử chưa tồn tại.
Một chương trình giả định malloc luôn thành công vì input thường nhỏ; trong thử nghiệm giới hạn bộ nhớ, dereference con trỏ null gây crash thay vì báo lỗi tài nguyên.
Một parser dùng calloc để khởi tạo bảng trạng thái, nhưng số lượng phần tử và kích thước phần tử được tính từ hai trường input không đáng tin; bộ nhớ cấp và metadata có thể không khớp khi kích thước tràn.
Một API sử dụng malloc với kích thước bằng không và coi pointer trả về luôn null; hành vi của nhánh rỗng khác nhau giữa môi trường libc mà sản phẩm hỗ trợ.
Một thư viện dùng realloc để thu nhỏ mảng về kích thước không khi hết phần tử và không định nghĩa cách xử lý theo chuẩn C và phiên bản runtime đang dùng.
Một module gọi free với pointer vào giữa một vùng cấp phát thay vì pointer gốc, vì API cắt bỏ header và đánh mất thông tin owner ban đầu.
Một component giải phóng object, nhưng trường status vẫn báo object đã khởi tạo; đường lỗi chạy sau đó cố đọc dữ liệu qua con trỏ đã được giải phóng.
Một API có hai tham số output pointer và output length; khi cấp phát thất bại, một tham số được cập nhật còn tham số kia giữ giá trị của lần gọi trước.
Một hàm tạo danh sách 50 phần tử bằng cách cấp phát riêng từng node; ở node thứ 37, malloc lỗi và chỉ các node vừa mới tạo được cleanup, để lại phần đầu danh sách không còn owner.
Một parser cấp phát buffer tạm, table và object kết quả trong nhiều bước; khi bước kiểm tra cuối thất bại, nhánh return sớm bỏ qua giải phóng các vùng cấp phát ở bước đầu.
Một routine xử lý ảnh mở file, cấp buffer, dựng LUT và tạo output; khi cấp output thất bại, file handle được đóng nhưng các vùng nhớ trung gian vẫn còn được giữ.
Một hàm clone object có nhiều string fields đã cấp phát từng phần; khi copy một field thất bại, clone chưa hoàn chỉnh bị trả lại như thể đã hợp lệ.
Một constructor C thiết lập con trỏ thành null ở một số field nhưng quên các field còn lại; hàm destroy gặp lỗi khi được gọi trên object chỉ khởi tạo một phần.
Một API create cập nhật output pointer thành object trước khi hoàn tất các thành phần bên trong; khi thất bại, caller thấy pointer khác null và nhầm rằng object dùng được.
Một library nhận allocator callback do caller cung cấp nhưng cleanup ở đường lỗi dùng free của libc; lỗi chỉ xuất hiện khi ứng dụng dùng memory pool tùy chỉnh.
Một thao tác thêm item phải cấp phát cả node và chuỗi nhãn; khi cấp nhãn thất bại, node đã được nối vào danh sách nhưng chuỗi còn null và cấu trúc nội bộ bị mất tính nhất quán.
Một hàm dựng cây cú pháp ghi kết quả vào container gốc sau từng bước, nhưng nếu một nhánh parse thất bại thì container chứa cả node hợp lệ lẫn node chưa hoàn chỉnh.
Một API resize nhiều mảng song song cho position, color và index; khi mảng thứ hai resize thành công và mảng thứ ba thất bại, trạng thái capacity của ba mảng không còn khớp.
Một bộ giải mã khởi tạo nhiều phần đầu ra bằng malloc, nhưng contract không nói output là trạng thái nguyên tử hay từng phần được phép; các caller xử lý lỗi theo cách không thống nhất.
Một hàm build dữ liệu thay thế object hiện tại và giải phóng bản cũ trước khi bản mới cấp phát xong; lỗi OOM khiến trạng thái hợp lệ trước đó bị mất hoàn toàn.
Một thư viện trả mã lỗi khi cấp phát không đủ nhưng vẫn giữ một số buffer mới trong cache; caller retry nhiều lần khiến mức sử dụng bộ nhớ tăng theo số lần thất bại.
Một pipeline xử lý file tạo buffer trung gian mỗi stage, nhưng stage cuối có nhánh báo lỗi mà không giải phóng dữ liệu đã được chuyển quyền sở hữu từ stage trước.
Một chương trình có nhiều đường goto cleanup nhưng flag cho biết resource đã tạo không được cập nhật đồng bộ; một số đường cleanup gọi hàm hủy với pointer chưa khởi tạo.
Một API cần hủy object hai lần an toàn theo quy trình shutdown, nhưng caller không thống nhất việc đặt pointer về null sau free; lần hủy thứ hai đi vào vùng nhớ cũ.
Một callback giải phóng buffer ở nhánh thành công trong khi caller cũng giải phóng buffer khi nhận kết quả; lỗi double free chỉ xuất hiện khi callback được gọi đồng bộ thay vì bất đồng bộ.
Một bộ đệm có owner chuyển từ tầng mạng sang tầng parser khi enqueue thành công; lúc queue đầy và enqueue thất bại, hai tầng đều cho rằng tầng kia sẽ free buffer.
Một hàm chuyển ownership khi trả thành công nhưng vẫn đọc con trỏ nguồn sau thao tác, khiến nội dung bị dùng lại trong một đường xử lý có asynchronous destroy.
Một thư viện có API nhận dữ liệu chỉ đọc nhưng tham số không dùng const, khiến caller không biết hàm có được phép thay đổi hoặc giữ lại buffer sau khi trả về hay không.
Một API trả owned pointer nhưng không cung cấp hàm destroy tương ứng và không mô tả allocator đã dùng; ứng dụng khác nền tảng gặp lỗi khi cố tự giải phóng.
Một cấu trúc quản lý tài nguyên chứa file descriptor và heap pointer; hàm cleanup đang free pointer trước khi callback đóng file sử dụng dữ liệu trong pointer.
Một API thay đổi cấu trúc in-place khi input và output cùng trỏ một vùng nhớ, nhưng không mô tả hỗ trợ aliasing; cùng lời gọi chạy đúng với hai buffer riêng và sai khi dùng chung.
Một thư viện C chấp nhận pointer const từ caller nhưng giữ pointer vào cache lâu dài; caller dùng buffer trên stack khiến cache tham chiếu tới dữ liệu đã hết vòng đời.
Một SDK sử dụng opaque handle cho object nội bộ nhưng API getter trả thêm pointer vào bộ nhớ nội bộ; ứng dụng vô tình giải phóng pointer getter như thể handle khác.
Một thư viện cần truyền quyền sở hữu buffer qua ranh giới plugin; khi plugin unload, một routine trong host vẫn gọi destructor nằm trong module đã unload.
Một hàm tạo chuỗi trả về con trỏ và length, nhưng caller tự gọi strlen sau khi nhận dữ liệu binary có byte NUL; dữ liệu được giải phóng đúng nhưng kích thước truyền tiếp bị cắt.
Một API xử lý danh sách pointer nhận cả ownership của từng item lẫn container; khi một item bị lỗi, caller chỉ free mảng pointer và để leak tất cả payload item.
Một ứng dụng C dùng reference counting thủ công cho object chia sẻ; một đường trả lỗi bỏ qua tăng refcount trước khi lưu pointer, làm object bị hủy khi consumer khác còn dùng.
Một nhóm dùng API callback có tham số user_data trỏ tới object owner, nhưng không cung cấp cơ chế unregister; sau khi owner bị destroy, hệ thống sự kiện vẫn gọi callback.
Một hàm sao chép chuỗi dùng số byte bằng đúng độ dài nội dung nhưng bỏ sót chỗ dành cho ký tự NUL; output chỉ lỗi khi được chuyển tiếp tới hàm chuỗi tiêu chuẩn.
Một API định dạng log ghi vào buffer fixed-size với số byte được snprintf trả về, nhưng caller coi số đó luôn là số byte thực đã ghi và di chuyển con trỏ vượt capacity.
Một routine gọi strlen trên dữ liệu mạng dài hàng MB trước khi kiểm tra giới hạn packet; dữ liệu không có NUL làm chương trình quét ngoài vùng nhận được.
Một bộ phân tích thông điệp tin vào trường byte length nhưng parse field hai byte khi chỉ còn một byte cuối buffer; lỗi tái hiện tại packet bị cắt giữa chừng.
Một hệ thống đọc số lượng bản ghi từ file và dùng kiểu int để biểu diễn kích thước nhận được từ size_t; file lớn làm giá trị âm rồi được chuyển lại thành kích thước cấp phát rất lớn.
Một parser lưu độ dài âm từ input vào kiểu unsigned và dùng trực tiếp để kiểm tra capacity; trường lỗi trở thành số lớn khiến phép toán phạm vi khó phát hiện.
Một routine đọc header có cấu trúc chứa uint32_t và truy cập bằng cast trực tiếp từ buffer network; trên CPU yêu cầu căn chỉnh, truy cập có thể tạo lỗi bus.
Một thành phần đọc trường 16-bit của giao thức bằng cast pointer và quên quy ước endian; dữ liệu đúng trên máy thử nhưng sai trên thiết bị có byte order khác.
Một serializer gửi nguyên bytes của struct qua mạng để giảm công sức mã hóa; khi compiler thay đổi padding hoặc ABI, bên nhận đọc sai offset dù source các field không đổi.
Một API đưa sizeof pointer làm kích thước buffer do quên rằng tham số mảng đã suy biến thành pointer ở ranh giới hàm; dữ liệu lớn hơn kích thước con trỏ bị cắt mất.
Một thư viện đọc vùng nhớ bằng kiểu struct khác với kiểu đã dùng để ghi, dựa trên việc chúng có kích thước bằng nhau; bản tối ưu compiler gây kết quả bất thường do quy tắc aliasing.
Một thuật toán chuyển mảng byte sang các phần tử số thực bằng ép kiểu pointer; địa chỉ không căn chỉnh và effective type khác nhau gây hành vi không xác định trên một số nền tảng.
Một vòng lặp xử lý dữ liệu dùng pointer arithmetic nhân chỉ số với bước nhảy sai; với struct có padding, offset tính tay không trùng layout thực tế của mảng.
Một hệ thống lưu offset tới field trong struct bằng giá trị hard-code, nhưng thêm một trường mới làm alignment thay đổi; bộ đọc nhị phân cũ áp offset không còn hợp lệ.
Một module nhúng dùng struct packed ánh xạ trực tiếp thanh ghi hoặc frame và lấy địa chỉ của field không aligned; một hàm downstream dereference pointer đó gây lỗi trên CPU thật.
Một thư viện cấp phát vùng nhớ cho vector có yêu cầu SIMD alignment, nhưng chỉ dùng bộ cấp phát thường không bảo đảm mức căn chỉnh riêng; bản build vectorized bị crash hiếm.
Một đoạn code dùng aligned_alloc với alignment và size bất kỳ mà không kiểm tra ràng buộc kích thước; trên một runtime vùng nhớ không được cấp như kỳ vọng.
Một object có flexible array member được cấp bằng tổng kích thước phần header với payload, nhưng tính toán cộng bị tràn ở input cực lớn và bộ cấp phát nhận kích thước nhỏ.
Một hàm tính kích thước cần cấp cho ma trận nhân rows, columns và sizeof element trong một biểu thức; một chiều dữ liệu lớn làm kết quả tràn trước khi kiểm tra giới hạn.
Một thành phần dùng pointer tagging để lưu cờ vào bit thấp của địa chỉ, nhưng giả định alignment mạnh hơn hợp đồng allocator thực tế; kết quả con trỏ bị khôi phục sai.
Một ứng dụng lưu pointer dưới dạng số nguyên có kích thước cố định rồi khôi phục về pointer, khiến địa chỉ bị cắt khi chuyển từ môi trường 32-bit sang 64-bit.
Một API chia sẻ cấu trúc binary giữa thư viện C và module viết bằng ngôn ngữ khác, nhưng phía nhận giả định cùng alignment, layout và độ rộng kiểu long trên mọi nền tảng.
Một thư viện dùng union để diễn giải payload theo nhiều kiểu nhưng trạng thái discriminant không được đồng bộ khi dữ liệu đổi loại; người đọc truy cập nhánh có layout khác.
Một parser dùng nhiều con trỏ trỏ vào cùng buffer rồi gọi realloc khi mở rộng; con trỏ tới field con tiếp tục được dùng dù buffer đã có thể chuyển sang địa chỉ mới.
Một ứng dụng quản lý arena allocator và giữ pointer tới object trong arena; khi reset arena cho frame mới, các object dài hạn vẫn giữ địa chỉ trỏ vào vùng đã tái sử dụng.
Một hệ thống memory pool cho request cấp phát nhiều object từ slab và giải phóng tất cả cùng lượt, nhưng một object được lưu vào cache toàn cục sau khi request kết thúc.
Một thuật toán dùng buffer stack với kích thước dựa trên số bản ghi do user nhập; số bản ghi lớn làm stack overflow trên thread có giới hạn stack thấp.
Một module dùng variable-length array cho ảnh có kích thước nhận từ tệp và không áp giới hạn; file độc hại làm chương trình hết stack trước khi bắt đầu xử lý.
Một ứng dụng nhúng dùng buffer tĩnh toàn cục để tránh cấp phát heap, nhưng hai hàm callback lồng nhau cùng sử dụng buffer; dữ liệu callback trước bị ghi đè.
Một driver giữ vòng buffer DMA và trao pointer thẳng cho consumer, nhưng buffer đã được chuyển về thiết bị trước khi consumer hoàn tất xử lý; dữ liệu frame bị thay dưới chân consumer.
Một logger ghi vào ring buffer có chỉ số đọc và ghi không đồng bộ giữa các thread; khi đầy, chỉ số wrap-around làm một số mục chưa đọc bị coi là trống.
Một producer enqueue pointer tới vùng stack của mình để worker thread xử lý; khi producer lặp vòng mới, vùng stack cũ bị ghi đè trước khi worker đọc.
Một consumer giữ pointer tới item trong queue sau khi đã pop và giải phóng node; thỉnh thoảng dữ liệu vẫn đúng vì heap chưa cấp lại nên lỗi chỉ xuất hiện dưới tải cao.
Một object được shared giữa hai thread, thread A gọi free ngay khi không còn dùng trong khi thread B vẫn đọc field qua pointer lấy trước đó; crash phụ thuộc lịch chạy.
Một chương trình dùng mutex để bảo vệ sửa cấu trúc dữ liệu nhưng trả pointer tới phần tử rồi unlock; caller đọc phần tử trong khi thread khác có thể xóa nó.
Một bộ đếm tham chiếu cho tài nguyên dùng phép tăng giảm thông thường giữa nhiều thread; hai lần release đồng thời làm số đếm sai và hủy object khi vẫn có consumer.
Một API callback bất đồng bộ trả status thành công trước khi bắt đầu sử dụng output buffer, nhưng caller free buffer ngay sau status mà không đợi callback hoàn thành.
Một library hỗ trợ hủy tác vụ từ thread khác, nhưng đường cancel và đường completion đều gọi cleanup cho cùng một context; lỗi double free tái hiện khi hai sự kiện đến sát nhau.
Một thread pool tái sử dụng context object từ memory pool, nhưng callback cũ đang đợi I/O và vẫn giữ pointer; khi object được cấp cho job mới, callback sửa trạng thái job mới.
Một ứng dụng dùng lock-free queue lưu địa chỉ node đã free rồi allocator nhanh chóng dùng lại cùng địa chỉ; thao tác so sánh pointer không phát hiện node đã thay thế.
Một hàm parse thành công phần lớn dữ liệu và ghi kết quả vào buffer caller trước khi báo lỗi ở cuối, nhưng API không định nghĩa liệu output vẫn có thể được sử dụng sau thất bại.
Một thư viện cấp phát tạm nhiều block để ghép dữ liệu sau đó chuyển ownership output cuối, nhưng đường lỗi giữa chừng vẫn giữ pointer tới output trong cache toàn cục.
Một API yêu cầu caller cấp buffer và trả số byte cần thiết khi không đủ, nhưng trong trường hợp lỗi nó lại ghi quá capacity trước khi trả thông tin kích thước.
Một ứng dụng nhận đối tượng đã init một phần từ thư viện ngoài, nhưng gọi destroy tiêu chuẩn mà không biết hàm destroy có hỗ trợ trạng thái chưa hoàn chỉnh hay không.
Một hàm tạo cây object từ dữ liệu JSON cấp phát mỗi node khi parse; input sai ở cuối làm toàn bộ node trước đó không được free dù hàm không trả kết quả.
Một thư viện C dùng nhiều allocator domains cho GPU memory và host memory; mã cleanup không lưu nguồn allocator nên nhánh lỗi gọi sai hàm release cho một số buffer.
Một API dùng nhiều output pointer và đặt từng pointer ngay sau khi cấp phát, nhưng caller không biết output nào thuộc sở hữu mình khi hàm trả error sau bước giữa.
Một routine dựng bảng hash mở rộng các buckets rồi có thể thất bại khi rehash; bảng cũ đã bị phá hủy nhưng bảng mới chỉ di chuyển được một phần node.
Một hàm copy-on-write muốn giữ dữ liệu cũ khi cập nhật thất bại, nhưng tăng refcount và tạo buffer mới không nhất quán làm leak ở đường rollback.
Một chương trình có cấp phát tùy biến để theo dõi OOM, nhưng một nhánh tạo chuỗi phụ vẫn dùng malloc trực tiếp và không đi qua cơ chế fail injection của test.
Một hệ thống chạy lặp hàng triệu chu kỳ mà peak RSS tăng từng chút sau mỗi lần fail parse; memory leak chỉ xuất hiện ở nhánh input thiếu trường cuối cùng.
Một test dùng AddressSanitizer phát hiện heap-use-after-free khi parse chuỗi dài, nhưng đường lỗi không xuất hiện ở test input bình thường và không được kiểm tra trong CI release.
Một bộ test so sánh output hợp lệ nhưng không kiểm tra malloc có thể trả null ở các bước khác nhau; bug chỉ xuất hiện khi production bị giới hạn memory.
Một đội dùng Valgrind để tìm leak nhưng thư viện vẫn giữ cache toàn cục đến lúc process thoát; báo cáo có các vùng reachable cần được phân biệt với leak tăng qua vòng chạy.
Một chương trình chạy có kết quả sai dưới compiler optimization cao nhưng đúng khi bật debug; nhóm nghi ngờ undefined behavior do aliasing hoặc lifetime thay vì lỗi số học thuần.
Một test fuzz gửi packet với count rất lớn làm thời gian cấp phát kéo dài và có lúc crash; pipeline hiện không giới hạn kích thước hay kiểm tra overflow trước cấp phát.
Một hệ thống ghi snapshot binary của struct ra disk và đọc lại sau khi nâng phiên bản; thay đổi layout và padding khiến con trỏ trong dữ liệu được diễn giải thành địa chỉ không còn hợp lệ.
Một ứng dụng đọc file memory-mapped và lưu view vào vùng đó, nhưng việc đóng mapping khi thay file khiến màn hình khác đọc vào địa chỉ không còn được ánh xạ.
Một API C được gọi từ Python qua FFI trả pointer vào buffer C, nhưng binding Python giữ view sau khi thư viện đã free buffer, tạo lỗi khó tái hiện ở lần thu gom sau.
Một SDK C truyền string callback tới mã plugin, plugin giữ pointer cho xử lý bất đồng bộ dù hợp đồng chỉ bảo đảm sống trong thời gian callback.
Một parser sử dụng macro để truy cập field của packet theo offset cố định, nhưng kiểm tra biên nằm ở caller không bắt buộc; một đường gọi mới bỏ qua kiểm tra và đọc ngoài buffer.
Một chương trình có nhiều nhánh free trong switch của state machine, nhưng trạng thái chuyển sau cleanup không được cập nhật; cùng event lặp lại giải phóng cùng resource lần nữa.
Một module tạo chuỗi thông báo lỗi ở heap khi API thất bại, nhưng caller chỉ free thông báo ở trường hợp thành công; lượng lỗi cao làm rò bộ nhớ nhanh hơn bình thường.
Một driver nhúng có heap nhỏ và fragmentation tăng sau nhiều chu kỳ cấp phát block kích thước khác nhau; tổng bộ nhớ free còn cao nhưng yêu cầu block lớn vẫn thất bại.
Một ứng dụng xử lý tệp được chia thành nhiều chunk và tái sử dụng một buffer, nhưng worker được giao pointer tới chunk trước và vẫn xử lý khi buffer đã nhận chunk tiếp theo.
Một thư viện đọc cấu trúc có version từ network và cấp phát từng trường tùy cờ; khi version lạ xuất hiện, nhánh rollback không biết những field nào đã được khởi tạo.
Một hệ thống có API lấy và trả buffer từ pool, nhưng caller giữ buffer quá lâu trong một queue chậm; lượng buffer đang mượn tăng và hệ thống báo hết pool dù không bị leak thực sự.
Một chương trình giữ pointer tới phần tử của vector C tự triển khai, rồi xóa phần tử giữa bằng cách dời các phần tử; pointer không trỏ tới object logic ban đầu dù vẫn nằm trong vùng cấp phát.
Một API cho phép caller mượn buffer tạm chỉ đến khi lần gọi API tiếp theo, nhưng caller giữ pointer qua nhiều bước tính toán; dữ liệu thay đổi hợp lệ theo API nhưng ứng dụng tưởng bị corruption.
Một bộ giải mã có đường lỗi trả mã trạng thái nhưng đã ghi một phần vào buffer output; caller tiếp tục dùng buffer vì số byte ghi khác không và đưa dữ liệu chưa xác thực vào hệ thống.
Một thư viện cấp bộ nhớ cho bảng tra cứu rồi truyền quyền sở hữu sang object mới; bước cuối phát sinh lỗi làm object bị destroy đồng thời nhánh cha vẫn free bảng vì flag chuyển quyền chưa cập nhật.
Một routine đóng nhiều tài nguyên theo thứ tự tùy ý khi shutdown, nhưng callback của thiết bị vẫn cần metadata trong object đã bị free; lỗi xảy ra rất hiếm khi tín hiệu shutdown trùng với một sự kiện I/O.
Một đội chuẩn hóa API C dùng pair pointer/length và quy ước ownership, nhưng các hàm cũ trả pointer không kèm length và yêu cầu caller tự suy đoán từ dữ liệu binary.
Một thư viện cung cấp hàm tạo object và hàm destroy nhưng API không mô tả trạng thái sau khi tạo thất bại một phần; các tích hợp khác nhau tự triển khai cleanup rồi xảy ra double free.
