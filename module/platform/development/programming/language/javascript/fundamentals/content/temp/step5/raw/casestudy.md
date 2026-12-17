Một nhóm khai báo biến tổng tiền bằng var trong vòng lặp xử lý hóa đơn, sau đó phát hiện biến vẫn truy cập được ở bên ngoài block và làm sai số tổng của bước tiếp theo.
Một trang bán hàng gọi hàm định dạng giá trước dòng khai báo function declaration và hoạt động, nhưng khi chuyển sang cách gán hàm cho const thì trang báo lỗi ngay khi khởi tạo.
Ứng dụng đặt tên biến user ở cấp module và đồng thời khai báo let user bên trong một nhánh if, khiến lệnh ghi log trong nhánh đọc đối tượng khác với mong đợi của người sửa lỗi.
Một callback được tạo bên trong vòng for với biến đếm khai báo bằng var, rồi được kích hoạt sau khi vòng lặp kết thúc khiến nhiều nút cùng hiển thị một chỉ số cuối.
Một người viết code di chuyển câu lệnh truy cập biến let lên phía trước nơi khai báo vì nghĩ hoisting cho phép dùng ngay, nhưng giao diện dừng chạy với ReferenceError.
Một form đăng ký dùng const để giữ đối tượng chứa dữ liệu người dùng, nhưng ở nơi khác vẫn sửa được thuộc tính email và nhóm hiểu nhầm rằng toàn bộ đối tượng đã bất biến.
Một hàm xử lý nhập liệu sử dụng phép gán không khai báo tên biến trong module chạy strict mode, làm thao tác lưu gặp ReferenceError thay vì tạo biến toàn cục như môi trường thử cũ.
Một tiện ích định dạng ngày có tên hàm trùng với một hằng được import ở cùng phạm vi module, khiến trình biên dịch hoặc bundler báo khai báo trùng khi nâng cấp cấu trúc file.
Một file JavaScript được nhúng bằng thẻ script thông thường và dùng biến var ở mức cao nhất, nhưng sau khi chuyển sang type module ứng dụng khác không còn truy cập biến đó từ window.
Một hàm dùng biến trạng thái bên ngoài để đếm lượt gọi từ nhiều component, nhưng phép tăng được thực hiện ở scope dùng chung khiến test của component này phụ thuộc số lần chạy component khác.
Một bộ lọc lưu biến selectedCategory bên trong hàm tạo callback, nhưng khi bộ lọc được khởi tạo lại giá trị cũ vẫn nằm trong callback đã đăng ký ở nơi khác và gây nhầm dữ liệu hiển thị.
Một hàm nhận tham số total rồi khai báo biến cục bộ cùng tên trong block lồng nhau, khiến debug tại hai breakpoint hiện hai giá trị khác nhau mặc dù cùng một nhãn.
Một ứng dụng dùng const để giữ số lượng tồn kho và cố gán lại biến sau khi nhận kết quả cập nhật từ API, làm chương trình phát sinh TypeError trong luồng ghi nhận đơn hàng.
Một biểu thức kiểm tra typeof của biến chưa từng khai báo chạy được, nhưng khi có let cùng tên trong block hiện tại thì phép kiểm tra trước khai báo lại gây lỗi.
Một đoạn mã khởi tạo cấu hình cần giá trị mặc định từ biến môi trường, nhưng biến được định nghĩa lại ở block try làm bước xử lý sau vẫn sử dụng bản cấu hình ban đầu.
Một lớp học JavaScript viết hai lần khai báo var cùng tên trong một function mà không có lỗi cú pháp, sau đó refactor sang let khiến bản build từ chối khai báo lặp.
Một callback sự kiện đọc biến cục bộ của hàm đăng ký ngay cả khi hàm đăng ký đã return, và giá trị đọc được thay đổi sau những lần thao tác khác trên màn hình.
Một tiện ích xử lý chuỗi trả về một hàm có thể sửa biến count đã khai báo ở scope ngoài, nhưng hai bản sao callback được tạo từ cùng lần gọi chia sẻ bộ đếm ngoài dự kiến.
Một màn hình có hai nút tạo callback từ hai lần gọi hàm factory khác nhau, nhưng nhóm giả định chúng cùng dùng một biến bên trong factory và nhận hai kết quả đếm không đồng bộ.
Một hàm chứa tham số tên options và gán thêm trường default trực tiếp trên tham số, khiến đối tượng cấu hình ở nơi gọi cũng bị thay đổi ở lần xử lý sau.
Một đoạn xử lý sử dụng tên biến trùng với global parseInt trong một scope hẹp, làm lời gọi chuyển đổi số sau đó thực hiện trên giá trị không phải hàm.
Một nhóm tạo biến tạm trong block switch ở hai case khác nhau bằng cùng một tên const, nhưng vẫn gặp lỗi khai báo trùng dù chỉ một case được thực thi mỗi lần.
Một bộ kiểm tra biểu mẫu khai báo dữ liệu tạm bên trong try và muốn sử dụng nó sau catch, nhưng biến không tồn tại ngoài block nên màn lỗi không thể hiển thị giá trị vừa nhập.
Một hàm được gọi dưới dạng callback không còn tham chiếu tới biến this như khi là method của object, làm thuộc tính trạng thái đọc ra undefined trong môi trường strict.
Một module lưu mảng lịch sử tìm kiếm ở scope cao nhất rồi export hàm đọc và ghi, nhưng các phần giao diện sử dụng chung file module khiến lịch sử bị chia sẻ giữa những nơi tưởng là độc lập.
Một hàm dùng default parameter tham chiếu tới biến được khai báo trong thân hàm, gây lỗi khi caller không truyền đối số dù biến đó được khởi tạo trước dòng return.
Một đoạn xử lý khai báo biến bằng let trong vòng for rồi xếp callback timer, nhưng sau khi đổi sang var nhiều callback không còn giữ đúng số thứ tự của từng lần lặp.
Một người dùng công cụ debug nhìn thấy undefined ở một biến khai báo var trước dòng gán, rồi kết luận thao tác gán đã chạy dù thực tế chỉ có phần khai báo được hoist.
Một hàm cấp phép tạo ra closure giữ đối tượng quyền hạn cũ, nhưng sau khi người dùng đăng xuất callback vẫn dựa trên object cũ và hiển thị nhầm chức năng được phép.
Một dự án kết hợp script cũ với ECMAScript module, cả hai cùng sử dụng tên biến config nhưng ở các scope khác nhau khiến việc kiểm tra config từ console cho kết quả không như ở module.
Một trang giỏ hàng nhận giá sản phẩm từ form dưới dạng chuỗi rồi cộng trực tiếp với số lượng là số, khiến tổng hiển thị thành chuỗi ghép thay vì giá trị số học mong muốn.
Một bộ lọc sản phẩm nhận giá trị chuỗi rỗng từ ô nhập, rồi dùng Number để chuyển đổi và coi giá trị nhận được là mức giá hợp lệ bằng không dù người dùng chưa nhập gì.
Một báo cáo tỷ lệ hoàn thành thực hiện phép chia có mẫu số bằng không, nhưng chương trình tiếp tục tính với Infinity và sau đó tạo tổng không còn phản ánh dữ liệu thực.
Một màn thống kê so sánh kết quả tính toán với NaN bằng toán tử === rồi coi điều kiện false là số hợp lệ, khiến cảnh báo dữ liệu lỗi không bao giờ xuất hiện.
Một danh sách chứa giá trị 0, chuỗi rỗng, null và undefined được lọc bằng Boolean, nhưng kết quả làm mất cả giá trị không hợp lệ lẫn một số giá trị nghiệp vụ vẫn cần giữ.
Một API trả chuỗi "false" cho trạng thái tài khoản; giao diện dùng phép chuyển Boolean trực tiếp nên hiển thị tài khoản đang kích hoạt dù chuỗi thực tế biểu thị tắt.
Một đoạn kiểm tra quyền sử dụng == để so sánh mã người dùng kiểu số với mã dạng chuỗi, làm dữ liệu định danh ở hai nguồn được coi là giống nhau ngoài dự kiến.
Một hàm xác thực thay == bằng === và hàng loạt trường hợp đầu vào từ JSON bị từ chối vì cùng chữ số nhưng dữ liệu có kiểu string thay vì number.
Một cấu hình cho phép số lần thử tối đa bằng 0, nhưng code dùng toán tử || để lấy mặc định nên vô tình thay giá trị 0 đã được cấu hình thành 3.
Một form có trường nickname hợp lệ là chuỗi rỗng, nhưng mã dùng toán tử ?? và mong chuỗi rỗng tự chuyển sang giá trị mặc định nên giao diện hiện kết quả khác kỳ vọng.
Một ứng dụng lấy số lượng từ JSON có thể null hoặc undefined rồi thực hiện phép cộng mà không kiểm tra, khiến trạng thái màn hình xuất hiện NaN hoặc giá trị số khó giải thích.
Một bộ xử lý số nguyên dùng parseInt trên chuỗi bắt đầu bằng chữ số rồi có ký tự đơn vị, vô tình chấp nhận dữ liệu sai định dạng thay vì báo lỗi người dùng.
Một công cụ đọc tỷ lệ phần trăm từ chuỗi có dấu chấm và dấu phẩy theo từng khu vực, nhưng Number.parseFloat cho kết quả khác cách người dùng hiểu giá trị đã nhập.
Một chức năng tính phí dùng toán tử cộng với một đối tượng có phương thức chuyển thành primitive tùy chỉnh, khiến kết quả thay đổi giữa các đối tượng vốn có hình dạng tương tự.
Một ứng dụng quản lý tài chính thao tác với số tiền nguyên rất lớn vượt miền số nguyên an toàn của Number, khiến hai mã giao dịch khác nhau bị làm tròn thành cùng giá trị.
Một tính năng tạo số thứ tự dùng BigInt từ một nguồn dữ liệu lớn nhưng thử cộng trực tiếp với Number trong công thức cũ, làm chương trình dừng với TypeError.
Một đoạn kiểm tra kiểu đối tượng dùng typeof để phát hiện null và lại nhận giá trị "object", khiến logic phân nhánh xử lý một đối tượng không tồn tại.
Một màn hiển thị thời gian lấy kiểu dữ liệu từ typeof mảng và coi kết quả "object" là một record đơn, làm logic render truy cập các thuộc tính không tồn tại.
Một cấu hình đa ngôn ngữ giữ mã dịch dưới dạng Symbol để tránh trùng tên nhưng lại cố nối Symbol với chuỗi khi tạo nhãn debug, làm ứng dụng phát sinh TypeError.
Một công cụ lưu trạng thái đã gán undefined vào một trường object, nhưng sau JSON.stringify và JSON.parse trường đó biến mất khiến bước khôi phục không nhận được cùng cấu trúc.
Một danh sách chứa undefined và null rồi được serialize thành JSON, khiến cả hai phần tử bị chuyển thành null trong dữ liệu xuất và không còn phân biệt được trạng thái ban đầu.
Một hệ thống lấy dữ liệu API có thể chứa chuỗi số hoặc số thật, rồi sắp xếp bằng so sánh mặc định trên chuỗi, khiến mã 100 xuất hiện trước mã 20.
Một đoạn xử lý điểm thưởng sử dụng phép cộng số thực 0.1 và 0.2 rồi kiểm tra bằng === với 0.3, dẫn đến một giao dịch bị đánh dấu không đạt điều kiện.
Một cơ chế cache dùng hai object có cùng thuộc tính làm khóa Map và cho rằng chúng là một khóa, nhưng kết quả tạo ra hai bản ghi khác nhau vì danh tính tham chiếu không giống.
Một chương trình sử dụng Set để loại bản ghi trùng bằng cách thêm nhiều object có cùng dữ liệu, nhưng danh sách vẫn chứa các object giống nhau về nội dung.
Một hàm kiểm tra phần tử sử dụng indexOf để tìm NaN trong mảng kết quả, nhưng không tìm thấy dù giá trị NaN thực sự đang nằm trong danh sách.
Một bộ lọc dữ liệu sử dụng includes để kiểm tra NaN rồi nhận kết quả khác với indexOf, khiến nhóm nghi ngờ dữ liệu đã đổi giữa hai thao tác kiểm tra.
Một chương trình lấy ký tự đầu tiên của chuỗi emoji bằng toán tử truy cập chỉ số và hiển thị một ký tự lỗi, dù chuỗi nguồn đầy đủ vẫn được giữ trong biến.
Một ứng dụng lưu số tiền âm bằng phép chuyển từ chuỗi sang BigInt, sau đó gửi trực tiếp qua JSON.stringify và gặp lỗi vì trình tuần tự hóa không hỗ trợ giá trị BigInt mặc định.
Một hàm tính điểm sử dụng toán tử bitwise để làm tròn số thực trong khi kết quả có thể vượt miền 32 bit, khiến các điểm số lớn bất ngờ thành số âm.
Một quy trình duyệt đơn hàng dùng switch theo trạng thái, nhưng một case thiếu break làm thao tác cập nhật của trạng thái kế tiếp chạy ngoài ý muốn và thay đổi cả đơn đã hoàn tất.
Một đoạn kiểm tra quyền dùng nhiều biểu thức điều kiện lồng nhau với && và || mà không đặt ngoặc rõ ràng, khiến nhân viên có vai trò phụ được phép vào chức năng vốn chỉ dành cho quản trị viên.
Một chức năng tìm sản phẩm trong vòng lặp dùng continue khi gặp phần tử thỏa điều kiện, nên dù đã tìm được bản ghi cần thiết chương trình vẫn chạy tiếp và kết quả cuối cùng bị ghi đè.
Một trang quản lý tệp sử dụng vòng while để đọc từng trang dữ liệu nhưng quên thay đổi biến điều kiện khi server trả danh sách rỗng, khiến trình duyệt bị treo vì vòng lặp vô hạn.
Một thuật toán tìm kiếm danh mục sử dụng hai vòng lặp lồng nhau và break ở vòng trong, nhưng nhóm cho rằng nó cũng kết thúc vòng ngoài nên nhiều bản ghi vẫn được xử lý thêm.
Một đoạn chương trình tạo nhãn trạng thái bằng toán tử ba ngôi lồng nhiều cấp, khiến một nhánh kiểm tra giá trị null bị gắn sai điều kiện và giao diện hiển thị nhãn không nhất quán.
Một hàm lọc hóa đơn nhận callback trả về số lượng thay vì boolean và vẫn chạy, nhưng các giá trị số không bằng 0 vô tình được coi là true và đưa bản ghi vào kết quả.
Một trang danh sách dùng array.forEach để tính tổng nhưng cố return khỏi callback nhằm dừng toàn bộ vòng lặp khi gặp dữ liệu lỗi, khiến các phần tử sau vẫn được duyệt.
Một nhóm refactor hàm thông thường sang arrow function bên trong object rồi thấy this không còn trỏ đến object khi gọi method lấy giá bán theo đơn vị tiền tệ.
Một method của object được truyền trực tiếp làm callback cho setTimeout và khi chạy không còn this như lúc gọi qua dấu chấm, làm phép truy cập thuộc tính cấu hình thất bại.
Một hàm tính giá nhận đối số mặc định là giá trị do hàm khác sinh ra, nhưng khi caller truyền null thay vì undefined thì giá trị mặc định không được áp dụng như mong đợi.
Một tiện ích nhận nhiều tên sản phẩm qua rest parameter nhưng caller truyền nguyên một mảng mà không dùng cú pháp trải phần tử, khiến dữ liệu đầu vào trở thành mảng lồng một cấp.
Một hàm gọi một callback với ba đối số nhưng caller viết arrow function chỉ nhận một tham số, khiến nhóm tưởng các đối số còn lại gây lỗi khi thực thi trong runtime.
Một đoạn xử lý mảng dùng hàm sort mặc định cho số tiền, khiến các phần tử được sắp theo thứ tự chuỗi và hóa đơn có giá lớn hơn lại nằm trước giá nhỏ.
Một bộ sắp xếp dùng comparator luôn trả true hoặc false thay vì số âm, số 0 và số dương; kết quả có thứ tự khác nhau khi dữ liệu vào thay đổi và test khó tái lập.
Một bảng báo cáo dùng map để tạo phần tử hiển thị nhưng quên return từ callback có thân block, khiến kết quả là mảng undefined và màn hình không có giá trị cần render.
Một chức năng dùng filter để lấy sản phẩm có giá hợp lệ rồi cho rằng mảng ban đầu cũng đã được rút gọn, khiến khi gửi dữ liệu lên server vẫn có cả sản phẩm không phù hợp.
Một tính năng tính tiền dùng reduce nhưng không truyền initialValue cho danh sách có thể rỗng, làm màn thanh toán bị lỗi trên giỏ hàng không có mặt hàng.
Một đoạn tổng hợp dữ liệu dùng reduce với accumulator kiểu số ban đầu nhưng trong một nhánh trả object, khiến các lần lặp tiếp theo cộng giá trị sai kiểu và tạo kết quả khó hiểu.
Một danh sách học viên được cập nhật bằng splice ngay khi đang duyệt theo chỉ số tăng dần, làm phần tử ngay sau phần tử bị xóa không được kiểm tra điều kiện tiếp theo.
Một bộ xử lý ảnh tạo bản sao danh sách bằng slice rồi thay đổi một thuộc tính của object phần tử, khiến dữ liệu danh sách gốc cũng bị thay đổi dù hai mảng có tham chiếu khác nhau.
Một form gửi dữ liệu mảng chứa phần tử rỗng do thao tác gán trực tiếp vào chỉ số lớn, nhưng các phương thức duyệt mảng xử lý những vị trí trống khác với phần tử undefined tường minh.
Một nhóm lấy giá trị đầu tiên và phần còn lại từ array destructuring, nhưng khi API trả danh sách ngắn hơn dự kiến một số biến thành undefined và luồng xử lý không kiểm tra.
Một đối tượng cấu hình được sao chép bằng spread rồi thay đổi trường options lồng nhau trong bản mới, khiến bản cấu hình ban đầu cũng đổi giá trị của options.
Một hàm nhận tham số object destructuring với default value cho thuộc tính theme, nhưng khi caller truyền cả đối số undefined chương trình dùng default khác với khi truyền null.
Một màn tìm kiếm dùng find để nhận sản phẩm đầu tiên thỏa điều kiện rồi gọi thuộc tính Name không kiểm tra, khiến lần tìm không có kết quả làm trang phát sinh TypeError.
Một nhóm dùng some để kiểm tra còn sản phẩm lỗi nhưng callback có tác dụng phụ trên từng phần tử, khiến thao tác sửa dữ liệu chỉ chạy đến lỗi đầu tiên và bỏ qua phần còn lại.
Một hệ thống dùng every để xác minh tất cả bản ghi hợp lệ rồi lấy số bản ghi đã kiểm tra từ callback, nhưng mảng rỗng trả true khiến nhóm kết luận có dữ liệu đầy đủ.
Một API nhận các bản ghi trong object và mã sử dụng Object.keys để lấy trường rồi gán giá trị theo thứ tự mong đợi cố định, khiến dữ liệu sai khi thứ tự property khác dự kiến.
Một bộ dữ liệu được duyệt bằng for...in với giả định chỉ có property riêng của object, nhưng một thuộc tính enumerable trên prototype cũng xuất hiện trong danh sách xử lý.
Một tiện ích kiểm tra object đầu vào bằng cách gọi trực tiếp hasOwnProperty trên object, nhưng dữ liệu đến từ Object.create(null) nên phương thức đó không tồn tại và bộ kiểm tra dừng chạy.
Một chương trình gộp object cấu hình từ người dùng vào một object đích có prototype chung, nhưng tên trường bất ngờ trong dữ liệu đầu vào làm các phần khác của ứng dụng đọc được thuộc tính không mong muốn.
Một lớp giao diện có phương thức được kế thừa từ prototype, nhưng nhóm chỉ duyệt Object.keys của instance nên bỏ sót các phương thức khi thống kê khả năng của đối tượng.
Một bộ sinh báo cáo sử dụng Object.keys để thu tất cả thuộc tính của object, nhưng trường được tạo bằng property descriptor với enumerable bằng false không xuất hiện ở kết quả.
Một ứng dụng gọi Object.assign với object mặc định làm đối số đích rồi nhận thêm cấu hình của từng khách hàng, khiến giá trị mặc định bị sửa và làm ảnh hưởng cấu hình của khách tiếp theo.
Một chức năng dùng object spread để chụp snapshot của trạng thái form, nhưng một property được tính qua getter gây tác dụng phụ mỗi khi bản sao được tạo và làm bộ đếm thay đổi.
Một nhóm gọi Object.freeze trên cấu hình chứa object con và coi toàn bộ cấu hình bất biến, nhưng code vẫn sửa được các trường bên trong object con khiến giao diện cập nhật ngoài dự kiến.
Một mô hình dữ liệu dùng Object.seal rồi cố bổ sung property mới khi API trả thêm trường, khiến thay đổi không được ghi nhận trong khi các property đã có vẫn có thể đổi giá trị.
Một lớp Cart có phương thức tổng hợp giá được truyền nguyên như callback mà không có ràng buộc instance, khiến lệnh truy cập this.items không còn trỏ đến giỏ hàng đang hiển thị.
Một lớp Account sử dụng private field để giữ số dư, nhưng một thành phần bên ngoài cố đọc trực tiếp trường đó theo cú pháp truy cập thông thường và gặp lỗi cú pháp khi biên dịch.
Một lớp User được kế thừa bởi Admin nhưng constructor lớp con truy cập this trước khi gọi super, khiến việc tạo đối tượng báo lỗi ngay cả khi tham số đầu vào hợp lệ.
Một lớp con override phương thức tính phí trong lớp cha nhưng lại không gọi logic chung cần thiết, khiến các khoản thuế áp dụng cho lớp cha bị bỏ qua ở một loại giao dịch.
Một màn nhập liệu dùng setter để kiểm tra số lượng nhưng một đoạn mã khác thao tác trực tiếp trên object dữ liệu thô, làm hai đường thay đổi tạo ra trạng thái hợp lệ khác nhau.
Một object có getter TotalPrice tính lại từ danh sách mặt hàng và làm thêm thao tác ghi log; mỗi lần component render đọc getter đều tạo thêm log dù không có đơn hàng mới.
Một lớp có static property lưu bộ đếm phiên làm việc nhưng code tạo instance mới rồi coi bộ đếm riêng thuộc từng instance, khiến số phiên trên màn hình khác với kết quả kiểm kê.
Một bộ xử lý nhận JSON chứa trường phương thức dưới dạng chuỗi rồi kỳ vọng JSON.parse khôi phục thành function giống object ban đầu, khiến lời gọi phương thức sau khi parse không hoạt động.
Một ứng dụng gửi object có các property chứa function, undefined và Symbol qua JSON.stringify, khiến một số trường biến mất rồi bị coi như dữ liệu chưa từng có trong bước phục hồi.
Một đối tượng dữ liệu có tham chiếu vòng về chính nó và được đưa vào JSON.stringify để lưu cục bộ, làm quá trình xuất dữ liệu ném TypeError thay vì tạo được chuỗi hợp lệ.
Một bản sao trạng thái người dùng được tạo bằng chuỗi JSON stringify rồi parse, nhưng các giá trị Date sau khi khôi phục là string nên mã thao tác ngày không còn dùng được method cũ.
Một tính năng sao chép object bằng Object.assign vào object rỗng rồi thay đổi mảng roles bên trong bản sao, khiến danh sách quyền ở object nguồn cũng thay đổi do tham chiếu lồng nhau.
Một bộ lọc object nhận tên trường từ người dùng và kiểm tra bằng toán tử in, nhưng kết quả true với property được kế thừa khiến hệ thống coi đó là trường dữ liệu do người dùng cung cấp.
Một component xóa property khỏi object bằng delete rồi mong xóa luôn property cùng tên trên prototype, khiến giá trị vẫn truy cập được qua cơ chế tìm kiếm chuỗi prototype.
Một lớp sử dụng getter trả object nội bộ để caller sửa các trường cấu hình, nhưng các bước kiểm tra nghiệp vụ của class không được chạy khi caller sửa object trả về.
Một form có cấu hình khóa được gán bằng Symbol và người phát triển dùng Object.keys để xuất toàn bộ thiết lập, khiến các thiết lập gắn với Symbol không được lưu trong báo cáo.
Một đoạn code gọi JSON.parse trên dữ liệu lưu cục bộ đã bị cắt giữa chừng rồi không bắt lỗi, khiến toàn bộ thao tác khởi động trang bị dừng thay vì hiển thị lỗi dữ liệu.
Một luồng xử lý dùng try/catch quanh thao tác có thể ném TypeError, nhưng catch chung trả dữ liệu rỗng khiến hệ thống che khuất cả lỗi logic không mong đợi trong chương trình.
Một hàm xác thực ném một chuỗi thay vì object Error khi tên tài khoản sai, khiến logger ở nơi gọi cố đọc stack nhưng không nhận được thông tin chẩn đoán như các lỗi khác.
Một khối finally ném lỗi mới trong lúc khối try vừa ném lỗi do dữ liệu không hợp lệ, khiến màn chẩn đoán chỉ thấy lỗi dọn dẹp và mất dấu vết lỗi ban đầu.
Một hàm trả về trạng thái thành công ngay trong try nhưng finally thực hiện return khác, khiến caller nhận giá trị của finally dù phần xử lý chính đã hoàn tất trước đó.
Một nhóm viết custom Error cho nghiệp vụ thanh toán nhưng sau khi bắt lại và tạo Error mới chỉ giữ message, làm mất loại lỗi và thông tin ngữ cảnh mà tầng xử lý bên ngoài cần phân loại.
Một file tiện ích xuất named export tên formatPrice nhưng màn hình nhập nó bằng default import, khiến ứng dụng không chạy dù đường dẫn file hoàn toàn chính xác.
Một module cấu hình chỉ có default export object nhưng nơi sử dụng cố destructure named import các trường từ module đó, khiến bundler báo tên export không tồn tại.
Một module được import bằng tên khác thông qua alias ở nơi gọi, nhưng một file khác cùng dự án vẫn sử dụng tên gốc và nhóm tưởng hai tên tạo ra hai bản module riêng biệt.
Một file module khai báo biến nội bộ để đếm lượt truy cập rồi export hàm tăng và đọc, nhưng caller cố truy cập biến trực tiếp từ global scope và nhận giá trị không tồn tại.
Một file xuất biến let đang thay đổi theo thao tác người dùng; nơi khác import binding đó và thấy giá trị mới nhưng phép gán trực tiếp vào tên import bị từ chối.
Một ứng dụng import một module chứa thao tác ghi log ở top-level từ nhiều màn hình, nhưng log chỉ xuất hiện lúc module được đánh giá lần đầu thay vì mỗi lần một màn hình import.
Một trang chuyển từ thẻ script thường sang script type module nhưng vẫn dùng một số giả định về biến global và thứ tự chạy, khiến mã khởi tạo gọi hàm trước khi module đã sẵn sàng.
Một developer mở trực tiếp file HTML qua giao thức file để thử import module trong trình duyệt, nhưng đường dẫn và chính sách nguồn khiến module không được tải như khi chạy trên web server.
Một module được phục vụ từ domain khác với trang chính nhưng máy chủ không cung cấp CORS header phù hợp, khiến lệnh import bị trình duyệt chặn dù tải URL riêng vẫn xem được nội dung.
Một bản build chạy được trong môi trường bundler nhưng khi dùng native ESM trong trình duyệt bị lỗi đường dẫn import không phải URL hợp lệ, vì trước đó bundler tự phân giải tên package.
Một hệ thống di chuyển file module sang thư mục khác nhưng các đường dẫn import tương đối vẫn giữ như cũ, khiến chỉ một số trang sử dụng chức năng này gặp lỗi tải module.
Một lập trình viên sử dụng dynamic import để chỉ tải màn hình báo cáo khi người dùng mở menu, nhưng giao diện cố gọi hàm export trước khi Promise import hoàn tất.
Một tính năng tải một module bằng dynamic import rồi xử lý namespace trả về như chính hàm default export, khiến lời gọi không chạy khi module có cả default lẫn named export.
Một ứng dụng dùng import một phần tính năng tùy theo quốc gia vào lúc runtime, nhưng cú pháp static import được đặt trong câu lệnh if và trình biên dịch báo lỗi cú pháp.
Một module re-export chức năng từ hai file cùng có named export trùng tên, làm file tiêu thụ không thể chọn rõ binding cần dùng khi import thông qua entry point tổng hợp.
Hai module A và B import qua lại, mỗi module đọc giá trị const do module kia xuất ngay ở top-level, khiến một đường khởi tạo gặp lỗi do binding chưa được khởi tạo đầy đủ.
Một ứng dụng có vòng import A sang B rồi B sang A, nhưng chỉ sử dụng hàm sau khi toàn bộ module đã được đánh giá; nhóm nhầm rằng mọi phụ thuộc vòng đều bắt buộc gây lỗi lúc chạy.
Một module sử dụng top-level await để đọc cấu hình trước khi xuất dịch vụ, làm các module phụ thuộc phải đợi trong lúc một phần giao diện khác được khởi tạo bình thường.
Một nhóm thêm top-level await vào file cấu hình dùng chung nhưng một bước khởi động khác đã chờ module đó, khiến thời gian mở trang tăng và khó xác định nơi bị chậm.
Một module được import qua hai chuỗi URL có query khác nhau rồi giữ trạng thái cấp module, khiến ứng dụng tạo nhiều instance module thay vì chia sẻ một trạng thái như dự định.
Một ứng dụng tạo namespace import để đọc toàn bộ named exports rồi cố gán lại một property trong namespace đó, khiến hành vi cập nhật khác việc sửa một object thông thường.
Một module khai báo một biến bằng let và export qua một tên alias; nơi khác import tên alias nhưng chưa hiểu rằng cả hai tên vẫn trỏ tới cùng binding được cập nhật.
Một file chứa hiệu ứng phụ ở cấp module được chỉ import vì muốn đăng ký một chức năng, nhưng bước tối ưu loại bỏ import do cấu hình bundler đánh dấu package không có side effects.
Một thư viện xây dựng entry point xuất lại nhiều hàm, nhưng một thao tác import tất cả vào namespace được thực hiện ở nhiều trang khiến nhóm khó xác định phần mã nào thực sự được bundler giữ lại.
Một thành phần dùng import.meta.url để tính vị trí tài nguyên tương đối theo file module, nhưng sau khi đóng gói và deploy dưới đường dẫn con URL được tạo khác vị trí asset dự kiến.
Một module chỉ xuất default function nhưng công cụ test tạo mock chỉ có named export, khiến cùng mã chạy đúng trên môi trường phát triển mà thất bại trong bài test của trang đăng nhập.
Một ứng dụng có một module quản lý cấu hình singleton nhưng bài kiểm thử liên tiếp thay trực tiếp object đã import, khiến trạng thái bị giữ lại và kết quả phụ thuộc thứ tự chạy test.
Một chức năng cần chạy trong môi trường browser lẫn Node.js nhưng module tự truy cập document ngay khi import, làm chương trình phía server lỗi trước khi gọi bất kỳ hàm nào của module.
Một đội tách các hàm tiện ích thành nhiều module nhỏ, nhưng một file index import toàn bộ module con chỉ để re-export và vô tình kích hoạt mã khởi tạo có tác dụng phụ không liên quan.
Một dự án chuyển dần từ CommonJS sang ECMAScript modules nhưng vẫn gọi require và dùng biến __dirname trong file được xử lý là ESM, làm tính năng tải cấu hình thất bại ở runtime.
