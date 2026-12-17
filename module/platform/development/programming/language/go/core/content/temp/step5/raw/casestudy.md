Một đội phát triển nâng bản Go cài trên máy nhưng module vẫn khai báo phiên bản ngôn ngữ cũ trong go.mod, khiến một cú pháp mới không được chấp nhận, bạn xác định mối liên hệ giữa phiên bản toolchain và ngữ nghĩa ngôn ngữ của module như thế nào?
Một ứng dụng Go chạy tốt trên laptop nhưng CI tải về phiên bản toolchain khác theo cấu hình module, bạn kiểm tra go directive, toolchain directive và chính sách chọn bộ công cụ ra sao?
Hai thành viên cùng cập nhật dependency Go nhưng file go.mod và go.sum thay đổi khác nhau dù cùng commit nguồn, bạn thiết kế quy trình quản lý phiên bản module và xác minh tính tái lập của build như thế nào?
Một dịch vụ Go dùng replace trong go.mod để thử thư viện nội bộ, nhưng khi release lại vô tình tham chiếu đường dẫn cục bộ của máy lập trình viên, bạn kiểm tra ranh giới môi trường và quy trình phát hành như thế nào?
Một workspace có nhiều Go module sử dụng go.work để phát triển đồng thời, nhưng bản build độc lập của module con không tìm được dependency đã sửa, bạn xác định vai trò của go.work và cấu hình phát hành như thế nào?
Một package Go chứa các tệp có build tags dành cho Linux và Windows, nhưng chức năng tương tự bị thiếu trên một nền tảng, bạn thiết kế phép kiểm tra điều kiện chọn tệp và ma trận build ra sao?
Một nhóm cross-compile ứng dụng Go từ Linux sang Windows, nhưng gói sử dụng cgo không biên dịch giống các package thuần Go, bạn phân biệt tác động của GOOS, GOARCH và yêu cầu compiler C như thế nào?
Một chương trình được chạy bằng go run thành công nhưng tệp binary đóng gói trong container thiếu tài nguyên cấu hình khi khởi động từ thư mục khác, bạn phân tích ranh giới giữa build artifact và đường dẫn runtime ra sao?
Một dự án có package tên trùng với package của thư viện chuẩn và developer nhập nhầm đường dẫn import, bạn tổ chức module path, package name và quy tắc import để tránh nhập nhằng như thế nào?
Một hàm nằm trong package được viết tên bắt đầu bằng chữ thường nên package khác không gọi được dù file đã được import, bạn kiểm tra quy tắc exported identifier và thiết kế API công khai ra sao?
Một dự án Go bị lỗi import cycle giữa các package model, service và repository khi thêm tính năng mới, bạn đánh giá hướng phụ thuộc và cách đặt interface theo bên sử dụng để tách vòng lặp như thế nào?
Hai package cùng có hàm init thực hiện kết nối mạng và tạo trạng thái toàn cục, khiến một số bài test thất bại trước khi chạy test case, bạn thiết kế khởi tạo tường minh và giảm side effect của package như thế nào?
Một thư viện Go yêu cầu tính năng mới của standard library dù go.mod khai báo phiên bản thấp hơn, bạn xây phép thử trên phiên bản Go tối thiểu được công bố để kiểm soát tương thích như thế nào?
Một chương trình Go chạy ở chế độ debug nhưng lỗi kiểm tra cạnh tranh dữ liệu chỉ xuất hiện khi bật race detector, bạn phân biệt phép thử hành vi với kiểm tra race và giới hạn của từng loại như thế nào?
Một bản cập nhật Go khiến go vet phát thêm cảnh báo trong mã cũ dù chương trình vẫn biên dịch, bạn xây chính sách cảnh báo, định dạng bằng gofmt và quy trình chặn lỗi trong CI như thế nào?
Một ứng dụng đọc mã nhân viên có số 0 đứng đầu thành int rồi chuyển lại thành chuỗi, khiến mã không còn giống nguồn, bạn phân biệt định danh dạng văn bản với giá trị số trong mô hình dữ liệu như thế nào?
Một API tính phí từ giá tiền và số lượng dùng int trên các kiến trúc khác nhau, đôi lúc gặp tràn khi dữ liệu lớn, bạn xác định miền giá trị và kiểu số phù hợp để bảo toàn phép tính ra sao?
Một phép chia trong Go giữa hai biến int trả kết quả nguyên trong khi màn hình cần tỷ lệ thập phân, bạn kiểm tra kiểu của toán hạng và quy tắc chuyển đổi có kiểm soát như thế nào?
Một phép tính số tiền dùng float64 rồi so sánh kết quả trực tiếp với giá kỳ vọng, đôi khi sai ở vài chữ số sau dấu phẩy, bạn chọn cách biểu diễn và phép so sánh theo yêu cầu nghiệp vụ ra sao?
Một chương trình nhận số lớn từ JSON và chuyển đổi qua kiểu số hẹp hơn trước khi kiểm tra, làm một số giá trị vượt giới hạn bị xử lý sai, bạn thiết kế kiểm tra phạm vi và chuyển kiểu tại ranh giới dữ liệu như thế nào?
Một khai báo hằng số Go không có kiểu chứa giá trị rất lớn, nhưng khi gán cho biến int chương trình lỗi biên dịch, bạn phân biệt hằng số chưa định kiểu với khả năng biểu diễn của kiểu đích ra sao?
Một chương trình sử dụng iota để biểu diễn trạng thái lưu trữ, nhưng khi chèn một giá trị mới vào giữa danh sách thì mã trạng thái đã lưu của dữ liệu cũ thay đổi, bạn thiết kế hợp đồng số trạng thái bền vững ra sao?
Một đối tượng struct mới tạo có các trường ở zero value và hàm kiểm tra coi chuỗi rỗng là giá trị đã nhập hợp lệ, bạn xác định bất biến khởi tạo và chỗ phân biệt thiếu dữ liệu với giá trị rỗng như thế nào?
Một JSON API dùng struct với các trường không export nên marshal trả về object rỗng dù chương trình vẫn gán dữ liệu bình thường, bạn xác định quy tắc phản chiếu và hợp đồng trường công khai như thế nào?
Một trường số lượng có giá trị 0 hợp lệ nhưng khi dùng omitempty trong JSON lại biến mất khỏi response, bạn thiết kế cấu trúc dữ liệu để phân biệt không cung cấp và thực sự bằng 0 như thế nào?
Một hệ thống đọc timestamp có múi giờ từ JSON nhưng khi ghi lại chỉ dùng chuỗi theo giờ máy chủ, khiến các khách hàng ở vùng khác thấy sai giờ, bạn xác định kiểu thời gian và phép chuyển múi giờ như thế nào?
Một slice được tạo từ một phần của mảng lớn rồi giữ lại trong cache, khiến cả mảng rất lớn không được thu hồi dù chỉ cần vài phần tử, bạn phân tích backing array và quyền giữ tham chiếu như thế nào?
Một hàm nhận slice giao dịch và sắp xếp tại chỗ, khiến caller bất ngờ thấy thứ tự dữ liệu gốc bị đổi, bạn thiết kế hợp đồng về việc hàm có được sửa vùng nhớ chia sẻ hay không như thế nào?
Một đoạn code tạo hai slice từ cùng backing array rồi append vào một slice, khiến phần tử của slice còn lại bị thay đổi, bạn xác định điều kiện append dùng lại capacity và cách thử trường hợp biên ra sao?
Một slice được truyền vào hàm để append thêm phần tử nhưng caller vẫn thấy độ dài cũ, trong khi dữ liệu trong backing array có thể đã thay đổi, bạn phân biệt slice header với vùng dữ liệu trong hợp đồng hàm như thế nào?
Một cấu trúc chứa nil slice và empty slice đều được xem là rỗng trong xử lý nội bộ, nhưng JSON trả về null và mảng rỗng khác nhau, bạn định nghĩa hợp đồng API và quy tắc khởi tạo ra sao?
Một hàm trả slice trỏ vào buffer được tái sử dụng cho các lượt đọc file kế tiếp, khiến bản ghi trước bị thay đổi khi xử lý bản ghi sau, bạn tổ chức sao chép hoặc chuyển quyền dữ liệu như thế nào?
Một chương trình tạo map bằng var mà chưa khởi tạo rồi gán khóa đầu tiên và bị panic, bạn phân biệt giá trị zero của map với khả năng đọc và ghi như thế nào?
Một bộ lọc lấy giá trị từ map và không kiểm tra cờ tồn tại nên nhầm khóa vắng mặt với khóa có giá trị false hoặc 0, bạn thiết kế nhánh xử lý hai trường hợp như thế nào?
Một dịch vụ tạo danh sách kết quả dựa vào thứ tự duyệt map, khiến các lượt chạy trả thứ tự không ổn định và làm snapshot test thất bại, bạn xác định chỗ cần sắp xếp tường minh như thế nào?
Một ứng dụng có nhiều goroutine cùng đọc và ghi một map thông thường, đôi lúc lỗi runtime hoặc báo race, bạn lựa chọn cơ chế sở hữu dữ liệu hoặc đồng bộ theo mẫu truy cập nào?
Một function dùng chuỗi Go làm mảng byte để cắt tên tiếng Việt theo số ký tự, khiến chuỗi bị cắt giữa byte UTF-8, bạn phân biệt byte index với rune và yêu cầu biểu diễn ký tự như thế nào?
Một công cụ đếm độ dài lời nhắn bằng len(string) nhưng bộ đếm không khớp số ký tự người dùng thấy trên màn hình, bạn phân biệt byte, Unicode code point và grapheme cluster như thế nào?
Một hàm nhận []byte từ kết quả đọc mạng rồi chuyển thành string để lưu trữ, trong khi bộ đệm nguồn được tái sử dụng, bạn xác định quan hệ sở hữu và tính bất biến của chuỗi kết quả như thế nào?
Một chương trình so sánh hai struct chứa slice bằng toán tử bằng và không biên dịch, bạn xác định quy tắc comparable của Go và tiêu chí chọn cách so sánh nội dung ra sao?
Một kiểu struct được dùng làm key của map nhưng sau khi bổ sung trường kiểu slice thì project không biên dịch, bạn phân tích yêu cầu comparable đối với toàn bộ trường thành viên như thế nào?
Một API sử dụng con trỏ tới struct làm tham số tùy chọn nhưng bên trong dereference trước khi kiểm tra nil, bạn thiết kế hợp đồng nhập liệu và trường hợp test thiếu dữ liệu như thế nào?
Một hàm tạo struct dùng composite literal với vị trí trường theo thứ tự khai báo, sau khi thư viện đổi thứ tự trường thì dữ liệu sai, bạn xây quy ước khởi tạo có tên trường ở ranh giới package ra sao?
Một kiểu mới được định nghĩa từ int để biểu diễn UserID và không còn dùng trực tiếp như int trong một số biểu thức, bạn phân biệt defined type với type alias và thiết kế chuyển đổi có chủ đích như thế nào?
Một hệ thống dùng embedded struct để tái sử dụng trường thông tin chung nhưng hai kiểu con có trường trùng tên, khiến selector được promote bị nhập nhằng, bạn giải thích quy tắc chọn trường và cách cấu trúc lại dữ liệu ra sao?
Một hàm xử lý dữ liệu khai báo biến kết quả trong vòng if rồi cố dùng bên ngoài phạm vi, bạn tổ chức scope biến và vòng đời giá trị để tránh giữ dữ liệu không cần thiết như thế nào?
Một chương trình khai báo shadow biến err trong một khối ngắn, sau đó kiểm tra biến err bên ngoài và bỏ sót lỗi thực tế, bạn xác định cách phát hiện shadowing và sửa luồng lỗi ra sao?
Một API dùng nhiều lệnh defer trong quá trình mở tài nguyên, nhưng logger ghi thứ tự đóng khác thứ tự đăng ký, bạn giải thích thứ tự thực thi và kiểm tra thao tác dọn dẹp như thế nào?
Một hàm defer ghi log với tham số status tại lúc đăng ký, rồi status thay đổi trước khi hàm trả về khiến log có giá trị cũ, bạn phân biệt thời điểm đánh giá đối số defer với lúc hàm trì hoãn chạy như thế nào?
Một hàm có named return value và defer sửa giá trị trước khi trả về, khiến kết quả ở caller khác giá trị tại câu lệnh return, bạn kiểm tra quy tắc trả về và rủi ro về khả năng đọc mã như thế nào?
Một chương trình dùng defer để đóng file nhưng tạo hàng nghìn file trong một vòng lặp của cùng hàm, làm số file descriptor mở tăng tới giới hạn, bạn thiết kế phạm vi defer phù hợp với từng lượt xử lý như thế nào?
Một chức năng đọc dữ liệu từ io.Reader và giả định mỗi lần Read sẽ trả đủ số byte yêu cầu, khiến bản ghi bị chia nhỏ bị phân tích sai, bạn thiết kế vòng lặp đọc và điều kiện dừng theo hợp đồng Reader như thế nào?
Một hàm trả hai giá trị là dữ liệu và lỗi nhưng caller chỉ giữ dữ liệu và bỏ qua err, làm dữ liệu dở dang được lưu vào database, bạn thiết kế quy tắc kiểm tra kết quả và đường thất bại như thế nào?
Một hàm trong Go sử dụng closure để tăng bộ đếm và được gọi từ nhiều goroutine, nhưng số liệu cuối cùng thường nhỏ hơn mong đợi, bạn xác định state capture và ranh giới đồng bộ như thế nào?
Một hàm nhận slice bằng variadic parameter rồi sửa phần tử trong slice nhận được, khiến dữ liệu nguồn của caller bị đổi, bạn xác định quan hệ chia sẻ backing array của đối số variadic như thế nào?
Một hàm định dạng theo các đối số kiểu interface trống được gọi với một slice bằng cú pháp variadic không đúng nên in ra một phần tử chứa slice thay vì nhiều giá trị, bạn kiểm tra quy tắc mở rộng slice vào tham số variadic như thế nào?
Một chương trình có nhiều hàm init phụ thuộc thứ tự chạy trong các package, khiến behavior khó dự đoán khi thêm dependency, bạn tổ chức khởi tạo tường minh và kiểm soát side effect như thế nào?
Một hệ thống Go tạo handler dưới dạng closure giữ con trỏ tới đối tượng cấu hình đã bị thay trong lúc chạy, khiến một số request dùng cấu hình cũ, bạn xác định phạm vi capture và chiến lược cập nhật cấu hình như thế nào?
Một method đọc dữ liệu của struct được khai báo pointer receiver nhưng caller chỉ có giá trị trong interface, khiến type không thỏa interface, bạn phân tích method set của T và *T như thế nào?
Một API muốn method cập nhật trạng thái object, nhưng method nhận value receiver nên chỉ đổi bản sao và caller không thấy thay đổi, bạn xác định receiver phù hợp với ý định thao tác như thế nào?
Một kiểu dữ liệu lớn dùng value receiver cho tất cả method và được gọi hàng triệu lần trong xử lý batch, bạn kiểm tra chi phí copy, tính bất biến và tiêu chí lựa chọn pointer receiver như thế nào?
Một kiểu có pointer receiver method nhưng map lưu giá trị struct khiến không thể gọi phương thức mong muốn trên giá trị lấy từ map, bạn phân tích tính addressable và cách thiết kế container hoặc API ra sao?
Một method có value receiver trông như tự động an toàn luồng nhưng struct chứa map và slice dùng chung, bạn kiểm tra sự khác biệt giữa copy struct header với copy dữ liệu được tham chiếu như thế nào?
Một interface Go chỉ khai báo phương thức Save nhưng hai package tạo method có chữ ký khác nhau dù tên giống nhau, bạn thiết kế giao diện theo phía sử dụng và kiểm tra tính thỏa interface ngầm như thế nào?
Một hàm trả về interface chứa con trỏ *MyError có giá trị nil, caller so sánh interface với nil nhưng nhận false và xử lý như có lỗi, bạn phân biệt giá trị nil interface với typed nil bên trong như thế nào?
Một đối tượng được truyền qua interface rồi dùng type assertion để lấy lại kiểu cụ thể, nhưng khi kiểu thực không khớp thì chương trình panic, bạn thiết kế nhánh kiểm tra và xử lý kiểu không hỗ trợ như thế nào?
Một thư viện sử dụng type switch để xử lý hàng chục dạng message, khi thêm loại mới chương trình âm thầm rơi vào nhánh default, bạn xác định cơ chế mở rộng và kiểm thử tính đầy đủ các kiểu như thế nào?
Một interface quá lớn yêu cầu mọi triển khai hỗ trợ cả đọc, ghi, tìm kiếm và xóa, khiến nhiều mock phải tạo method rỗng, bạn tổ chức lại interface theo nhu cầu của bên tiêu thụ như thế nào?
Một interface được đặt ở package định nghĩa dữ liệu và dẫn tới vòng import khi package service muốn mock dependency, bạn cân nhắc đặt interface tại phía gọi để đơn giản hóa phụ thuộc ra sao?
Một struct nhúng một kiểu khác và phương thức được promote sang struct ngoài, nhưng hành vi không giống thừa kế class như nhóm mong đợi, bạn phân biệt embedding, method promotion và delegation như thế nào?
Một API yêu cầu interface io.Reader, nhưng bên gọi truyền một kiểu có method Read dùng tham số khác kiểu chuẩn, bạn kiểm tra chữ ký đầy đủ của method set và cách bọc adapter như thế nào?
Một mock thỏa interface nhờ method của embedded type, nhưng sau khi đổi receiver, type con không còn thỏa interface trong một nhánh build, bạn thiết kế kiểm tra compile-time cho hợp đồng interface như thế nào?
Một chương trình sử dụng any để chứa dữ liệu động nhưng caller giả định mọi giá trị đều là string, gây panic khi số nguyên được truyền vào, bạn tổ chức kiểm tra kiểu và thu hẹp hợp đồng đầu vào như thế nào?
Một hàm log định dạng error nhưng có giá trị typed nil nằm trong interface, khiến log nhìn như có lỗi dù thao tác thành công, bạn thiết kế quy tắc tạo và trả error để tránh typed-nil trap như thế nào?
Một API trả lỗi bằng chuỗi thông báo rồi caller so sánh nguyên văn để quyết định retry, làm logic vỡ khi thông điệp được chỉnh sửa, bạn thiết kế sentinel hoặc phân loại lỗi có cấu trúc như thế nào?
Một hàm thao tác file bọc lỗi bằng fmt.Errorf nhưng không giữ được nguyên nhân cho errors.Is, khiến caller không phát hiện lỗi không tồn tại, bạn kiểm tra quy tắc wrapping và phép đối chiếu lỗi ra sao?
Một dịch vụ muốn phân biệt lỗi quota chứa dữ liệu bổ sung với lỗi kết nối, nhưng tất cả lỗi đều bị ép thành string ở lớp dưới, bạn thiết kế kiểu lỗi và dùng errors.As để khôi phục ngữ nghĩa như thế nào?
Một luồng xử lý gồm mở file, ghi dữ liệu và đóng file có thể gặp lỗi ở cả thao tác chính lẫn cleanup, nhưng chương trình chỉ trả lỗi đầu tiên, bạn thiết kế cách giữ các nguyên nhân lỗi và khả năng truy vết như thế nào?
Một thư viện thay đổi việc bọc lỗi để thêm ngữ cảnh vận hành, nhưng client đang phụ thuộc vào giá trị trả về trực tiếp và kiểm tra bằng so sánh bằng, bạn kiểm tra khả năng tương thích của hợp đồng lỗi ra sao?
Một hàm dùng panic cho trường hợp dữ liệu người dùng không hợp lệ, khiến server chết thay vì trả kết quả lỗi, bạn xác định ranh giới lỗi thông thường với bất biến lập trình và policy recover như thế nào?
Một middleware dùng recover ở goroutine xử lý request nhưng không bắt được panic từ goroutine con khởi tạo riêng, bạn phân biệt phạm vi recover và thiết kế đường báo lỗi của tác vụ nền ra sao?
Một hàm có defer gọi recover trực tiếp nhưng được đặt trong vị trí không thể bắt panic mong muốn, bạn xác định điều kiện recover có tác dụng và nơi đăng ký nó như thế nào?
Một handler cần hủy công việc khi client ngắt kết nối nhưng helper dưới cùng không nhận context, khiến truy vấn vẫn chạy, bạn thiết kế hợp đồng truyền context theo ranh giới lời gọi như thế nào?
Một pipeline Go nhận lỗi tạm thời và lỗi cấu hình sai, nhưng hiện retry tất cả cùng một lịch, bạn xây quy tắc phân loại lỗi và giới hạn thử lại trong ứng dụng như thế nào?
Một package tạo lỗi có trường dữ liệu riêng tư rồi ghi nguyên lỗi cho người dùng cuối, bạn xác định phạm vi thông tin công khai và chi tiết chẩn đoán ở lớp log như thế nào?
Một chương trình Go 1.18 thêm generic function để tìm phần tử nhưng dùng toán tử bằng với type parameter không có constraint tương ứng, bạn thiết kế ràng buộc kiểu phù hợp phép toán nào?
Một thư viện Go 1.18 muốn tính tổng trên số nguyên và số thực bằng generic nhưng constraint chỉ liệt kê các kiểu cơ sở, khiến kiểu người dùng định nghĩa từ int bị từ chối, bạn đánh giá type set và toán tử xấp xỉ ~ như thế nào?
Một hàm generic nhận tham số kiểu có constraint any nhưng muốn dùng nó làm khóa map, khiến compiler từ chối kiểu không chắc comparable, bạn xác định constraint và API key phù hợp như thế nào?
Một cấu trúc generic Stack[T] cần giữ giá trị của nhiều kiểu, nhưng method Pop lại trả giá trị zero khi rỗng và caller nhầm với phần tử hợp lệ, bạn thiết kế hợp đồng kết quả và trạng thái rỗng như thế nào?
Một generic cache dùng khóa K và giá trị V, nhưng nhà phát triển chỉ kiểm tra constraint của V nên map[K]V không hợp lệ, bạn xác định ràng buộc comparable cho K và kiểm thử instantiation ra sao?
Một generic function nhận slice của một named slice type và trả về []T làm mất kiểu slice gốc, bạn thiết kế ràng buộc giữ dạng slice và tính tương thích API như thế nào?
Một thư viện muốn viết generic method với type parameter riêng trên một receiver không generic nhưng compiler từ chối, bạn phân biệt khả năng tham số hóa hàm, kiểu và method theo phiên bản Go như thế nào?
Một hàm generic áp dụng phép cộng cho kiểu số nhưng một custom named type có phương thức riêng không thể dùng như interface method theo kỳ vọng, bạn phân biệt type-set constraint với interface runtime như thế nào?
Một nhóm thay nhiều API cụ thể bằng generic nhưng sau đó code khó đọc và báo lỗi suy luận kiểu phức tạp, bạn xác định tiêu chí giữ interface hoặc hàm cụ thể thay cho generic như thế nào?
Một hàm generic cho phép compiler suy luận tham số kiểu từ đối số nhưng một lời gọi không có đủ thông tin để chọn T, bạn thiết kế cách truyền type argument rõ ràng và test giới hạn type inference ra sao?
Một thư viện dùng comparable để so sánh type parameter nhưng caller truyền kiểu có interface field và phép so sánh runtime có thể panic với giá trị động, bạn đánh giá mức bảo đảm của constraint và phạm vi kiểm thử ra sao?
Một generic helper muốn nhận bất kỳ chuỗi byte nào và tối ưu bằng chuyển đổi không cấp phát, nhưng typed slices và strings có quy tắc khác nhau, bạn xác định giới hạn constraint và kiểm chứng bộ nhớ như thế nào?
Một ứng dụng nâng từ Go 1.17 lên Go 1.18 và muốn gọi generic API trong module nhưng chưa chắc compiler đích hỗ trợ, bạn tổ chức điều kiện tối thiểu của go.mod và ma trận CI như thế nào?
Một package cung cấp cả phương thức cụ thể và hàm generic tương đương nhưng hai nhánh trả lỗi khác nhau, bạn thiết kế kiểm thử hợp đồng để giữ hành vi nhất quán như thế nào?
Một loại collection nội bộ dùng type parameter với constraint quá rộng, nhưng phần thân muốn gọi phương thức không có trong constraint, bạn quyết định ràng buộc hành vi tối thiểu theo yêu cầu sử dụng ra sao?
Một dự án Go dùng vòng lặp tạo closure bắt biến lặp để chạy sau, khi đổi ngữ nghĩa vòng lặp theo mốc Go 1.22 hành vi thay đổi, bạn kiểm tra go directive và thiết kế test cho các closure như thế nào?
Một hàm giữ địa chỉ biến lặp để ghi vào slice kết quả, sau khi cập nhật phiên bản Go các địa chỉ khác trước, bạn phân tích quy tắc vòng đời biến lặp theo từng vòng và ảnh hưởng tới dữ liệu ra sao?
Một nhóm muốn viết vòng lặp qua số nguyên theo cú pháp range mới nhưng thư viện vẫn cam kết hỗ trợ Go trước 1.22, bạn xác định cách tổ chức cú pháp thay thế và kiểm tra phiên bản build ra sao?
Một chương trình cần xử lý 1.000 phần tử theo các khoảng nguyên nhưng logic dừng sớm dựa vào điều kiện bên trong, bạn so sánh vòng for truyền thống và range-over-integer về kiểm soát chỉ số như thế nào?
Một bộ sưu tập muốn cung cấp cách duyệt lười trong Go trước 1.23 nhưng API hiện chỉ có callback Walk, bạn thiết kế cách giữ hợp đồng cũ đồng thời chuẩn bị tích hợp iterator trong phiên bản mới như thế nào?
Một thư viện Go 1.23 muốn expose một chuỗi lặp thông qua iter.Seq nhưng người dùng cũ vẫn cần dùng slice, bạn xây ranh giới giữa iterator lười và cấu trúc dữ liệu đã hiện thực hóa như thế nào?
Một iterator Go 1.23 tự định nghĩa gọi yield sau khi người tiêu thụ đã dừng sớm, khiến luồng xử lý không tuân hợp đồng, bạn thiết kế điều kiện ngừng và test tình huống break như thế nào?
Một iterator đọc tệp từng dòng rồi trả các giá trị lười, nhưng tệp bị đóng quá sớm khi hàm tạo iterator trả về, bạn xác định quyền sở hữu tài nguyên và thời gian sống trong quá trình duyệt như thế nào?
Một hàm iterator đọc dữ liệu mạng có thể thất bại sau khi phát vài phần tử, nhưng chữ ký chỉ thể hiện giá trị thành công, bạn thiết kế cách truyền lỗi và cleanup khi kết thúc sớm như thế nào?
Một thư viện cung cấp iterator cặp khóa-giá trị theo dạng iter.Seq2 cho dữ liệu map, nhưng khách hàng giả định thứ tự ổn định, bạn xác định hợp đồng thứ tự và cách kiểm thử độ ổn định ra sao?
Một pipeline dùng iterator lười để giảm bộ nhớ nhưng bên gọi duyệt cùng iterator hai lần và nhận kết quả khác do trạng thái bên ngoài thay đổi, bạn mô tả tính chất lặp lại và yêu cầu snapshot như thế nào?
Một chương trình chuyển iterator Go 1.23 thành slice để dùng API cũ nhưng lượng dữ liệu có thể lên hàng triệu phần tử, bạn xác định ranh giới materialization, memory budget và backpressure ra sao?
Một iterator duyệt cây có khả năng tạo vòng tham chiếu trong dữ liệu đầu vào, khiến range không kết thúc, bạn xây cơ chế phát hiện chu kỳ, giới hạn độ sâu và điều kiện hủy như thế nào?
Một thư viện cần thử tính năng iter.Seq và range-over-function trên hai bộ toolchain khác nhau, bạn thiết kế compile tests riêng cho syntax, package iter và khả năng thực thi như thế nào?
Một dịch vụ có module Go 1.21 nhưng một package thử nghiệm dùng cú pháp iterator của Go 1.23, khiến build cho khách cũ thất bại, bạn thiết kế tách package, build constraints và mức hỗ trợ tối thiểu như thế nào?
Một ứng dụng Go gồm API công khai, xử lý lỗi và generic collection đang được nâng phiên bản, bạn thiết kế bộ test hồi quy để phát hiện khác biệt ngữ nghĩa vòng lặp, interface và iterator trong từng phiên bản như thế nào?
Một package dùng fmt.Errorf bọc lỗi sau khi gọi hàm generic nhưng caller phải biết loại lỗi cụ thể để quyết định retry, bạn thiết kế hợp đồng lỗi không phụ thuộc kiểu T và kiểm thử errors.Is/As ra sao?
Một chương trình đổi từ nhận []byte sang nhận iterator byte nhưng code phía dưới còn giữ con trỏ tới buffer dùng lại, bạn xác định hợp đồng thời gian sống dữ liệu qua mỗi lượt yield như thế nào?
Một ứng dụng chuyển API lưu trữ từ trả slice sang iterator lười, nhưng caller dừng giữa chừng khiến tài nguyên chưa được đóng, bạn thiết kế xử lý hủy sớm và đo rò rỉ tài nguyên như thế nào?
Một nhóm sử dụng generic và interface cùng nhau để tạo repository, nhưng interface yêu cầu method với kiểu cụ thể không phù hợp mọi T, bạn tổ chức type parameter trên type và interface để giữ hợp đồng rõ ra sao?
Một dự án Go đang nâng phiên bản toolchain cùng thay đổi thiết kế error và iterator trong một lần release, khiến lỗi khó khoanh vùng, bạn chia migration theo các mốc độc lập và chỉ số kiểm chứng như thế nào?
