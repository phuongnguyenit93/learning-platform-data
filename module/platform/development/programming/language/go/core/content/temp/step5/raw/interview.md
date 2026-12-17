Một thành viên mới tải mã nguồn Go từ repository và không thể chạy chương trình vì dependency chưa được quản lý đúng; bạn sẽ giải thích vai trò của go.mod, go.sum và các lệnh Go cần kiểm tra như thế nào?
Một nhóm dùng go run để thử chương trình nhưng bản phát hành cần binary có tên và đích rõ ràng; bạn sẽ phân biệt quy trình của go run, go build và go install theo kết quả tạo ra như thế nào?
Dự án có nhiều package trong cùng module và một file main.go ở thư mục con; bạn sẽ tổ chức package main, hàm main và đường dẫn import để chương trình có thể chạy như thế nào?
Một hàm được định nghĩa trong package tiện ích nhưng không gọi được từ package khác dù import thành công; bạn sẽ giải thích quy tắc exported identifier của Go và cách thiết kế API công khai ra sao?
Khi hai file Go trong cùng thư mục khai báo tên package khác nhau khiến go build thất bại, bạn sẽ giải thích quy tắc tổ chức package và phương án sắp xếp mã nguồn như thế nào?
Một nhóm dùng init để khởi tạo cấu hình phụ thuộc môi trường khiến test chạy theo thứ tự khó đoán; bạn sẽ phân tích thời điểm gọi init và đề xuất cách khởi tạo minh bạch hơn như thế nào?
Dự án cần chạy phiên bản Go phù hợp với cú pháp ngôn ngữ đang sử dụng; bạn sẽ phân biệt yêu cầu phiên bản trong go.mod với phiên bản toolchain được dùng khi build như thế nào?
Khi go mod tidy làm thay đổi danh sách dependency dù nhóm không chủ ý thêm thư viện, bạn sẽ giải thích cách lệnh xác định module cần thiết và cách rà soát thay đổi ra sao?
Một module import phiên bản thư viện mới có API không tương thích; bạn sẽ mô tả cách quản lý phiên bản dependency và xác minh khả năng tái lập bản build như thế nào?
Một chương trình được build trên máy phát triển rồi mang sang hệ điều hành khác và không chạy được; bạn sẽ kiểm tra GOOS, GOARCH và giới hạn của cross-compilation như thế nào?
Một package chỉ được biên dịch trên Linux vì phụ thuộc syscall đặc thù nhưng vẫn xuất hiện khi build Windows; bạn sẽ sử dụng tên file theo nền tảng hoặc build constraints như thế nào?
Một lập trình viên nghĩ gofmt chỉ chỉnh khoảng trắng còn go vet có thể tự sửa mọi lỗi logic; bạn sẽ phân biệt trách nhiệm của gofmt, go vet và kiểm thử chương trình như thế nào?
Một nhóm đặt test trong file không kết thúc bằng _test.go nên go test không phát hiện các hàm Test; bạn sẽ giải thích quy ước đặt tên file và hàm kiểm thử như thế nào?
Một thư viện nội bộ chỉ được phép import từ một nhánh thư mục trong module; bạn sẽ giải thích cơ chế thư mục internal của Go và phạm vi truy cập bị giới hạn ra sao?
Một dự án có hai chương trình dòng lệnh sử dụng chung logic nghiệp vụ; bạn sẽ đề xuất cấu trúc package và thư mục cmd để tránh trùng lặp mà vẫn độc lập entry point như thế nào?
Bạn sẽ phân biệt việc khai báo biến với var, khai báo ngắn bằng := và phép gán = trong từng phạm vi, đặc biệt khi một tên biến đã tồn tại ở scope ngoài như thế nào?
Một đoạn if sử dụng := để nhận giá trị và lỗi nhưng sau block biến không còn truy cập được; bạn sẽ giải thích phạm vi biến và cách tổ chức điều kiện cho dễ đọc như thế nào?
Trong Go, biến số nguyên hoặc string được khai báo nhưng chưa gán có giá trị gì; bạn sẽ giải thích zero value và cách tận dụng hoặc tránh nhầm nó với dữ liệu chưa được cung cấp như thế nào?
Một chương trình cần lưu số lượng không âm lớn nhưng đang dùng int với giả định luôn có độ rộng 64 bit; bạn sẽ đánh giá lựa chọn int, int64 và uint64 theo nền tảng như thế nào?
Một phép chia hai giá trị kiểu int cho kết quả không có phần thập phân dù biểu thức được gán vào float64; bạn sẽ giải thích thời điểm thực hiện chuyển đổi kiểu trong Go như thế nào?
Một tham số là byte nhưng xử lý ký tự Unicode tiếng Việt bằng cách so sánh từng byte với một rune; bạn sẽ phân biệt byte, rune và cách mã hóa UTF-8 của string như thế nào?
Một chương trình dùng len để tính số ký tự của chuỗi tiếng Việt có dấu rồi nhận kết quả lớn hơn số ký tự nhìn thấy; bạn sẽ phân tích đơn vị mà len đo và cách đếm rune như thế nào?
Khi duyệt một string bằng for range, chỉ số trả về không tăng đều một đơn vị cho mọi ký tự; bạn sẽ giải thích ý nghĩa chỉ số byte và giá trị rune được tạo ra như thế nào?
Bạn sẽ phân biệt const với var khi định nghĩa các hằng số kiểu số và mô tả vai trò của untyped constants trong việc gán cho nhiều kiểu số khác nhau như thế nào?
Một hàm nhận một biến kiểu tự định nghĩa UserID có underlying type là string nhưng không thể gán trực tiếp biến string; bạn sẽ giải thích named type và phép chuyển đổi cần thiết như thế nào?
Một lập trình viên tạo type alias cho một tên kiểu mới nhưng lại muốn gắn phương thức độc lập như với named type; bạn sẽ phân biệt type alias và defined type trong thiết kế API như thế nào?
Một đoạn switch trong Go được viết với giả định tự rơi qua nhánh kế tiếp như C, khiến logic khó hiểu; bạn sẽ giải thích hành vi mặc định và thời điểm dùng fallthrough như thế nào?
Bạn sẽ tổ chức error handling trong một vòng lặp nhập dữ liệu như thế nào khi cần bỏ qua bản ghi không hợp lệ nhưng dừng ngay với lỗi hệ thống nghiêm trọng?
Hai biến kiểu [3]int được gán cho nhau rồi một biến thay đổi phần tử đầu tiên; bạn sẽ giải thích kết quả ở biến còn lại dựa trên semantics của array trong Go như thế nào?
Một hàm nhận slice số nguyên rồi thay đổi phần tử thứ nhất, nhưng nơi gọi cũng nhìn thấy thay đổi; bạn sẽ giải thích header của slice và backing array trong tình huống này ra sao?
Một slice có len nhỏ hơn cap và được append thêm phần tử; bạn sẽ xác định khi nào append có thể dùng lại backing array và khi nào phải cấp phát vùng nhớ mới như thế nào?
Hai slice được tạo bằng cách cắt từ cùng một mảng và cùng sửa một chỉ số nằm trong vùng chồng lấn; bạn sẽ phân tích vì sao một slice có thể làm dữ liệu slice kia thay đổi như thế nào?
Một hàm append vào slice được truyền theo giá trị nhưng caller vẫn giữ biến slice cũ; bạn sẽ giải thích vì sao caller có thể không thấy phần tử mới dù backing array có thể đã đổi như thế nào?
Một chương trình lấy một subslice rất ngắn từ buffer vài trăm megabyte rồi giữ lâu; bạn sẽ phân tích tác động của tham chiếu backing array và cách tránh giữ bộ nhớ không cần thiết ra sao?
Bạn sẽ thiết kế cách sao chép dữ liệu slice độc lập bằng copy hoặc append như thế nào, nhất là khi caller cần sửa kết quả mà không ảnh hưởng tới dữ liệu đầu vào?
Trong một hàm xử lý danh sách, bạn phải phân biệt slice nil với slice rỗng có độ dài bằng không; bạn sẽ giải thích điểm giống và khác nhau và khi nào sự khác biệt có ý nghĩa ra sao?
Một lập trình viên muốn so sánh trực tiếp hai slice bằng toán tử == để kiểm tra nội dung; bạn sẽ giải thích quy tắc comparable và cách so sánh phù hợp với kiểu phần tử như thế nào?
Một map được khai báo bằng var nhưng chưa make và chương trình có thể đọc khóa không tồn tại; bạn sẽ giải thích vì sao phép đọc được nhưng phép gán có thể panic như thế nào?
Ứng dụng dùng map[string]int để đếm lượt xuất hiện, nhưng không phân biệt khóa chưa có với khóa có giá trị 0; bạn sẽ áp dụng dạng truy xuất hai kết quả để giải quyết như thế nào?
Một chương trình sinh báo cáo theo vòng range qua map và kết quả có thứ tự khác giữa các lần chạy; bạn sẽ giải thích đặc tính thứ tự duyệt và cách tạo đầu ra ổn định như thế nào?
Khi định nghĩa map với khóa là một slice hoặc struct chứa slice, trình biên dịch từ chối khai báo; bạn sẽ giải thích quy tắc kiểu khóa comparable và phương án thay thế ra sao?
Một thuật toán đếm phần tử vừa duyệt vừa xóa khóa khỏi map; bạn sẽ phân tích hành vi duyệt và các lưu ý khi sửa map trong cùng vòng range như thế nào?
Bạn sẽ phân biệt new(T), make([]T, n) và make(map[K]V) theo giá trị trả về, trạng thái khởi tạo và lý do không thể hoán đổi các cách dùng này như thế nào?
Một nhóm thiết kế struct User gồm các trường Name và Age rồi gán struct cho biến khác; bạn sẽ giải thích trường nào được sao chép và điều gì xảy ra nếu struct chứa slice hoặc pointer như thế nào?
Trong struct chứa một pointer tới cấu hình dùng chung, việc sao chép struct làm hai object trông độc lập nhưng sửa dữ liệu cấu hình lại ảnh hưởng cả hai; bạn sẽ phân tích ranh giới sao chép như thế nào?
Một phương thức gắn với struct chỉ cần đọc thông tin được định nghĩa với value receiver, còn phương thức cập nhật cần thay đổi trạng thái; bạn sẽ lựa chọn receiver dựa trên tiêu chí nào?
Một type có phương thức với pointer receiver nhưng nơi gọi đang giữ giá trị type và mong thỏa một interface; bạn sẽ giải thích method set và khả năng truy cập phương thức như thế nào?
Một lập trình viên nghĩ lấy địa chỉ biến local rồi trả pointer luôn gây dangling pointer như C; bạn sẽ giải thích cách Go quản lý vòng đời bộ nhớ và vai trò escape analysis ra sao?
Một struct nhúng một struct khác để tái sử dụng phương thức, nhưng một trường được promote trùng tên với trường bên ngoài; bạn sẽ phân tích quy tắc chọn selector và composition như thế nào?
Một chương trình dùng struct tags để ánh xạ tên trường JSON, nhưng một trường không được export nên không được xử lý như mong đợi; bạn sẽ giải thích giới hạn của reflection và visibility như thế nào?
Bạn sẽ phân biệt type conversion với type assertion khi chuyển giá trị giữa hai kiểu số và khi lấy giá trị cụ thể từ một interface, đặc biệt ở trường hợp chuyển đổi thất bại như thế nào?
Một biến interface giữ một con trỏ có kiểu cụ thể nhưng con trỏ đó là nil; bạn sẽ giải thích vì sao interface không so sánh bằng nil và cách tránh bẫy này như thế nào?
Khi một API nhận interface{} rồi sử dụng type switch để xử lý string, int và các kiểu khác, bạn sẽ tổ chức nhánh mặc định và tránh panic từ type assertion ra sao?
Một ứng dụng khai báo enum giả lập bằng iota nhưng sau khi thêm hằng số giữa danh sách thì giá trị lưu trữ của các trạng thái cũ thay đổi; bạn sẽ thiết kế mã trạng thái ổn định như thế nào?
Một biểu thức chuyển int64 lớn sang int32 bị mất thông tin mà trình biên dịch vẫn cho phép chuyển kiểu tường minh; bạn sẽ xác minh miền giá trị trước khi chuyển và định nghĩa chính sách lỗi ra sao?
Trong chương trình đọc văn bản Unicode, việc cắt string bằng chỉ số byte làm hỏng ranh giới UTF-8; bạn sẽ thiết kế thao tác cắt theo rune hoặc grapheme theo nhu cầu như thế nào?
Một hàm parse dữ liệu có thể trả giá trị kết quả và error cùng lúc; bạn sẽ giải thích cách khai báo nhiều giá trị trả về và quy ước để caller quyết định có thể dùng kết quả ra sao?
Một hàm dùng named return values rồi tạo biến cùng tên trong block lồng nhau, khiến giá trị được trả về khác mong đợi; bạn sẽ phân tích phạm vi biến và lựa chọn viết return rõ ràng như thế nào?
Một hàm mở nhiều tài nguyên và đăng ký nhiều defer để dọn dẹp; bạn sẽ giải thích thứ tự thực thi các lời gọi defer khi hàm kết thúc bình thường hoặc do panic như thế nào?
Một câu lệnh defer gọi hàm log với đối số là biến count, sau đó count được tăng trước khi return; bạn sẽ phân biệt thời điểm đánh giá đối số và thời điểm thực thi hàm đã defer như thế nào?
Một closure được đăng ký bằng defer đọc một biến được thay đổi trước khi hàm kết thúc; bạn sẽ giải thích sự khác biệt với việc truyền trực tiếp giá trị biến làm đối số cho defer ra sao?
Một vòng lặp mở hàng nghìn tệp và đặt defer Close ngay trong thân hàm bao ngoài, khiến nhiều descriptor chưa được giải phóng; bạn sẽ tổ chức phạm vi xử lý và cleanup như thế nào?
Một hàm trả về callback truy cập biến cục bộ sau khi hàm gốc đã return; bạn sẽ mô tả cơ chế closure giữ biến và cách Go bảo đảm vòng đời bộ nhớ phù hợp như thế nào?
Một closure được tạo trong vòng for rồi chạy sau khi vòng lặp kết thúc, nhưng hành vi khác giữa module dùng ngôn ngữ Go trước 1.22 và từ 1.22; bạn sẽ phân tích semantics biến vòng lặp như thế nào?
Một hàm nhận params biến thiên qua cú pháp ...T và caller đã có sẵn slice []T; bạn sẽ giải thích cách truyền slice bằng ... và sự khác nhau với việc truyền từng đối số như thế nào?
Một ứng dụng cần chọn chiến lược kiểm tra dữ liệu theo cấu hình runtime; bạn sẽ dùng giá trị hàm như tham số hoặc kết quả trả về để tách chính sách khỏi xử lý chính như thế nào?
Một type có các phương thức nhận value receiver và pointer receiver; khi gán giá trị và con trỏ của type vào interface, bạn sẽ giải thích quy tắc method set ảnh hưởng khả năng gán như thế nào?
Một struct được truyền tới hàm nhận interface mà không có khai báo implements tường minh; bạn sẽ giải thích cơ chế triển khai interface ngầm và lợi ích khi giảm phụ thuộc như thế nào?
Một service cần đọc dữ liệu từ nguồn tệp hoặc mạng nhưng interface đang định nghĩa cả chục phương thức không liên quan; bạn sẽ phân tích cách tách interface nhỏ theo hành vi thực sự cần như thế nào?
Bạn sẽ dùng một kiểm tra tại thời điểm biên dịch để xác nhận type triển khai interface mong muốn như thế nào, và giải thích vì sao kiểm tra đó không cần tạo instance thật ra sao?
Một interface tổng hợp được định nghĩa bằng cách nhúng hai interface nhỏ có phương thức bổ sung; bạn sẽ mô tả cách method set được hình thành và xử lý khi các phương thức mâu thuẫn như thế nào?
Một hàm nhận interface và dùng type switch để tùy biến hành vi theo kiểu động; bạn sẽ đánh giá khi nào đây là lựa chọn hợp lý và khi nào nên bổ sung phương thức vào interface như thế nào?
Một loại dữ liệu muốn được fmt.Println hiển thị theo định dạng riêng; bạn sẽ thiết kế phương thức String để thỏa fmt.Stringer và cân nhắc receiver phù hợp như thế nào?
Một hàm chỉ cần đọc byte từ nhiều nguồn khác nhau; bạn sẽ giải thích hợp đồng io.Reader, trường hợp n lớn hơn 0 cùng error khác nil và cách xử lý dữ liệu đã nhận như thế nào?
Một chương trình cần chuyển dữ liệu từ file sang writer mà không biết trước kích thước; bạn sẽ so sánh việc gọi io.Copy với tự viết vòng lặp read/write theo yêu cầu kiểm soát lỗi ra sao?
Một vòng đọc dữ liệu nhận io.EOF sau khi đã xử lý hết thông tin; bạn sẽ phân biệt tín hiệu kết thúc bình thường với lỗi cần báo cho caller, nhất là khi Reader có thể trả n dương như thế nào?
Một hàm trả về lỗi có thông báo cố định bằng errors.New, còn hàm khác cần bổ sung tên tệp gây lỗi; bạn sẽ sử dụng fmt.Errorf và tổ chức thông điệp lỗi có ngữ cảnh ra sao?
Một tầng truy cập dữ liệu bọc nhiều lớp lỗi nhưng caller cần nhận biết lỗi không tìm thấy bằng errors.Is; bạn sẽ giải thích cách giữ khả năng so khớp lỗi gốc qua chuỗi wrapping như thế nào?
Một thư viện trả lỗi có kiểu cụ thể kèm thuộc tính nguyên nhân, nhưng caller chỉ nhận interface error; bạn sẽ dùng errors.As để trích xuất thông tin kiểu lỗi như thế nào?
Trong fmt.Errorf, người viết dùng %v thay vì %w khi thêm ngữ cảnh cho lỗi; bạn sẽ giải thích ảnh hưởng tới việc unwrap và tra cứu nguyên nhân bằng errors.Is hoặc errors.As ra sao?
Một API cần cung cấp mã lỗi nghiệp vụ ổn định nhưng không muốn caller phụ thuộc vào từng chuỗi thông báo; bạn sẽ thiết kế custom error type hoặc sentinel error theo tiêu chí nào?
Một thao tác thực hiện nhiều bước độc lập và thu được nhiều lỗi cần báo chung; bạn sẽ đánh giá cách kết hợp lỗi bằng errors.Join của Go 1.20 và ảnh hưởng tới việc kiểm tra lỗi ra sao?
Một hàm ghi dữ liệu đăng ký defer Close, nhưng Close cũng có thể thất bại và lỗi đó bị bỏ qua; bạn sẽ thiết kế cách thu nhận lỗi từ thao tác chính và cleanup để không làm mất thông tin ra sao?
Một hàm có thể panic vì invariant bị vi phạm và caller muốn khôi phục một ranh giới xử lý; bạn sẽ giải thích giới hạn của recover trong deferred function và vì sao không thể bắt panic ở goroutine khác như thế nào?
Một thư viện Go trước đây viết riêng hàm lấy phần tử đầu cho []int và []string; bạn sẽ dùng type parameters được hỗ trợ từ Go 1.18 để hợp nhất logic mà vẫn giữ kiểm tra kiểu lúc biên dịch như thế nào?
Một hàm generic dùng ràng buộc any nhưng code trong hàm cố gọi phương thức String trên mọi giá trị T; bạn sẽ giải thích giới hạn thao tác được phép và cách bổ sung constraint như thế nào?
Một hàm generic Min nhận hai đối số cùng kiểu số và caller không truyền type arguments tường minh; bạn sẽ mô tả cách Go suy luận type arguments và các trường hợp phải chỉ định rõ như thế nào?
Một kiểu generic Box[T] được khai báo trong package dùng chung và caller muốn tạo Box chứa Product; bạn sẽ trình bày bước instantiate type và các tác động tới chữ ký phương thức như thế nào?
Một hàm generic tìm phần tử trùng bằng toán tử == nhưng constraint hiện là any; bạn sẽ giải thích vai trò của comparable và giới hạn so sánh đối với từng kiểu dữ liệu như thế nào?
Một kiểu UserProfile chứa slice không thể được dùng làm khóa map nhưng đã được truyền vào hàm generic với constraint comparable; bạn sẽ xác định vì sao phép instantiate thất bại như thế nào?
Một hàm cộng tổng dùng T any rồi viết phép toán + trên các giá trị T nên không biên dịch; bạn sẽ thiết kế type set constraint cho các kiểu số được phép như thế nào?
Một ứng dụng định nghĩa kiểu riêng AccountID dựa trên int, nhưng constraint chỉ liệt kê int không nhận AccountID; bạn sẽ giải thích ý nghĩa của ~int trong type set và khi nào nên dùng như thế nào?
Một hàm generic cần vừa áp dụng thao tác số học vừa gọi phương thức Validate của tham số; bạn sẽ thiết kế constraint kết hợp type terms và method requirements ra sao?
Một container Set[T] dựa trên map[T]struct{} phải chấp nhận khóa dùng được trong map; bạn sẽ xác định constraint phù hợp và kiểm tra hành vi với string, struct và slice như thế nào?
Một generic function cần trả giá trị T ở trạng thái mặc định khi không tìm thấy dữ liệu, nhưng T có thể là struct, số hoặc pointer; bạn sẽ biểu diễn zero value mà không cố trả nil cho mọi T ra sao?
Một generic function nhận một đối số nil không có kiểu cụ thể và trình biên dịch không suy luận được T; bạn sẽ phân tích cách thêm type argument hoặc giá trị có kiểu để giải quyết như thế nào?
Một nhóm dùng generic function sao chép slice để trả bản sao độc lập cho caller; bạn sẽ kiểm tra trường hợp nil slice, slice rỗng và các phần tử chứa tham chiếu như thế nào?
Một generic helper muốn giữ nguyên kiểu slice có tên do người dùng định nghĩa khi lọc phần tử; bạn sẽ sử dụng quan hệ giữa S ~[]E và E để bảo toàn kiểu kết quả như thế nào?
Một thư viện xây dựng nhiều helper generic chỉ có một nơi sử dụng, khiến API khó đọc hơn code cụ thể; bạn sẽ xác định tiêu chí chọn generics, interface hay hàm thông thường như thế nào?
Một generic map function nhận hàm chuyển E sang R nhưng callback có thể thất bại; bạn sẽ thiết kế kiểu trả về và cách dừng ở lỗi đầu tiên mà không mất ngữ cảnh như thế nào?
Một type Stack[T] định nghĩa phương thức Push và Pop, nhưng phương thức có pointer receiver ảnh hưởng khả năng gán Stack[T] vào interface; bạn sẽ giải thích method set sau khi instantiate như thế nào?
Một generic struct Pair[A,B] có phương thức trả về thành phần A; bạn sẽ giải thích cú pháp receiver sử dụng danh sách type parameters của type và cách chúng liên hệ với từng instance ra sao?
Khi codebase nâng cấp từ Go 1.26 lên Go 1.27, nhóm muốn khai báo một method Map có type parameter riêng cho kiểu kết quả; bạn sẽ giải thích thay đổi hỗ trợ generic methods và cách kiểm tra phiên bản dự án như thế nào?
Một method generic được khai báo từ Go 1.27 nhưng nhóm muốn nó trực tiếp triển khai một phương thức trong interface bằng cách instantiate type parameter; bạn sẽ phân tích giới hạn giữa generic methods và interface method sets ra sao?
Một package trước Go 1.24 dùng alias cho một generic type đã instantiate, nhưng nay muốn khai báo alias có type parameters riêng; bạn sẽ mô tả hỗ trợ generic type aliases từ Go 1.24 và điểm khác với defined types như thế nào?
Một API đổi từ type định nghĩa mới sang generic type alias và các hàm nhận kiểu đó có cách kiểm tra tính tương thích khác; bạn sẽ giải thích tác động lên identity của type và khả năng gắn phương thức ra sao?
Một hàm generic được truyền vào composite literal có phần tử kiểu function cụ thể; bạn sẽ phân biệt hỗ trợ suy luận type arguments trong ngữ cảnh này trước và từ Go 1.27 như thế nào?
Một repository dùng cú pháp generic methods mới nhưng file go.mod vẫn khai báo phiên bản ngôn ngữ thấp hơn Go 1.27; bạn sẽ kiểm tra hợp đồng phiên bản và phương án nâng cấp an toàn ra sao?
Một generic function so sánh và sắp xếp các phần tử bằng comparator do caller cung cấp; bạn sẽ thiết kế API để dùng được cả struct và kiểu số mà không làm sai tính thứ tự như thế nào?
Một hàm generic gom các kết quả theo khóa vào map nhưng khóa được sinh từ callback; bạn sẽ thiết kế constraint và cách xử lý khi callback trả khóa không hợp lệ theo quy tắc nghiệp vụ như thế nào?
Một nhóm giả định dùng generics luôn nhanh hơn interface vì không có cấp phát nào, nhưng kết quả benchmark khác kỳ vọng; bạn sẽ phân tích specialization, escape analysis và phép đo thực tế như thế nào?
Bạn sẽ thiết kế bộ test cho một generic data structure với nhiều kiểu số, chuỗi và struct có pointer như thế nào để phát hiện lỗi dùng zero value, so sánh và chia sẻ dữ liệu như thế nào?
Một vòng for dùng range trực tiếp trên số nguyên n trong dự án chỉ yêu cầu Go 1.21 và gặp lỗi biên dịch; bạn sẽ giải thích thay đổi từ Go 1.22 và cách xác định phiên bản ngôn ngữ được dùng như thế nào?
Một collection tự định nghĩa muốn hỗ trợ cú pháp for range mà không tạo slice trung gian; bạn sẽ giải thích kiểu iterator function được Go 1.23 chấp nhận và cách tích hợp vào API như thế nào?
Một hàm duyệt tập phần tử trả iter.Seq[T] từ package iter; bạn sẽ mô tả chữ ký callback yield, thời điểm gửi giá trị và quan hệ với vòng for range như thế nào?
Một collection cần duyệt cả index lẫn giá trị qua iterator; bạn sẽ phân biệt iter.Seq[T] và iter.Seq2[K,V] và chọn dạng phù hợp với nhu cầu caller như thế nào?
Một iterator do nhóm tự viết tiếp tục gọi yield sau khi yield đã trả false; bạn sẽ giải thích vì sao phải dừng sớm và cách bảo đảm cleanup trong nhánh này như thế nào?
Người dùng thực hiện break giữa vòng for range trên iterator có tài nguyên tạm; bạn sẽ thiết kế iterator để chấp nhận tín hiệu kết thúc và không giữ tài nguyên sau vòng lặp như thế nào?
Một iterator đọc dữ liệu từ collection mutable nhưng collection có thể thay đổi trong khi duyệt; bạn sẽ xác định hợp đồng snapshot hoặc live view để tránh kết quả không nhất quán ra sao?
Một iterator sinh các bản ghi từ file và gặp lỗi đọc ở giữa chừng, nhưng kiểu iter.Seq chỉ truyền giá trị; bạn sẽ thiết kế kênh truyền lỗi hoặc API đi kèm mà caller có thể kiểm tra như thế nào?
Một iterator mở file rồi caller chỉ lấy phần tử đầu tiên bằng break; bạn sẽ tổ chức defer Close và cách dừng generator để file luôn được giải phóng như thế nào?
Bạn sẽ phân biệt cách duyệt trực tiếp slice bằng for range với việc dùng slices.All trả iterator gồm index và value, và nêu tiêu chí chọn API nào khi chia sẻ logic duyệt như thế nào?
Một chương trình chỉ muốn các giá trị của slice nhưng không cần chỉ số; bạn sẽ sử dụng slices.Values từ Go 1.23 và đánh giá tính rõ ràng so với việc bỏ qua index bằng dấu _ như thế nào?
Một báo cáo cần duyệt slice từ cuối về đầu; bạn sẽ đánh giá slices.Backward từ Go 1.23 so với vòng for giảm chỉ số khi có thay đổi cấu trúc dữ liệu như thế nào?
Một API trả maps.Keys cho bảng tra cứu rồi caller giả định thứ tự khóa ổn định; bạn sẽ giải thích giới hạn của iterator map và cách sắp xếp kết quả trước khi hiển thị ra sao?
Một hàm cần duyệt từng cặp khóa và giá trị của map bằng iterator chung; bạn sẽ sử dụng maps.All và giải thích vì sao thứ tự duyệt vẫn không phải hợp đồng ổn định như thế nào?
Một dịch vụ nhận iter.Seq[T] và phải tạo slice lưu trữ toàn bộ kết quả để dùng nhiều lần; bạn sẽ cân nhắc slices.Collect và hậu quả lên bộ nhớ nếu chuỗi quá lớn như thế nào?
Một iterator phát các cặp khóa và giá trị nhưng caller muốn tạo map mới; bạn sẽ đánh giá maps.Collect và quy tắc xử lý các khóa trùng trong chuỗi đầu vào như thế nào?
Một thuật toán cần gọi next theo yêu cầu thay vì dùng for range; bạn sẽ giải thích cách iter.Pull chuyển iterator push-style thành pull-style và cách nhận biết hết phần tử như thế nào?
Một người dùng gọi iter.Pull rồi dừng lấy dữ liệu trước khi next báo kết thúc; bạn sẽ giải thích trách nhiệm gọi stop và lý do thường dùng defer stop ngay sau khi tạo như thế nào?
Một thuật toán ghép hai luồng dữ liệu cần lấy từng cặp khóa-giá trị theo nhịp riêng; bạn sẽ so sánh iter.Pull2 với iter.Pull và thiết kế cleanup nếu một nguồn kết thúc sớm ra sao?
Hai goroutine cùng gọi next và stop của một pull iterator tại những thời điểm chồng lấn; bạn sẽ phân tích hợp đồng an toàn đồng thời và thiết kế cơ chế điều phối như thế nào?
Một nhóm muốn xây dựng adapter lọc phần tử từ iter.Seq mà không cấp phát slice trung gian; bạn sẽ mô tả cách truyền yield và dừng sớm qua các tầng adapter như thế nào?
Một iterator chỉ đọc được một lần do bên dưới là stream, nhưng API của nó trông giống iterator của slice có thể duyệt lại; bạn sẽ làm rõ semantics tiêu thụ và kiểm thử lời gọi lặp ra sao?
Một chương trình tạo goroutine cho từng phần tử trong vòng for rồi closure đọc biến vòng lặp; bạn sẽ phân biệt semantics của module trước và từ Go 1.22 cùng các nguy cơ data race còn lại như thế nào?
Một channel chưa được khởi tạo có giá trị nil được dùng để gửi dữ liệu và khiến goroutine đứng chờ; bạn sẽ giải thích khác biệt giữa nil channel, channel đóng và buffered channel như thế nào?
Một worker đọc dữ liệu bằng for range trên channel nhưng không bao giờ thoát sau khi bên gửi ngừng tạo dữ liệu; bạn sẽ tổ chức trách nhiệm đóng channel và tín hiệu kết thúc như thế nào?
Một chương trình dùng select với nhánh default để kiểm tra channel rồi lặp liên tục khiến CPU tăng cao; bạn sẽ giải thích semantics nonblocking và lựa chọn cơ chế chờ phù hợp ra sao?
Một hàm xử lý request khởi chạy nhiều goroutine phụ nhưng caller đã hủy thao tác; bạn sẽ truyền context cancellation và xử lý lỗi để không bỏ lại công việc không cần thiết như thế nào?
Một bộ test có kết quả không ổn định khi hai goroutine cùng sửa map thường; bạn sẽ dùng go test -race cùng các phương án bảo vệ truy cập để phân tích và kiểm chứng lỗi như thế nào?
