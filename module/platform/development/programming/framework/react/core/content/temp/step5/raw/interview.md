Một nhóm mới học React đang nối chuỗi HTML bằng tay thay vì viết JSX, bạn giải thích vai trò của JSX trong khai báo giao diện và sự khác biệt với việc thao tác DOM trực tiếp như thế nào?
Một component hiển thị hồ sơ cần đưa tên người dùng và biểu thức tính điểm vào JSX, bạn xác định cách nhúng giá trị JavaScript mà không trộn logic trình bày với dữ liệu ra sao?
Một developer truyền thuộc tính class và for theo cú pháp HTML thông thường vào JSX rồi gặp cảnh báo, bạn giải thích quy tắc đặt tên thuộc tính và ánh xạ sang DOM như thế nào?
Một component trả về hai phần tử JSX ngang hàng nhưng không có phần tử bao, bạn mô tả cách sử dụng fragment và tác động của nó lên cấu trúc DOM ra sao?
Một nhóm muốn render danh sách nút từ dữ liệu nhưng viết vòng lặp trực tiếp bên trong dấu ngoặc JSX; bạn hướng dẫn cách tách biểu thức tạo phần tử khỏi khai báo giao diện như thế nào?
Một biểu thức điều kiện trong JSX vô tình hiển thị số 0 trên màn hình khi mảng rỗng, bạn phân tích cơ chế render giá trị biểu thức và cách diễn đạt điều kiện rõ ràng ra sao?
Một component hiển thị lời nhắn có chứa ký tự HTML do người dùng nhập, bạn giải thích cơ chế React xử lý nội dung văn bản và rủi ro khi cố chèn HTML thô như thế nào?
Một form chứa thuộc tính style nhận giá trị chuỗi CSS thay vì đối tượng, bạn phân biệt cách truyền inline style trong JSX và cách quản lý style tái sử dụng ra sao?
Một đoạn JSX có tag viết bằng chữ thường trùng với tên component do developer tự tạo, bạn giải thích quy tắc React phân biệt phần tử DOM và component tự định nghĩa như thế nào?
Một component cần dựng một ô bảng tùy thuộc loại bản ghi nhưng dùng nhiều nhánh return xen trong markup, bạn tổ chức logic điều kiện và giữ cấu trúc JSX dễ đọc như thế nào?
Một nhóm lạm dụng biểu thức lồng nhau trong JSX để xử lý quyền truy cập và định dạng giá, bạn quyết định phần nào nên chuyển thành biến hoặc component con như thế nào?
Một component hiển thị ngày và số tiền trên trình duyệt ở các locale khác nhau, bạn xác định đâu là trách nhiệm của dữ liệu và đâu là công việc định dạng trước khi render JSX như thế nào?
Một ứng dụng cần đặt thuộc tính aria-label và data-testid cho nút tùy biến, bạn giải thích cách chuyển tiếp thuộc tính đến phần tử DOM thực sự và tránh làm mất khả năng truy cập ra sao?
Một developer dùng dấu ngoặc nhọn để truyền object cấu hình trực tiếp vào props nhưng component nhận tham chiếu mới mỗi lần render, bạn phân tích khi nào điều này có ý nghĩa với tối ưu hóa như thế nào?
Một phần tử JSX hiển thị icon tùy theo trạng thái, nhưng nhánh lỗi trả chuỗi rỗng còn nhánh khác trả null; bạn xác định cách biểu diễn không render gì và kiểm tra hành vi như thế nào?
Một template hiển thị ảnh từ dữ liệu API nhưng thiếu văn bản thay thế và kích thước, bạn tổ chức props của component Image để vừa đúng JSX vừa đáp ứng UX như thế nào?
Một developer tạo nhiều React element rồi cho rằng mỗi element là một DOM node đã được tạo, bạn giải thích sự khác nhau giữa mô tả element và kết quả render thực tế như thế nào?
Một màn hình hiển thị nhiều thông báo với các cấp độ khác nhau nhưng JSX của từng thông báo bị sao chép khắp nơi, bạn tìm ranh giới component chung có thể tái sử dụng như thế nào?
Một nhóm muốn kiểm thử logic chọn nội dung trong JSX nhưng phần điều kiện phụ thuộc nhiều API khác nhau, bạn đề xuất tách dữ liệu dẫn xuất và component trình bày như thế nào?
Một ứng dụng có layout với vùng header, sidebar và nội dung thay đổi theo trang, bạn dùng composition và props.children để tổ chức component không phụ thuộc từng trang như thế nào?
Một component Card nhận tiêu đề, hành động và nội dung tùy biến, bạn cân nhắc truyền chuỗi, React element hay children để giữ API linh hoạt nhưng dễ hiểu ra sao?
Một component ProductRow tự gọi API chỉ để lấy tên sản phẩm dù component cha đã có dữ liệu, bạn phân định quyền lấy dữ liệu và luồng props giữa cha với con như thế nào?
Một developer sửa trực tiếp thuộc tính của object nhận qua props để cập nhật giao diện, bạn giải thích vì sao props cần được đối xử như dữ liệu chỉ đọc như thế nào?
Một component Avatar nhận URL và kích thước nhưng có thể dùng ở nhiều nơi, bạn thiết kế default values và các trường hợp đầu vào thiếu sao cho giao diện ổn định như thế nào?
Một trang danh sách truyền hai mươi props qua nhiều lớp component chỉ để đến một nút ở cuối cây, bạn đánh giá khi nào composition hoặc context phù hợp hơn như thế nào?
Một nhóm đặt tên props theo cấu trúc của API response bên ngoài, khiến thay API làm hỏng nhiều component hiển thị, bạn thiết kế ranh giới chuyển đổi dữ liệu ở đâu như thế nào?
Một component Button vừa nhận onClick từ cha vừa tự quyết định business action theo tên nút, bạn tổ chức callback props để giữ tính tái sử dụng và trách nhiệm của cha như thế nào?
Một component nhận callback mới trong mỗi lần render của cha, làm tối ưu memo không hiệu quả, bạn phân biệt vấn đề đúng chức năng và vấn đề hiệu năng cần đo như thế nào?
Một danh sách có component Row dùng chung nhưng mỗi loại mục có hành động khác nhau, bạn chọn cách truyền dữ liệu và callback mà không tạo các nhánh điều kiện khó mở rộng như thế nào?
Một component Modal do cha kiểm soát mở đóng nhưng tự giữ thêm trạng thái isOpen nội bộ, khiến hai trạng thái lệch nhau, bạn xác định nguồn sự thật duy nhất như thế nào?
Một ứng dụng dùng nhiều component Label có cùng kiểu hiển thị nhưng khác ngữ nghĩa HTML, bạn xác định lúc nào nên dùng composition và lúc nào nên tách thành component có trách nhiệm riêng ra sao?
Một developer gọi component như hàm thông thường thay vì khai báo phần tử JSX, khiến hooks hoặc lifecycle hoạt động khó dự đoán, bạn giải thích ranh giới thực thi component trong React như thế nào?
Một component hiển thị dữ liệu tài khoản với cả phần công khai và phần quản trị, bạn thiết kế contract props để tránh vô tình render thông tin nhạy cảm ở màn hình khác ra sao?
Một nhóm tái sử dụng component Input với thuộc tính disabled, required và error nhưng quên truyền một số thuộc tính xuống input thực, bạn xác định cách kiểm tra hợp đồng component ra sao?
Một component nhận object options và dùng nó để định nghĩa cấu hình mặc định bằng cách mutation, khiến các instance ảnh hưởng lẫn nhau, bạn đánh giá cách khởi tạo dữ liệu riêng như thế nào?
Một trang dùng component con để điều chỉnh dữ liệu cha, nhưng component con được truyền cả đối tượng state và setter tổng quát, bạn thiết kế callback có ý nghĩa nghiệp vụ để giảm ghép chặt ra sao?
Một nhóm muốn tách một component rất dài thành nhiều component nhỏ, bạn căn cứ vào quyền sở hữu state, tính độc lập và khả năng thử nghiệm để chọn ranh giới như thế nào?
Một component bên dưới cần hiển thị tổng từ dữ liệu cha nhưng tự sao chép tổng vào state riêng, bạn giải thích sự khác biệt giữa derived data và state cần lưu như thế nào?
Một developer lưu JSX element vào biến toàn cục để tái sử dụng giữa các request dữ liệu khác nhau, bạn đánh giá cách tái dựng element từ props và các rủi ro tham chiếu cũ như thế nào?
Một trang có ba biểu đồ đọc cùng bộ lọc nhưng mỗi biểu đồ tự xử lý định dạng filter theo cách riêng, bạn tổ chức props và component composition để tránh lệch dữ liệu như thế nào?
Một nhóm dùng Context cho mọi giá trị nhỏ và truyền state của toàn app xuống mọi màn hình, bạn phân tích chi phí thay đổi và cách xác định phạm vi chia sẻ hợp lý như thế nào?
Một ứng dụng có hai component cùng tên nhưng khác module được import nhầm làm giao diện thay đổi không có lỗi compile, bạn đặt quy tắc export/import và tổ chức thư mục component như thế nào?
Một component được thiết kế để nhận bất kỳ children nhưng sau đó cần thực thi hàm của child, bạn đánh giá ranh giới quyền kiểm soát giữa parent và child như thế nào?
Một nhóm bọc mọi phần tử DOM thành một component riêng chỉ để tránh JSX lặp, bạn đánh giá chi phí trừu tượng so với tính nhất quán và nhu cầu tái sử dụng ra sao?
Một màn hình có trạng thái danh sách trống, đang tải, có lỗi và có dữ liệu, bạn thiết kế các component con và props sao cho không thể hiển thị trạng thái mâu thuẫn như thế nào?
Một developer cho rằng gọi setState sẽ lập tức thay đổi biến state trong chính event handler hiện tại, bạn giải thích mô hình snapshot của state theo từng lần render như thế nào?
Một nút tăng số lượng gọi setCount với count hiện tại ba lần liên tiếp nhưng kết quả chỉ tăng một, bạn phân tích batching và cách dùng updater function trong trường hợp này ra sao?
Một component có state là mảng sản phẩm và sửa trực tiếp phần tử trong mảng rồi truyền lại cùng mảng, bạn giải thích vai trò danh tính tham chiếu trong phát hiện thay đổi như thế nào?
Một màn hình chỉnh sửa user có state object nhiều thuộc tính, nhưng khi sửa email lại mất tên người dùng, bạn xác định cách cập nhật một phần object bất biến trong useState như thế nào?
Một nhóm lưu dữ liệu giỏ hàng trong state của từng item, khiến tổng giỏ không đồng bộ, bạn xác định state nên được nâng lên cha chung gần nhất theo tiêu chí nào?
Một component giữ state con nhưng cần đặt lại toàn bộ khi người dùng chọn một tài khoản khác, bạn thiết kế vị trí component và key để điều khiển reset như thế nào?
Một người dùng chuyển giữa hai tab nhưng muốn giữ nội dung form đang nhập ở mỗi tab, bạn giải thích mối liên hệ giữa vị trí component trong cây và việc state được giữ ra sao?
Một app có hai biến state luôn thay đổi cùng nhau và đôi lúc lệch vì nhiều setter riêng, bạn đánh giá thời điểm gộp state hoặc chuyển sang reducer như thế nào?
Một form có hai input giá trị liên quan nhưng developer dùng biến JavaScript cục bộ thay cho state, khiến nhập liệu không cập nhật UI, bạn giải thích vòng render và state cần lưu ra sao?
Một màn hình đổi loại sản phẩm làm props thay đổi nhưng state khởi tạo từ props không đổi theo, bạn xác định liệu cần derive giá trị khi render hay đặt lại component như thế nào?
Một developer tạo state lưu tổng số item từ danh sách, rồi dùng effect đồng bộ mỗi khi danh sách thay đổi, bạn đánh giá có thể tính trực tiếp giá trị dẫn xuất trong render như thế nào?
Một ứng dụng có nút gửi dữ liệu và người dùng nhấn liên tục khi mạng chậm, bạn thiết kế state pending và hành vi vô hiệu hóa tương tác để tránh gửi trùng như thế nào?
Một màn hình nhận response cũ sau khi người dùng thay bộ lọc, và kết quả cũ ghi đè kết quả mới, bạn thiết kế kiểm soát thứ tự cập nhật state theo request như thế nào?
Một component lưu selectedId nhưng khi danh sách sản phẩm bị tải lại ID đó không còn tồn tại, bạn xác định cách tính selection hợp lệ từ dữ liệu mới như thế nào?
Một form có trạng thái dirty, touched, valid và submitting nhưng được lưu trong một cờ isReady, bạn mô hình hóa các trạng thái cần thiết để tránh hành vi mâu thuẫn như thế nào?
Một ứng dụng dùng useReducer cho luồng nhiều bước nhưng action được đặt tên theo setter của UI, bạn thiết kế action theo sự kiện nghiệp vụ để việc cập nhật dễ kiểm soát ra sao?
Một reducer thực hiện thay đổi một mảng ngoài phạm vi state rồi trả về mảng cũ, bạn giải thích yêu cầu thuần khiết và cập nhật bất biến của reducer như thế nào?
Một state ban đầu phải tính từ dữ liệu tĩnh lớn và hàm khởi tạo đang chạy sau mỗi lần render, bạn đánh giá lazy initializer của useState và cách đo hiệu quả như thế nào?
Một component gọi hook bên trong if phụ thuộc props nên đôi lúc số hook khác nhau giữa các lần render, bạn giải thích Rules of Hooks và cách tổ chức luồng điều kiện hợp lệ ra sao?
Một nhóm gọi useState từ hàm trợ giúp bình thường nằm ngoài component, bạn làm rõ ranh giới hooks được gọi và cách chuyển logic thành custom hook như thế nào?
Một handler đọc state rồi đặt timeout, nhưng sau vài giây callback vẫn nhìn giá trị từ render cũ, bạn phân tích stale closure và giải pháp tùy mục tiêu nghiệp vụ như thế nào?
Một danh sách bình chọn có nút tăng điểm sử dụng giá trị state bị chụp trước khi request hoàn tất, khiến cập nhật đồng thời bị mất, bạn chọn cách cập nhật an toàn thế nào?
Một form dùng hai state cho họ và tên rồi gộp thành fullName ở mỗi render, bạn đánh giá liệu fullName có cần được lưu tiếp vào state hay không như thế nào?
Một component có state biểu thị đang chọn màu nhưng màu đang chọn còn được suy ra từ URL, bạn tổ chức nguồn dữ liệu để tránh hai nguồn sự thật ra sao?
Một nút đóng dialog cần chạy callback rồi đặt state, nhưng callback của cha có thể unmount component ngay, bạn thiết kế thứ tự xử lý và quyền sở hữu thao tác như thế nào?
Một nhóm tạo event handler bằng cách gọi luôn hàm xóa item trong JSX khiến item bị xóa ngay lúc render, bạn giải thích khác biệt giữa truyền hàm và gọi hàm ra sao?
Một component có nút nằm trong vùng click của thẻ cha, khiến bấm nút đồng thời kích hoạt chọn thẻ, bạn giải thích event bubbling và khi nào cần stopPropagation như thế nào?
Một form gửi dữ liệu qua button nhưng browser tự tải lại trang, bạn phân tích hành vi mặc định của submit và vị trí cần preventDefault như thế nào?
Một nút bấm cần dùng sự kiện bàn phím ngoài click để người dùng sử dụng được, bạn chọn phần tử semantic và kiểm thử khả năng truy cập thay vì tự giả lập button như thế nào?
Một handler cần biết ID sản phẩm từ một item trong danh sách nhưng developer sử dụng biến vòng lặp sai, bạn xác định cách truyền tham số cho callback và quản lý closure như thế nào?
Một màn hình có nhiều thao tác liên tục, người dùng nhấn nút một lần nhưng thấy state chỉ cập nhật vào render tiếp theo, bạn mô tả thời điểm React gom và xử lý state updates ra sao?
Một ứng dụng cần cập nhật state sau khi nhận dữ liệu từ WebSocket, nhưng handler cũ giữ tham chiếu tới danh sách ban đầu, bạn thiết kế cập nhật dựa trên previous state như thế nào?
Một sự kiện click làm thay đổi state của hai component cha con và developer giả định có hai lượt render riêng ngay lập tức, bạn giải thích batching và cách quan sát kết quả cuối như thế nào?
Một form có ô nhập liệu được điều khiển bằng state nhưng người dùng không thể gõ, bạn kiểm tra value prop và onChange để tìm vòng phản hồi bị thiếu như thế nào?
Một component chuyển input từ uncontrolled sang controlled khi API trả về dữ liệu, gây cảnh báo, bạn xác định giá trị khởi tạo và chiến lược quản lý input nhất quán như thế nào?
Một biểu mẫu dài dùng defaultValue nhưng nhóm lại muốn sửa dữ liệu từ bên ngoài và thấy input không đổi, bạn so sánh controlled và uncontrolled input theo yêu cầu như thế nào?
Một component dùng onChange để vừa cập nhật text vừa validate bằng request mạng mỗi ký tự, bạn thiết kế nhịp cập nhật và giới hạn tác dụng phụ như thế nào?
Một nhóm muốn xóa giá trị input bằng cách sửa trực tiếp DOM value qua querySelector dù input controlled, bạn giải thích nguồn sự thật và chiến lược reset như thế nào?
Một danh sách checkbox cần chọn tất cả, nhưng từng checkbox giữ state riêng khiến thao tác chọn tất cả không cập nhật đầy đủ, bạn xác định nơi đặt state và callback như thế nào?
Một ứng dụng gắn nhiều handler toàn cục lên window khi người dùng mở popup, nhưng đóng popup không gỡ handler, bạn xác định nguồn leak và nơi quản lý vòng đời như thế nào?
Một handler cần chạy nhiều bước bất đồng bộ khi người dùng bấm Lưu nhưng button vẫn có thể được bấm trong lúc xử lý, bạn tổ chức state thao tác và xử lý lỗi như thế nào?
Một thành phần con gọi callback với dữ liệu nhập không hợp lệ, và cha vẫn lưu vào API vì coi callback luôn hợp lệ, bạn xác định ranh giới kiểm tra dữ liệu giữa input và business action như thế nào?
Một màn hình có các nút tăng giảm số lượng nhưng số lượng phải nằm trong khoảng 0 đến tồn kho, bạn tổ chức logic update sao cho mọi đường sự kiện đều tuân thủ quy tắc như thế nào?
Một component thực hiện nhiều setter liên tiếp để reset form nhưng một effect phụ thuộc các trường bị chạy nhiều hơn dự kiến, bạn đánh giá cách gộp trạng thái và tránh effect dư thừa ra sao?
Một UI có nút undo thao tác vừa làm, nhưng state chỉ giữ giá trị hiện tại không có lịch sử, bạn thiết kế cấu trúc state hoặc reducer để phục hồi có kiểm soát như thế nào?
Một nhóm dùng state lưu cả kết quả tính toán từ API và những dữ liệu đầu vào cần để tính lại kết quả, nhưng hai bản thường lệch nhau, bạn quyết định dữ liệu nào thực sự cần lưu như thế nào?
Một nút điều hướng lấy dữ liệu từ React state nhưng browser Back đổi URL mà state không cập nhật, bạn xác định giới hạn của local state và khi nào phải đồng bộ với hệ thống bên ngoài như thế nào?
Một nhóm nghĩ React sẽ giữ state theo tên biến khi di chuyển component sang vị trí khác trong cây, bạn giải thích danh tính thành phần phụ thuộc vị trí, loại và key như thế nào?
Một ứng dụng render hai Counter cùng loại ở hai vị trí khác nhau và muốn mỗi Counter nhớ số riêng, bạn xác định phạm vi state giữa các instance như thế nào?
Một component được bọc bởi điều kiện hiển thị, mỗi lần đổi điều kiện form lại mất dữ liệu, bạn phân tích thời điểm React unmount và tạo lại subtree như thế nào?
Một danh sách công việc dùng index làm key rồi sắp xếp lại, khiến nội dung input và checkbox chuyển nhầm item, bạn giải thích nguyên nhân và tiêu chí chọn key ổn định ra sao?
Một developer tạo key bằng Math.random mỗi lần render, khiến mọi item mount lại và mất focus, bạn giải thích ảnh hưởng của key đến quá trình đối chiếu cây như thế nào?
Một nhóm đặt key vào phần tử bên trong component Item thay vì phần tử được tạo trực tiếp từ map, bạn mô tả vị trí key cần có trong danh sách và cách kiểm chứng ra sao?
Một danh sách có hai item cùng ID do dữ liệu nguồn lỗi nhưng dùng ID đó làm key, bạn xác định cơ chế phát hiện dữ liệu trùng và tác động không mong muốn lên state như thế nào?
Một trang wizard thay đổi step nhưng muốn giữ draft input ở bước trước, bạn cân nhắc nâng state, duy trì subtree hay lưu draft riêng như thế nào?
Một ứng dụng chuyển từ tài khoản A sang B bằng thay props của ProfileForm nhưng form vẫn hiển thị draft của A, bạn thiết kế key hoặc luồng reset để bảo vệ dữ liệu như thế nào?
Một UI có hai chế độ chỉnh sửa và xem trước với component Input giống nhau ở cùng vị trí, nhưng chỉ một chế độ cần giữ nội dung, bạn tổ chức danh tính component như thế nào?
Một nhóm chuyển component sang một wrapper mới để thêm animation rồi gặp vấn đề state bị đặt lại, bạn phân tích thay đổi cấu trúc cây và ranh giới cần giữ như thế nào?
Một màn hình có hai bảng cùng key cho dòng dữ liệu nhưng ở hai danh sách riêng, bạn giải thích phạm vi duy nhất của key trong các sibling như thế nào?
Một developer thêm key để ép chạy lại effect khi bộ lọc đổi, nhưng đồng thời làm mất state khác của component, bạn đánh giá các cách đồng bộ dữ liệu không cần remount như thế nào?
Một danh sách có thể đổi thứ tự item bằng kéo thả và chứa input chưa lưu, bạn xác định chiến lược key và giữ state theo thực thể khi reorder như thế nào?
Một ứng dụng dùng nhiều tab, mỗi tab render cùng component Chart với nguồn dữ liệu khác, nhưng muốn reset zoom khi đổi tab; bạn sử dụng identity hoặc key để đạt quy tắc này như thế nào?
Một component cần lưu trạng thái nhập liệu theo từng bản ghi nhưng dữ liệu danh sách được lọc khiến component unmount, bạn xác định nơi lưu draft độc lập với trạng thái hiển thị như thế nào?
Một nhóm muốn animation xuất hiện mỗi khi thông báo đổi nội dung và thử thay key của toàn bộ ứng dụng, bạn chọn ranh giới reset hẹp hơn như thế nào?
Một component có logic mở rộng/collapse cho hàng dữ liệu, nhưng key dùng tên hiển thị có thể đổi, khiến trạng thái collapse bị mất; bạn chọn khóa nhận dạng nào là phù hợp?
Một ứng dụng thay đổi thứ tự props nhưng component cùng loại vẫn giữ state, bạn giải thích vì sao props mới không nhất thiết tạo instance mới như thế nào?
Một danh sách phân trang dùng key chỉ theo vị trí trong trang, khi chuyển trang state checkbox vẫn gắn sai bản ghi, bạn xác định cách ràng buộc UI state với ID dữ liệu như thế nào?
Một lập trình viên gọi fetch trong thân component khiến mỗi lần render lại phát request, bạn giải thích yêu cầu render thuần khiết và vị trí đồng bộ dữ liệu thích hợp như thế nào?
Một component cập nhật localStorage trực tiếp trong quá trình render và bị ghi hai lần khi kiểm thử StrictMode, bạn phân tích side effect trong render và hướng sửa như thế nào?
Một màn hình hiển thị tổng tiền từ props nhưng developer lưu tổng vào state bằng effect, khiến giao diện có một render chứa dữ liệu cũ, bạn đánh giá việc bỏ effect và tính trực tiếp như thế nào?
Một nhóm dùng effect để chạy hành động thanh toán khi một cờ state chuyển true, khiến refresh hoặc remount có thể kích hoạt lại, bạn quyết định hành động nào nên nằm trong event handler như thế nào?
Một component cần đăng ký sự kiện resize của window để cập nhật layout, bạn tổ chức setup và cleanup của useEffect sao cho không tích lũy listener như thế nào?
Một widget hiển thị vị trí con trỏ từ subscription bên ngoài, nhưng effect không hủy subscription khi widget bị tháo, bạn thiết kế điều kiện cleanup và kiểm thử vòng đời như thế nào?
Một ứng dụng dùng effect tạo kết nối WebSocket theo roomId, nhưng roomId đổi mà kết nối cũ vẫn nhận dữ liệu, bạn chọn dependency và cleanup như thế nào?
Một useEffect thiếu dependency là userId dù callback có đọc userId, khiến chuyển tài khoản vẫn gọi API theo tài khoản cũ, bạn phân tích stale closure và quy tắc dependency ra sao?
Một developer cố bỏ dependency khỏi effect chỉ để tránh request lặp, bạn xác định cách chỉnh kiến trúc effect hoặc ổn định giá trị thay vì bỏ qua cảnh báo như thế nào?
Một effect phụ thuộc object options được tạo mới trong mỗi render, khiến kết nối mạng liên tục disconnect/reconnect, bạn xác định cách làm dependency ổn định mà không che đi thay đổi thực như thế nào?
Một component trong StrictMode ở môi trường phát triển thấy effect chạy setup rồi cleanup rồi setup lại, bạn giải thích phép kiểm tính đối xứng của setup và cleanup như thế nào?
Một effect kích hoạt API ghi dữ liệu hai lần trong development khi mount, bạn phân tích vì sao dùng effect cho một hành động nghiệp vụ một lần có thể không phù hợp như thế nào?
Một trang hiển thị báo cáo gọi API khi filter thay đổi, nhưng response của filter trước đến muộn và ghi đè dữ liệu mới, bạn tổ chức kiểm tra tính còn hiệu lực của response trong cleanup như thế nào?
Một form tự động lưu nháp qua effect mỗi khi text thay đổi nhưng gây quá nhiều request, bạn thiết kế debounce, hủy timer và tính nhất quán của dữ liệu như thế nào?
Một component dùng setInterval trong effect để cập nhật đồng hồ nhưng không cleanup, khiến sau mỗi lần mở màn đồng hồ chạy nhanh hơn, bạn xác định điểm dừng interval thế nào?
Một hiệu ứng đồng bộ tab title theo tên tài liệu chạy sau render, nhưng trang khác vẫn còn title cũ khi rời đi, bạn quyết định có cần cleanup hay bên sở hữu title như thế nào?
Một component gọi effect để đặt focus input sau khi hiện form, nhưng focus bị giật khi thêm animation, bạn cân nhắc callback ref và thời điểm commit như thế nào?
Một chart bên thứ ba nhận phần tử DOM và đối tượng cấu hình, nhưng mỗi lần React render đều tạo chart instance mới, bạn quản lý effect, ref và lifecycle của chart như thế nào?
Một component đo kích thước DOM trong effect nhưng người dùng thấy một frame hiển thị vị trí sai trước khi hiệu chỉnh, bạn đánh giá khi nào cần useLayoutEffect như thế nào?
Một developer lạm dụng useLayoutEffect để tải dữ liệu mạng và xử lý nặng, khiến paint bị chậm, bạn phân biệt công việc cần đồng bộ trước paint với công việc thông thường như thế nào?
Một ứng dụng muốn đăng ký keyboard shortcut toàn cục khi dialog mở, nhưng handler luôn đọc giá trị form cũ, bạn phân tích stale closure và cách giữ logic sự kiện cập nhật như thế nào?
Một effect phụ thuộc hàm callback khai báo trong component và chạy lại mỗi render, bạn đánh giá liệu callback có nên chuyển vào effect hay được ổn định theo dependency như thế nào?
Một nhóm dùng effect để cập nhật state B mỗi khi state A đổi mặc dù B chỉ là công thức từ A, bạn phân tích chuỗi render thừa và cách bỏ trạng thái dư ra sao?
Một ứng dụng nhận notification từ service worker khi tab đang mở, nhưng service worker có thể gửi sự kiện sau khi component unmount, bạn thiết kế đăng ký và giới hạn cập nhật state như thế nào?
Một widget bị mount/unmount liên tục khi tab thay đổi, nhưng SDK analytics không được phép khởi tạo một lần mỗi widget, bạn xác định lớp sở hữu kết nối ngoài và vòng đời dùng chung như thế nào?
Một effect mở kết nối với thiết bị qua Bluetooth và cần đóng khi thiết bị ID đổi, bạn thiết kế cleanup bảo đảm không đóng nhầm kết nối mới như thế nào?
Một nhóm đặt nhiều mục tiêu độc lập vào một useEffect duy nhất, khiến đổi theme cũng làm hủy kết nối chat, bạn xác định cách tách effect theo từng quá trình đồng bộ như thế nào?
Một effect vừa thêm event listener, vừa đặt timer và bắt đầu request, nhưng cleanup chỉ dọn timer, bạn lập cách kiểm tra tài nguyên đã được giải phóng đầy đủ như thế nào?
Một ứng dụng sử dụng event emitter của thư viện cũ không hỗ trợ unsubscribe theo cùng callback, bạn thiết kế adapter để giữ đăng ký và cleanup chính xác như thế nào?
Một component muốn lấy dữ liệu từ external store thay đổi ngoài React, nhưng chỉ đọc biến global trong render mà không có subscription, bạn giải thích yêu cầu thông báo thay đổi và hook phù hợp như thế nào?
Một custom hook đọc trạng thái kết nối mạng từ external store và cần render đúng trên server và browser, bạn cân nhắc snapshot nhất quán và điều kiện subscribe như thế nào?
Một ứng dụng báo lỗi effect update liên tục vì effect setState rồi chính state đó lại là dependency, bạn phân tích vòng phản hồi và tiêu chí bỏ hoặc tách effect như thế nào?
Một nhóm muốn tạo hook useOnlineStatus dùng chung cho nhiều component, bạn thiết kế API dữ liệu, cơ chế subscription và cleanup sao cho từng component không phải quản lý listener như thế nào?
Một effect sử dụng props token để đồng bộ SDK nhưng token thay đổi khi refresh, bạn xác định cách đóng phiên cũ, cấp phiên mới và tránh sự kiện đến muộn như thế nào?
Một component ẩn bằng CSS nhưng vẫn mount và vẫn chạy effect kết nối, nhóm muốn tiết kiệm tài nguyên; bạn phân biệt ẩn hiển thị với unmount và chủ động dừng đồng bộ như thế nào?
Một trang kiểm thử effect thấy cleanup chỉ chạy khi xóa component, nhưng thực tế dependency đổi cũng kích hoạt cleanup, bạn mô tả thứ tự cleanup/setup qua các render như thế nào?
Một nhóm cố sử dụng ref để né khai báo dependency của effect, khiến dữ liệu sync đôi lúc không đổi dù props mới, bạn xác định khi nào ref là giải pháp đúng và khi nào che lỗi như thế nào?
Một ứng dụng có bản đồ do thư viện ngoài tự vẽ, nhưng React cũng cố cập nhật trực tiếp các node con của bản đồ, bạn xác định ranh giới quyền sở hữu DOM để tránh xung đột như thế nào?
Một component muốn giữ tham chiếu đến DOM input để focus khi người dùng bấm nút, bạn sử dụng ref và thời điểm ref có giá trị theo vòng render như thế nào?
Một developer lưu số lần render vào useRef và tăng giá trị ngay trong render, bạn giải thích tính thuần khiết và thời điểm phù hợp để đọc hoặc ghi ref như thế nào?
Một component cần lưu ID timer giữa các lần render mà không muốn mỗi thay đổi timer gây render, bạn phân tích sự khác biệt useRef và useState trong trường hợp này như thế nào?
Một màn hình chat cần cuộn xuống cuối sau khi tin nhắn mới hiển thị, bạn xác định cách gắn ref và thời điểm đồng bộ vị trí cuộn với commit DOM như thế nào?
Một nhóm đọc ref.current ngay khi tạo JSX và thấy null, bạn giải thích thời điểm React gán DOM node vào ref như thế nào?
Một component Input tùy biến chứa phần tử input bên trong, nhưng cha cần gọi focus từ bên ngoài, bạn thiết kế API truyền ref hoặc hành vi imperative phù hợp như thế nào?
Một library expose toàn bộ DOM node của component làm consumer phụ thuộc cấu trúc markup nội bộ, bạn đánh giá cách giới hạn imperative handle để giữ khả năng thay đổi như thế nào?
Một danh sách động dùng một ref duy nhất cho mọi item, khiến ref cuối ghi đè item trước, bạn thiết kế cách quản lý refs theo ID item như thế nào?
Một widget dùng ref lưu giá trị API gần nhất để callback từ SDK đọc, nhưng state trên giao diện không cập nhật khi ref đổi, bạn giải thích mục đích và giới hạn của ref như thế nào?
Một developer sửa thuộc tính DOM bằng ref để đổi màu trong khi màu cũng được điều khiển bởi props, khiến lần render sau ghi đè màu đó, bạn xác định nguồn sự thật cho hiển thị như thế nào?
Một ứng dụng tích hợp trình phát video bên ngoài với ref đến phần tử video, bạn tổ chức event handlers, API play/pause và cleanup khi component bị hủy như thế nào?
Một custom hook lưu instance của thư viện animation trong ref, nhưng khi container DOM thay đổi hook vẫn dùng instance cũ, bạn thiết kế cách phát hiện và thay thế instance như thế nào?
Một component cần ghi nhớ giá trị trước đó cho mục đích chẩn đoán nhưng không muốn kích hoạt render chỉ vì lưu giá trị cũ, bạn xác định cách cập nhật ref vào giai đoạn phù hợp như thế nào?
Một form cần reset focus và scroll khi chuyển sang bước tiếp theo, bạn phân biệt những tác động thuộc event handler với những tác động cần đợi DOM commit như thế nào?
Một developer truyền ref trực tiếp đến function component không xử lý ref theo API React đang dùng, gây cảnh báo hoặc không nhận được DOM, bạn đánh giá hợp đồng ref phù hợp với phiên bản React như thế nào?
Một component cần biết kích thước thực của phần tử sau khi layout để định vị tooltip, bạn so sánh callback ref, đo DOM và observer khi kích thước thay đổi như thế nào?
Một hook trả về object ref và hàm focus nhưng consumer gọi focus trước khi component mount, bạn định nghĩa cách xử lý trạng thái ref chưa sẵn sàng như thế nào?
Một nhóm dùng ref để lưu danh sách sản phẩm thay cho state nhằm giảm render, khiến người dùng không thấy dữ liệu mới, bạn xác định dữ liệu nào phải là reactive state như thế nào?
Một component tích hợp canvas của thư viện đồ họa ngoài nhưng mỗi render lại làm mất nội dung canvas, bạn thiết kế ranh giới khởi tạo, cập nhật và hủy bằng effect và ref như thế nào?
Một ứng dụng nhận dữ liệu user tại component cha và truyền qua nhiều lớp con, nhóm muốn dùng Context; bạn xác định dữ liệu nào phù hợp đưa vào context và phạm vi Provider như thế nào?
Một component gọi useContext nhưng không thấy giá trị từ Provider vì Provider nằm trong subtree con của chính component đó, bạn giải thích quy tắc tìm provider theo cây như thế nào?
Một Context chứa cả theme và dữ liệu cập nhật mỗi giây, khiến nhiều component theme rebuild liên tục, bạn phân tích giải pháp tách context theo nhịp thay đổi như thế nào?
Một ứng dụng có hai khu vực cần hai giá trị theme khác nhau, bạn giải thích khả năng lồng provider và cách xác định giá trị nhận được của consumer như thế nào?
Một nhóm lưu một object chứa mọi state vào Context.Provider và tạo object mới mỗi lần render, bạn đánh giá tác động đến consumers và cách chia nhỏ dependency như thế nào?
Một custom hook useCart dựa trên context nhưng bị gọi ngoài provider nên trả undefined gây lỗi sâu trong component, bạn thiết kế hợp đồng lỗi và cách sử dụng rõ ràng ra sao?
Một ứng dụng có logic giỏ hàng gồm thêm, bớt, đổi số lượng và xóa, bạn quyết định khi nào useReducer giúp quản lý chuyển trạng thái tốt hơn nhiều useState như thế nào?
Một reducer xử lý action thêm sản phẩm nhưng vô tình mutation state cũ, khiến một số memoized child không render lại, bạn thiết kế invariant của reducer và phép thử như thế nào?
Một nhóm muốn lưu toàn bộ state của reducer vào localStorage ngay trong reducer, bạn đánh giá nguyên tắc reducer thuần khiết và nơi đặt đồng bộ với storage như thế nào?
Một custom hook thực hiện fetch, lưu cache và trả loading/error/data nhưng mỗi caller tạo nguồn cache riêng, bạn xác định mức chia sẻ dữ liệu và phạm vi hook như thế nào?
Một developer gọi custom hook trong callback được kích hoạt khi người dùng bấm nút, bạn giải thích vì sao custom hook vẫn phải tuân theo Rules of Hooks như thế nào?
Một nhóm dùng useMemo để bọc mọi phép cộng đơn giản, làm code rối mà không tăng hiệu năng, bạn xác định cách đo chi phí tính toán trước khi thêm memoization như thế nào?
Một component con được bọc memo nhưng cha luôn truyền một array mới dù dữ liệu không đổi, bạn phân tích cách so sánh props và lựa chọn tối ưu hiệu quả như thế nào?
Một handler được memo hóa với useCallback nhưng thiếu một biến được sử dụng, khiến thao tác xóa item dùng ID cũ, bạn phân tích dependency và stale closure như thế nào?
Một màn hình filter dữ liệu lớn chậm khi gõ, bạn phân biệt nút thắt tính toán, render và phản hồi input trước khi cân nhắc useMemo hoặc chia component như thế nào?
Một component thuần khiết nhận cùng props và state nhưng kết quả JSX khác do đọc Date.now trực tiếp trong render, bạn đánh giá tính có thể dự đoán của render và cách cung cấp thời gian như thế nào?
Một ứng dụng cập nhật state trong render khi thấy props thay đổi, rồi rơi vào vòng render vô hạn, bạn phân tích cách nhận biết và tránh mẫu cập nhật không cần thiết như thế nào?
Một nhóm dùng React.memo nhưng component vẫn render khi context mà nó đọc thay đổi, bạn giải thích các nguồn cập nhật khác ngoài props như thế nào?
Một ứng dụng có form lớn, nhưng mỗi lần gõ một input lại render toàn trang, bạn dùng React DevTools Profiler để phân tích vùng render và quyết định di chuyển state như thế nào?
Một developer đánh giá component chậm chỉ bằng số lần gọi hàm component trong StrictMode development, bạn phân biệt kiểm tra dev với thực thi production và phép đo thực tế như thế nào?
Một component dùng useId để liên kết label với input nhưng nhóm tạo ID bằng random trong render, gây khó kiểm tra kết xuất nhất quán, bạn xác định yêu cầu định danh cho accessibility như thế nào?
Một danh sách mục cần ID nghiệp vụ bền vững nhưng developer muốn dùng useId làm key, bạn giải thích sự khác biệt giữa ID hỗ trợ accessibility và khóa dữ liệu như thế nào?
Một component cần kiểm thử callback khi người dùng nhấn nút, nhưng test đang gọi trực tiếp handler thay vì tương tác UI, bạn xây phép thử từ góc nhìn người dùng như thế nào?
Một form có controlled input và validate khi submit, nhóm chỉ test trạng thái hợp lệ, bạn lập bộ câu hỏi kiểm thử các trường hợp nhập thiếu, sửa lỗi và submit lặp như thế nào?
Một component mở modal theo sự kiện và dùng effect để đăng ký phím Escape, bạn thiết kế kiểm thử mount, cleanup và đóng modal để phát hiện listener còn sót như thế nào?
Một ứng dụng có danh sách đổi thứ tự nhưng test chỉ so text cuối, bạn bổ sung phép kiểm giữ focus và state đúng item sau reorder như thế nào?
Một nhóm viết test snapshot toàn bộ trang và khó phát hiện lỗi state bị giữ từ tài khoản trước, bạn thiết kế kịch bản chuyển user và xác nhận reset state nào?
Một lỗi chỉ xuất hiện khi effect cleanup chạy rồi setup lại trong StrictMode, nhưng nhóm định tắt StrictMode để bỏ lỗi, bạn xác định bước điều tra tính đối xứng cần làm như thế nào?
Một widget có callback bất đồng bộ gọi setState sau khi unmount, bạn xây phép kiểm cancellation và không cập nhật màn hình đã bị hủy như thế nào?
Một nhóm kiểm tra hiệu năng bằng cách đếm toàn bộ render rồi coi mọi render là lỗi, bạn phân biệt chi phí render, commit DOM và trải nghiệm người dùng như thế nào?
Một form được chia thành nhiều component con, nhưng test tìm input bằng class CSS thay vì nhãn người dùng thấy, bạn lựa chọn cách truy vấn semantic và bảo đảm accessibility như thế nào?
Một ứng dụng có trạng thái chọn sản phẩm trong context và dữ liệu sản phẩm từ API, bạn xây ca test đảm bảo consumer cập nhật khi đổi sản phẩm nhưng không vô tình reset form như thế nào?
Một trang tìm kiếm dùng effect gọi API và có độ trễ mạng biến động, bạn thiết kế test chứng minh response cũ không ghi đè query mới như thế nào?
Một component button có props disabled nhưng event handler vẫn gọi callback từ wrapper cha, bạn tạo test tương tác chứng minh người dùng không kích hoạt thao tác bị cấm như thế nào?
Một nhóm cần bàn giao component library React cho đội khác, bạn xác định tài liệu về props, state ownership, event contracts, effect cleanup, refs và yêu cầu accessibility nên có như thế nào?
Một dự án React cỡ vừa có nhiều bug liên quan render lặp, stale closure và state reset sai, bạn tổ chức quy trình debug dựa trên cây component, state identity và effect dependency như thế nào?
Một ứng dụng cần áp dụng thay đổi lớn cho shared state nhưng các màn hình đang giữ nhiều bản sao cục bộ, bạn lập kế hoạch hợp nhất nguồn sự thật và kiểm tra hồi quy tương tác như thế nào?
Một nhóm dùng effect chỉ để gọi setter khác và dần tạo chuỗi năm render liên tiếp, bạn xác định cách vẽ dependency graph và phân loại state dẫn xuất để đơn giản hóa như thế nào?
Một ứng dụng tương tác với thư viện DOM bên ngoài và hay lỗi khi render lại, bạn xây ranh giới cập nhật dữ liệu, vòng đời effect, ref và quyền sở hữu DOM như thế nào?
Một sản phẩm dùng React phải hỗ trợ người dùng thao tác bàn phím và đọc màn hình, bạn thiết kế hợp đồng component, sự kiện và quản lý focus để tránh phụ thuộc xử lý thủ công như thế nào?
Một màn hình có nhiều thành phần UI cùng đọc state nhưng tần suất cập nhật khác nhau, bạn giải thích cách bố trí state gần nơi sử dụng nhất và lựa chọn context có chủ đích như thế nào?
Một đội đặt mục tiêu cải thiện hiệu năng trang React nhưng chưa có số liệu, bạn thiết kế phép đo render và thao tác thực tế trước sau khi thay đổi hooks hoặc memoization như thế nào?
Một app đang nâng cấp React và một số component phụ thuộc trực tiếp vào thứ tự chạy effect, bạn xác định các giả định vòng đời cần loại bỏ và bộ kiểm thử hành vi phải giữ như thế nào?
Một nhóm cần xác định tiêu chí hoàn thành cho màn CRUD React có form, danh sách và modal, bạn xây checklist về controlled state, danh tính item, hành vi event, effect cleanup và kiểm thử như thế nào?
