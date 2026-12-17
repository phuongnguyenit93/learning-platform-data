Một chương trình quầy vé nhập số lượng vé bằng input() rồi cộng trực tiếp với giá vé kiểu int; khi nhập ký tự 3, phép tính báo TypeError dù người dùng thấy đó là một con số hợp lệ.
Ứng dụng nhỏ tính tuổi khách hàng từ chuỗi nhập ở bàn tiếp tân; khi người dùng để trống, nhập khoảng trắng hoặc ký tự chữ, thao tác int() thất bại và chương trình dừng trước khi hỏi lại.
Một bộ tính tiền chia hóa đơn dùng float để cộng 0.1 và 0.2 rồi so sánh trực tiếp với 0.3; vài đơn hàng bị đánh dấu sai vì hai vế không bằng nhau theo biểu diễn số thực nhị phân.
Công cụ đọc cờ cấu hình dưới dạng chuỗi "False" rồi dùng bool() để quyết định bật chế độ debug; chương trình lại bật debug dù người quản trị đã nhập giá trị có vẻ như là sai.
Một hàm tìm mã khách hàng trả None khi không tìm thấy nhưng trả 0 khi mã hợp lệ bằng không; đoạn gọi dùng if not result nên gộp hai tình huống thành một và bỏ qua khách hàng có mã 0.
Trong một bảng kiểm kê, biến flag chứa True được dùng như số lượng trong phép cộng với các số nguyên; báo cáo tổng tăng thêm một dù ý nghĩa nghiệp vụ của cờ không phải là số hàng.
Một bộ đếm ký tự cho tên khách hàng có biểu tượng cảm xúc và dấu tổ hợp; độ dài chuỗi cùng thao tác cắt theo chỉ số cho kết quả khác số ký tự người dùng quan sát trên giao diện.
Một chương trình chuẩn hóa mã hàng cố gán lại một ký tự cụ thể trong chuỗi đã được đọc; thao tác cập nhật bằng chỉ số làm phát sinh lỗi vì string trong Python không hỗ trợ thay đổi tại chỗ.
Một chương trình định dạng biên lai dùng f-string để in số lượng và giá, nhưng các giá trị có kiểu khác nhau dẫn đến cách hiển thị không đồng nhất giữa các dòng và mất các số 0 mong muốn.
Một ứng dụng đọc dữ liệu từ tệp cấu hình có thể nhận "0", 0 và None cho cùng một trường; logic kiểm tra bằng == thay vì phân biệt ý nghĩa từng kiểu khiến giá trị thiếu bị hiểu sai.
Một tiện ích lọc nhân sự dùng if, elif và else theo thâm niên, nhưng điều kiện tổng quát được đặt trước điều kiện nghiêm ngặt nên những người thuộc nhóm ưu tiên không bao giờ vào nhánh dành cho họ.
Bộ tính phí giao hàng kiểm tra cả tổng tiền và khu vực nhận hàng; do thiếu ngoặc trong biểu thức kết hợp and với or, một số đơn ngoại tỉnh được miễn phí ngoài dự kiến.
Một trò chơi đoán số dùng while để cho phép thử lại khi đoán sai, nhưng biến đếm số lượt không được cập nhật ở một nhánh nên vòng lặp có thể không bao giờ kết thúc.
Một chương trình in các số thứ tự từ 1 đến 10 dùng range(1, 10) và chỉ xuất chín dòng; nhân viên vận hành tưởng vòng for đã bỏ sót dữ liệu ở bước cuối.
Trong một tiện ích kiểm tra đơn hàng, nhánh continue bỏ qua bản ghi thiếu mã trước khi tăng bộ đếm lỗi; báo cáo số đơn lỗi ít hơn thực tế dù chương trình không ném exception.
Một ứng dụng dò mã giảm giá dùng break khi tìm được một mã hợp lệ, nhưng thông báo không tìm thấy lại được in sau vòng for vô điều kiện, làm người dùng nhận hai thông điệp trái ngược.
Một chương trình tìm số nguyên tố sử dụng for...else để phân biệt số có ước và không có ước; khi thêm một lệnh break phục vụ debug, nhánh else không chạy như tác giả dự đoán.
Bộ phân loại điểm thi xử lý các điểm 0, 5 và 10 ở các nhánh match/case; một nhánh wildcard được đặt quá sớm làm các nhánh phía sau không còn đạt được.
Một hệ thống xét quyền truy cập lồng nhiều nhánh if cho trạng thái đăng nhập và vai trò; khi giá trị vai trò là chuỗi rỗng, logic dựa vào truthiness đưa ra quyết định khác quy tắc nghiệp vụ.
Một chương trình sắp xếp danh sách hóa đơn theo số tiền bằng sorted, nhưng sau đó vẫn dùng danh sách ban đầu để in báo cáo và ngạc nhiên vì thứ tự không thay đổi.
Hai tên biến products và selected cùng trỏ tới một list; khi nhân viên xóa phần tử khỏi selected, cả màn hình quản lý sản phẩm gốc cũng mất phần tử tương ứng.
Một đoạn mã tạo bản sao danh sách đơn hàng bằng slicing nhưng mỗi phần tử là một dict chứa địa chỉ; sửa địa chỉ trong bản sao cũng thay đổi dữ liệu của danh sách ban đầu.
Ứng dụng quản lý hàng đợi dùng list.pop(0) để lấy phần tử đầu và liên tục thêm phần tử mới; khi số lượng đơn tăng mạnh, thời gian xử lý mỗi lượt chậm dần bất thường.
Một chương trình duyệt list sản phẩm bằng for đồng thời remove các sản phẩm hết hàng; sau vòng lặp vẫn còn một số phần tử cần xóa vì việc thay đổi list làm dịch chuyển chỉ số.
Một công cụ báo cáo tạo list bằng biểu thức nhân list chứa một list con; thay đổi ô đầu tiên ở một hàng lại làm tất cả các hàng xuất hiện cùng giá trị mới.
Ứng dụng lưu các giá trị nhiệt độ từ cảm biến rồi gọi temperatures.sort(); biến kết quả được gán bằng giá trị trả về của sort khiến giai đoạn tính trung bình nhận None thay vì list.
Bộ ghép mã sản phẩm và giá dùng zip hai danh sách khác độ dài; khi danh sách giá thiếu một phần tử, báo cáo tạo thành công nhưng bỏ mất sản phẩm cuối mà không báo lỗi.
Một nhân viên muốn in số thứ tự dòng cùng phần tử của list; chương trình tự tăng biến chỉ số qua nhiều nhánh if và tạo khoảng trống chỉ số ở một số trường hợp bị lọc.
Bộ cấu hình lưu các tọa độ dưới dạng tuple, nhưng bên trong tuple có một list ghi nhãn; sau khi thay đổi list nhãn, chương trình nhận thấy tuple tưởng như bất biến vẫn có dữ liệu bên trong thay đổi.
Một danh sách người tham dự có nhiều tên trùng nhau cần đếm số người duy nhất; đoạn mã hiện dựa vào độ dài list và báo số lượng lớn hơn thực tế vì chưa xử lý trùng lặp.
Một danh sách từ khóa được biến thành set để loại bản ghi trùng, nhưng chương trình tiếp tục dựa vào thứ tự xuất hiện ban đầu của từ khóa; kết quả hiển thị không ổn định giữa các lần chạy.
Bộ tra cứu kho hàng nhận khóa product_id chưa có trong dict rồi truy cập bằng dấu ngoặc vuông; thay vì báo không tìm thấy cho người dùng, chương trình dừng vì KeyError.
Ứng dụng lưu điểm học viên trong dict, dùng dict.get(name, 0) nhưng không phân biệt người chưa đăng ký với người thực sự được 0 điểm; một bước báo cáo tính sai tỷ lệ đạt.
Chương trình nhóm doanh thu theo khu vực bằng dict nhưng gán tổng mới bằng số của giao dịch cuối; mọi khu vực có nhiều giao dịch đều mất các khoản đã ghi trước đó.
Một cấu hình có giá trị mặc định là một list trong dict; hàm xử lý trả về list đó rồi thêm phần tử, làm cả các request tiếp theo nhận danh sách mặc định đã bị sửa.
Trong một vòng lặp qua dict.items(), chương trình bổ sung khóa mới vào chính dict đang duyệt; quá trình tạo báo cáo dừng với lỗi do kích thước từ điển thay đổi.
Một bảng kiểm tra sử dụng dict với khóa là list chứa nhiều mã sản phẩm; Python từ chối tạo mục vì khóa có thể thay đổi và không đáp ứng yêu cầu hashability.
Một bộ lọc dùng list comprehension để chọn các số chẵn nhưng thực hiện cập nhật biến trạng thái ngay trong biểu thức; kết quả phụ thuộc tác dụng phụ khó nhận ra khi đọc mã.
Một báo cáo dùng generator expression thay cho list comprehension để tiết kiệm bộ nhớ, nhưng cùng đối tượng generator bị duyệt hai lần và lần thứ hai không còn phần tử nào.
Một chương trình tính tỷ lệ đạt cần giữ cả vị trí và giá trị của từng phần tử sau khi lọc list; cách xử lý hiện tạo chỉ số mới nên không thể liên hệ kết quả với dòng đầu vào.
Một hàm tính giảm giá được định nghĩa với tham số percent mặc định nhưng lời gọi lại truyền cùng tham số cả theo vị trí lẫn tên; chương trình báo TypeError trước khi thực hiện tính toán.
Một hàm gửi thông báo nhận danh sách người nhận làm đối số mặc định là []; sau nhiều lần gọi không truyền danh sách, người nhận của lần trước vẫn xuất hiện trong lần sau.
Hàm kiểm tra điều kiện hợp lệ chỉ in thông báo mà không return giá trị; code gọi lại so sánh kết quả của hàm với True nên bỏ qua những trường hợp thực tế đã được in là hợp lệ.
Một hàm thay đổi danh sách sản phẩm truyền vào bằng append rồi trả về None; phần gọi gán lại biến products bằng kết quả hàm và làm mất tham chiếu tới danh sách vừa cập nhật.
Bộ tính hóa đơn có biến tổng ở ngoài hàm, còn trong hàm dùng phép gán cho total; trình thông dịch coi total là biến local và báo lỗi khi code đọc nó trước phép gán.
Một chương trình định nghĩa nhiều callback trong vòng for với lambda sử dụng biến i; khi gọi các callback sau vòng lặp, tất cả lại in cùng chỉ số cuối thay vì các chỉ số tương ứng.
Một bộ phân tích dữ liệu chuyển một hàm lồng nhau ra khỏi hàm chứa nó để tái sử dụng; logic đọc biến từ outer scope không còn hoạt động như kỳ vọng do phạm vi tên đã đổi.
Một hàm ghi log nhận *args và **kwargs từ nhiều nơi gọi; khi chuyển dữ liệu không được kiểm tra vào một hàm đích, tên keyword không hợp lệ gây lỗi khó xác định nguồn.
Một chương trình tính tổng dãy số dùng đệ quy nhưng không có trường hợp dừng cho đầu vào rỗng; bài toán nhỏ chạy được còn dữ liệu biên dẫn đến RecursionError.
Một hàm trả về hai kết quả dưới dạng tuple nhưng phía gọi unpack vào ba biến; chương trình thất bại dù hai giá trị bên trong đã được tính đúng.
Một API nội bộ dùng hàm nhận cả đối số positional và keyword, sau khi đổi thứ tự tham số thì các chỗ gọi theo vị trí vẫn chạy nhưng nhận sai giá trị nghiệp vụ.
Một tiện ích làm tròn giá bằng round trong Python, sau đó đối chiếu với cách làm tròn luôn tăng ở mốc .5 theo quy định của cửa hàng; một số hóa đơn sai vì chính sách làm tròn khác nhau.
Một bộ tính tỷ lệ phần trăm lấy hai số nguyên từ file rồi dùng // thay cho /; kết quả luôn bị cắt phần thập phân dù chương trình không phát sinh lỗi.
Một chương trình chấp nhận giá trị âm làm chỉ số list vì cho rằng chỉ số âm không hợp lệ; người dùng nhập -1 và vô tình chọn phần tử cuối thay vì nhận thông báo ngoài phạm vi.
Một lớp Account định nghĩa __init__ nhưng quên khởi tạo balance cho một nhánh tạo tài khoản; phương thức rút tiền gây AttributeError chỉ với loại tài khoản đặc biệt.
Hai đối tượng Account khởi tạo từ cùng class có trường balance riêng, nhưng phương thức tăng tiền lại thay đổi một biến ở cấp class; báo cáo giữa các tài khoản bị ảnh hưởng lẫn nhau.
Một class Cart khai báo items = [] ở thân lớp thay vì tạo list riêng khi khởi tạo; thêm hàng vào giỏ của khách đầu khiến giỏ của khách thứ hai hiển thị món hàng đó.
Một lớp Temperature lưu dữ liệu Celsius và cho phép gán bằng thuộc tính; một phần code gán nhiệt độ dưới giới hạn quy định mà không qua bước kiểm tra trong phương thức cập nhật.
Một lớp Employee kế thừa Person và ghi đè phương thức mô tả; trong constructor của Employee, các thuộc tính do Person thiết lập bị thiếu vì constructor cha không được gọi.
Một ứng dụng gọi cùng phương thức render trên nhiều đối tượng thuộc các lớp khác nhau; khi thêm loại đối tượng mới, một nhánh kiểm tra type cứng không nhận dạng được dù đối tượng có phương thức cần thiết.
Hai đối tượng Product có cùng mã và giá được so sánh bằng is rồi coi là cùng sản phẩm; chương trình báo không giống nhau vì chúng là hai instance khác nhau trong bộ nhớ.
Một lớp Vector tự định nghĩa phép so sánh bằng __eq__ nhưng kết quả so sánh trả về một chuỗi mô tả; các biểu thức điều kiện nhận giá trị truthy ngoài ý định ban đầu.
Một class đơn giản được in trong báo cáo debug chỉ hiện địa chỉ object thay vì các trường cần xem; nhóm muốn thống nhất cách hiển thị để phân tích các ca sai dữ liệu.
Một lớp User dùng quy ước _password để che thông tin nội bộ, nhưng mã bên ngoài vẫn sửa trực tiếp thuộc tính; nhóm hiểu nhầm rằng dấu gạch dưới tự động chặn truy cập.
Một lớp con ghi đè phương thức xử lý lỗi nhưng không gọi super ở trường hợp cần chung logic; sau khi mở rộng kế thừa, các bước dọn dẹp của lớp cha bị bỏ qua.
Một phương thức được gọi như Class.method(obj) và obj.method() cho kết quả khác dự kiến sau khi sửa chữ ký; nhóm chưa phân biệt rõ cách đối số self được truyền.
Một module chứa hằng số giới hạn và các hàm kiểm tra dữ liệu bị import trong nhiều file; sau khi đổi giá trị hằng số trong một file khác, các chỗ đã dùng from module import NAME vẫn giữ giá trị cũ.
Một script chạy trực tiếp trong ngữ cảnh __main__ bình thường, nhưng khi cùng file được import như module thì phần nhập dữ liệu từ terminal cũng chạy, làm các bộ test bị treo ở lời gọi input().
Một package có hai module đồng thời import tên từ module còn lại ở cấp top-level; chương trình báo lỗi không thể import tên từ module mới khởi tạo một phần.
Trong một dự án nhỏ, file đặt tên json.py để xử lý dữ liệu riêng; sau đó import json của thư viện chuẩn lại tải module cục bộ và gây thiếu các hàm quen thuộc.
Một chương trình chạy file con bằng đường dẫn trực tiếp và dùng relative import từ package; chạy bằng python -m lại hoạt động khác vì ngữ cảnh package đã thay đổi.
Một module tạo sẵn list cache ở cấp top-level và được import ở nhiều nơi; khi một file thêm phần tử vào cache, những file khác nhìn thấy dữ liệu thay đổi dù không truyền list.
Một chương trình dùng import * từ hai module có hàm cùng tên validate; hàm được gọi phụ thuộc thứ tự import và sau khi thêm module mới kết quả kiểm tra thay đổi ngoài dự kiến.
Một tiện ích sửa nội dung một file Python nhưng chương trình đang chạy vẫn gọi phiên bản hàm cũ từ module đã import; nhóm không hiểu thời điểm module được nạp và cache import.
Một CLI đọc số lượng từ người dùng và bắt mọi Exception rồi in thông báo thành công; lỗi lập trình không liên quan đầu vào cũng bị che giấu, khiến dữ liệu sai được ghi lại.
Một phép chia tỷ lệ nhập từ file có mẫu số bằng không; chương trình dừng với ZeroDivisionError thay vì giải thích dữ liệu không phù hợp ở dòng nào.
Một đoạn mã tra product_id trong dict và gọi int() trên giá trị đọc được; handler chỉ bắt ValueError nên trường hợp thiếu khóa vẫn kết thúc bằng KeyError.
Một chức năng parse số có khối try chứa cả bước ghi file; khi file không mở được, chương trình hiển thị thông báo sai rằng dữ liệu số nhập không hợp lệ vì bắt lỗi quá rộng.
Một hàm mở tệp cấu hình nhưng chỉ gọi close ở nhánh thành công; khi json.load ném exception, file handle không được đóng theo vòng đời mong muốn.
Một chương trình dùng try/except/else/finally để xử lý đơn hàng, nhưng nhóm cho rằng finally chỉ chạy khi không có exception nên đặt thao tác phục hồi vào sai vị trí.
Một hàm bắt ngoại lệ từ thư viện cấp thấp rồi ném ValueError mới nhưng không giữ thông tin nguyên nhân; khi debug, stack trace không thể hiện rõ chuỗi nguyên nhân của lỗi ban đầu.
Một bộ validator dùng assert để kiểm tra ID do người dùng gửi; sau khi chạy Python với chế độ tối ưu, một số điều kiện bảo vệ đầu vào không còn được kiểm tra.
Một vòng lặp nhập dữ liệu cho đến khi đúng định dạng có nhánh except chỉ dùng pass; khi người dùng nhập giá trị sai liên tục, giao diện không giải thích lỗi và tưởng như bị treo.
Một ứng dụng kiểm thử hàm đếm từ chỉ bằng chuỗi thông thường; khi gặp chuỗi rỗng, nhiều dấu cách và ký tự Unicode, hàm trả các kết quả khác với quy ước đếm mong muốn.
Một bộ test kiểm tra hàm sắp xếp chỉ với list có phần tử khác nhau; khi dữ liệu thực có giá trị trùng và key không hợp lệ, hành vi khác dự đoán dù các test cũ vẫn xanh.
Một chương trình nhỏ xử lý dữ liệu bán hàng theo nhiều bước đọc, chuyển kiểu, lọc, cộng tổng; khi một dòng sai, kết quả cuối không cho biết bước nào đã làm sai dữ liệu đầu vào.
